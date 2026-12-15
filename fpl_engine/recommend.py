"""Private, read-only next-Gameweek advice. Never writes a trial forecast."""
import argparse
from collections import Counter, defaultdict
from dataclasses import replace
from datetime import datetime
import json
from pathlib import Path
from urllib.request import build_opener

from fpl_engine.availability import operational_availability
from fpl_engine.captaincy import select_captains
from fpl_engine.chips import Allowance, Chip, ChipRules, SeasonRules, chip_options, violates_free_hit_gap
from fpl_engine.decision_audit import common_continuation, scenario_audit
from fpl_engine.forecast import Forecast, forecast, limit_to_club_games
from fpl_engine.input_archive import read_input_archive
from fpl_engine.live import NoRedirect
from fpl_engine.manager import manual_state, parse_transcription
from fpl_engine.official import OfficialFeed, read_public
from fpl_engine.planning import plan_sequence
from fpl_engine.settlement import settle_archives
from fpl_engine.snapshots import load_deadline
from fpl_engine.transfers import NoLegalPlan, SQUAD_COUNTS, optimize, sale_price
from fpl_engine.usage_inputs import usage_labels


def read(path):
    return json.loads(path.read_bytes())


def rules_from(profile, bootstrap):
    chip = profile["chips"]
    allowances = tuple(Allowance(Chip(row["chip"]), row["first_week"], row["last_week"],
                                 row.get("count", 1)) for row in chip["allowances"])
    names = {"wildcard": Chip.WILDCARD, "freehit": Chip.FREE_HIT,
             "bboost": Chip.BENCH_BOOST, "3xc": Chip.TRIPLE_CAPTAIN}
    if (sorted((a.chip, a.first_week, a.last_week, a.count) for a in allowances) !=
        sorted((names[r["name"]], r["start_event"], r["stop_event"], r["number"])
               for r in bootstrap["chips"])
        or profile["free_transfer_cap"] != 1 + bootstrap["game_settings"]["max_extra_free_transfers"]
        or profile["final_week"] != max(e["id"] for e in bootstrap["events"])):
        raise ValueError("Season rules profile disagrees with official bootstrap")
    return SeasonRules(profile["season"], profile["source"], profile["final_week"],
                       profile["free_transfer_cap"], profile["hit_cost"],
                       ChipRules(allowances, chip["preserve_saved_transfers"], chip.get("free_hit_min_gap", 1)))


def next_event(bootstrap):
    candidates = [e for e in bootstrap["events"] if e["is_next"]]
    if len(candidates) != 1 or candidates[0]["finished"] or candidates[0]["data_checked"]:
        raise ValueError("FPL did not identify a single upcoming Gameweek")
    return candidates[0]


def inputs(archive, digest):
    if archive:
        if not digest:
            raise ValueError("Archived analysis requires a trusted --sha256")
        return read_input_archive(archive, digest)
    raw, _ = read_public(build_opener(NoRedirect()), "bootstrap-static/")
    bootstrap = json.loads(raw)
    event = next_event(bootstrap)
    year = datetime.fromisoformat(bootstrap["events"][0]["deadline_time"]).year
    season = f"{year}-{(year + 1) % 100:02d}"
    week, deadline = event["id"], datetime.fromisoformat(event["deadline_time"])
    captured = OfficialFeed(5, require_next=True).capture(season, week, deadline)
    return load_deadline(season=season, week=week, deadline=deadline,
                         **{key: captured[key] for key in ("players", "fixtures", "history")}), captured


def operational_forecasts(snapshot, captures, bootstrap, rules, club_games):
    """Use the same admitted Recent Five vectors in advice and offline research."""
    counts = Counter(club for f in snapshot.fixtures if f.week == snapshot.week for club in (f.home, f.away))
    max_days = min(8, rules.final_week - snapshot.week + 1)
    elapsed = Counter()
    days = 1
    events = defaultdict(list)
    for fixture in snapshot.fixtures:
        events[fixture.week].extend((fixture.home, fixture.away))
    for offset in range(max_days):
        for club in events[snapshot.week + offset]:
            if elapsed[club] < club_games:
                days = offset + 1
            elapsed[club] += 1
    args = dict(start_week=snapshot.week, deadline=snapshot.deadline, players_captured_at=snapshot.players_captured_at,
                fixtures_captured_at=snapshot.fixtures_captured_at, players=snapshot.players, fixtures=snapshot.fixtures,
                covered_weeks=snapshot.covered_weeks, final_week=rules.final_week,
                history=tuple(row for row in snapshot.history if row.week >= snapshot.week - 5))
    rolling = limit_to_club_games(forecast(**args, forecast_weeks=days), snapshot.fixtures, snapshot.week, club_games)
    double = max(counts.values(), default=0) > 1
    if not double:
        current = forecast(**args, forecast_weeks=1, gameweek_form="recent_five")
        rolling = tuple(Forecast(p.player, (a.weekly_points[0], *p.weekly_points[1:]))
                        for p, a in zip(rolling, current))
    rolling, unavailable, returns = operational_availability(
        rolling, snapshot, bootstrap, captures["raw_bootstrap"][1].available_at, club_games
    )
    return rolling, unavailable, returns, counts, elapsed, days, double


def advise(snapshot, captures, squad, profile, *, club_games=5, allow_hit=False,
           compare_chips=False, rolling_sequence=False, decision_audit=False):
    bootstrap = json.loads(captures["raw_bootstrap"][0])
    event = next_event(bootstrap)
    if (snapshot.season != profile["season"] or event["id"] != snapshot.week
            or datetime.fromisoformat(event["deadline_time"]) != snapshot.deadline
            or squad.get("current_gameweek") != snapshot.week):
        raise ValueError("Squad, official target Gameweek and season rules must agree")
    rules = rules_from(profile, bootstrap)
    state, inventory = manual_state(squad, rules, snapshot.week)
    market = {p.player_id: p for p in snapshot.players}
    paid = dict(state.purchase_prices)
    if not paid.keys() <= market.keys():
        raise ValueError("Owned player missing from official price snapshot")
    for player, quoted in squad.get("selling_prices", ()):
        if player not in paid or type(quoted) is not int or quoted != sale_price(paid[player], market[player].price_tenths):
            raise ValueError("Supplied selling price differs from the current official-price calculation")
    if Counter(market[p].position for p in paid) != SQUAD_COUNTS:
        raise ValueError("Owned squad has invalid positional quotas")
    if not snapshot.history:
        raise ValueError("No checked historical results for a points forecast")
    rolling, unavailable, returns, counts, elapsed, days, double = operational_forecasts(
        snapshot, captures, bootstrap, rules, club_games
    )
    points = {r.player.player_id: r.weekly_points[0] for r in rolling}
    availability = {r["id"]: {"name": r.get("web_name"), "status": r.get("status"), "news": r.get("news") or None}
                    for r in bootstrap["elements"]}
    for p, details in availability.items():
        details["excluded_from_current_xi"] = p in unavailable
        details["reported_return_date"] = returns.get(p)
    usage = defaultdict(dict)
    for label in usage_labels(snapshot, captures):
        starts, minutes = usage[label.player_id].get(label.week, (0, 0))
        usage[label.player_id][label.week] = (max(starts, label.starts), minutes + label.minutes)
    for player, history in usage.items():
        prior = list(history.values())[-3:]
        availability[player].update(observed_start_fraction=sum(r[0] for r in prior)/len(prior),
                                    observed_minutes_per_week=sum(r[1] for r in prior)/len(prior),
                                    checked_usage_weeks=len(prior))
    def describe(move, chip=None, carried=None):
        xi = move.weekly_lineups[0]
        captain, vice = select_captains(xi, rolling, snapshot)
        bench = sorted(dict(move.state.purchase_prices).keys() - set(xi),
                       key=lambda p: (market[p].position != "GK", points[p] is None, -(points[p] or 0), p))
        extra = points[captain] if chip == Chip.TRIPLE_CAPTAIN else 0
        if chip == Chip.BENCH_BOOST:
            extra += sum(points[p] for p in bench)
        gross = sum(points[p] for p in xi) + points[captain] + extra
        next_state = carried or move.state
        return dict(status="feasible",
                    incoming=[{"id": p, "cost": market[p].price_tenths} for p in move.incoming],
                    outgoing=[{"id": p, "sale": sale_price(paid[p], market[p].price_tenths)} for p in move.outgoing],
                    bank_tenths=move.state.bank_tenths, carried_bank_tenths=next_state.bank_tenths,
                    next_free_transfers=next_state.free_transfers,
                    xi=xi, formation=dict(Counter(market[p].position for p in xi)), bench=bench,
                    captain=captain, vice=vice, chip=chip or "hold", expected_gross=gross,
                    expected_net=gross-move.hit_points, hits=move.hit_points)

    alternatives, moves = {}, {}
    for name, horizon, limit in (("hold", 1, 0), ("immediate_free", 1, state.free_transfers),
                                 ("rolling_free", days, state.free_transfers),
                                 *([("immediate_paid_cap", 1, state.free_transfers + 1)] if allow_hit else [])):
        try:
            if name == "rolling_free" and rolling_sequence:
                path = plan_sequence(rolling, state, days, free_transfer_cap=rules.free_transfer_cap,
                                     hit_cost=rules.hit_cost, free_only=True, include_captain=True)
                move = path.weeks[0]
                row = describe(move)
                row["rolling_objective"] = path.net_expected_points
                row["hypothetical_replans"] = [
                    {"week": snapshot.week + index, "incoming": step.incoming,
                     "outgoing": step.outgoing, "projected_net": step.net_expected_points,
                     "bank_tenths": step.state.bank_tenths, "next_free_transfers": step.state.free_transfers}
                    for index, step in enumerate(path.weeks)
                ]
            else:
                move = optimize(rolling, state, horizon, free_transfer_cap=rules.free_transfer_cap,
                                hit_cost=rules.hit_cost, max_transfers=limit, include_captain=True)
                row = describe(move)
                row["rolling_objective"] = move.net_expected_points if horizon > 1 else None
            alternatives[name] = row
            moves[name] = move
        except NoLegalPlan:
            alternatives[name] = {"status": "infeasible"}
    feasible = [name for name, row in alternatives.items() if row["status"] == "feasible"]
    if not feasible:
        raise ValueError("No legal squad recommendation with the supplied state and official coverage")
    recommended = max(feasible, key=lambda name: (alternatives[name]["expected_net"], -len(alternatives[name]["incoming"])))
    hold = alternatives["hold"].get("expected_net")
    if hold is not None:
        for row in alternatives.values():
            if row["status"] == "feasible":
                row["net_delta_vs_hold"] = row["expected_net"] - hold
    available_chips = sorted({a.chip.value for a in rules.chips.allowances
                              if a.first_week <= snapshot.week <= a.last_week
                              and sum(c == a.chip and a.first_week <= w <= a.last_week
                                      for w, c in inventory.played) < a.count
                              and not (a.chip == Chip.FREE_HIT and
                                       violates_free_hit_gap(rules.chips, inventory, snapshot.week))})
    chip_scenarios, rolling_wildcard = {}, None
    if compare_chips and available_chips and alternatives["immediate_free"]["status"] == "feasible":
        for option in chip_options(rolling, state, inventory, rules.chips, snapshot.week, 1,
                                   free_transfer_cap=rules.free_transfer_cap, hit_cost=rules.hit_cost,
                                   free_only=True, include_captain=True):
            if option.chip is not None:
                row = describe(option.transfer, option.chip, option.carried)
                row["net_delta_vs_free_no_chip"] = row["expected_net"] - alternatives["immediate_free"]["expected_net"]
                chip_scenarios[option.chip.value] = row
    if "wildcard" in chip_scenarios and days > 1:
        wildcard_rules = replace(rules.chips, allowances=tuple(
            window for window in rules.chips.allowances if window.chip == Chip.WILDCARD
        ))
        try:
            free, wildcard = chip_options(rolling, state, inventory, wildcard_rules, snapshot.week, days,
                                          free_transfer_cap=rules.free_transfer_cap, hit_cost=rules.hit_cost,
                                          free_only=True, include_captain=True)
        except NoLegalPlan:
            rolling_wildcard = {"status": "no_legal_full_horizon"}
        else:
            rolling_wildcard = {
                "status": "feasible",
                "horizon_gameweeks": days, "club_games": club_games,
                "objective": "Fixed ownership, XI points each week and captain points in the first week",
                "ordinary": describe(free.transfer, carried=free.carried),
                "wildcard": describe(wildcard.transfer, wildcard.chip, wildcard.carried),
                "ordinary_projected_net": free.expected_points,
                "wildcard_projected_net": wildcard.expected_points,
                "net_delta": wildcard.expected_points - free.expected_points,
            }
    finalized = [e["id"] for e in bootstrap["events"] if e["id"] < snapshot.week and e["finished"] and e["data_checked"]]
    pending = [e["id"] for e in bootstrap["events"] if e.get("is_current") and e["id"] < snapshot.week and e["id"] not in finalized]
    audit = None
    if decision_audit:
        audit = common_continuation(alternatives, moves, recommended, rolling, snapshot, rules)
        audit["immediate_risk"] = scenario_audit(snapshot, alternatives, recommended, unavailable=unavailable)
    return dict(week=snapshot.week, deadline=snapshot.deadline.isoformat(), champion="Recent Five", model_version="recent-five/operations-v1",
                latest_checked_week=max(finalized, default=None), provisional_weeks=pending,
                freshness={key: evidence.available_at.isoformat() for key, (_, evidence) in captures.items()},
                club_games=club_games, horizon_gameweeks=days,
                clubs_with_shorter_horizon=sorted(club for club in {p.club for p in snapshot.players}
                                                 if elapsed[club] < club_games),
                blanks=sorted(set(r["id"] for r in bootstrap["teams"]) - counts.keys()),
                doubles={club: n for club,n in counts.items() if n > 1},
                rules_source=rules.source, recorded_played_chips=inventory.played, eligible_chips=available_chips,
                forecast_method="trailing completed fixture average for double Gameweek" if double else "Recent Five Gameweeks",
                player_forecasts=[{"id": p, "points": score, **availability[p]} for p, score in points.items()],
                alternatives=alternatives, recommendation=recommended, chip_scenarios=chip_scenarios, rolling_wildcard_sensitivity=rolling_wildcard, decision_policy="immediate_net_then_fewer_transfers",
                decision_audit=audit,
                rolling_type="sequential free-only" if rolling_sequence else "fixed post-transfer squad",
                limitations=["Chips held in recommendations. Separate chip comparisons omit future opportunity cost",
                             "Rolling uses current prices and caps each club at three or five matches",
                             "Known absences block selection. Dated injury returns are estimates and partial rounds prorate points",
                             "Checked trailing minutes and starts are descriptive. Predictive event models are unavailable", "Advanced manager, injury and tactical effects not modeled",
                             "Gross adds the captain forecast. Autosubs and vice fallback are excluded"])


def render(report):
    row = report["alternatives"][report["recommendation"]]
    lines = [f'Gameweek {report["week"]} | {report["mode"]}',
             f'Latest checked GW {report["latest_checked_week"]} | deadline {report["deadline"]}',
             f'Provisional rounds {report["provisional_weeks"]} | latest receipt {max(report["freshness"].values())}',
             f'{report["champion"]} ({report["model_version"]}) | {report["forecast_method"]}',
             f'Incoming {row["incoming"]} | outgoing {row["outgoing"]}',
             f'Bank {row["bank_tenths"]/10:.1f}m | next free transfers {row["next_free_transfers"]}',
             f'XI {row["xi"]} | formation {row["formation"]} | bench {row["bench"]}',
             f'Captain {row["captain"]} | vice {row["vice"]} | chips held',
             f'Expected gross {row["expected_gross"]:.2f} | net {row["expected_net"]:.2f} ({row["hits"]} hit points)',
             f'Rolling comparison over {report["club_games"]} club matches | {report["rolling_type"]}',
             "Alternative expected net: " + ", ".join(f'{name} {alt["expected_net"]:.2f}'
                for name, alt in report["alternatives"].items() if alt["status"] == "feasible")]
    people = {p["id"]: p for p in report["player_forecasts"]}
    for player in (*row["xi"], *row["bench"]):
        info = people[player]
        notes = f' | status {info["status"]}' if info["status"] != "a" else ""
        if info.get("news"):
            notes += f' | {info["news"]}'
        display = info["name"] or player
        lines.append(f'{display} ({player}) | projected {info["points"]}{notes}')
    for chip, scenario in report["chip_scenarios"].items():
        lines.append(f'{chip} immediate net {scenario["expected_net"]:.2f} | future opportunity cost unknown')
    wildcard = report.get("rolling_wildcard_sensitivity")
    if wildcard and wildcard["status"] == "feasible":
        lines.append(f'Rolling Wildcard sensitivity ({wildcard["club_games"]} club matches) | '
                     f'Wildcard {wildcard["wildcard_projected_net"]:.2f} | '
                     f'ordinary {wildcard["ordinary_projected_net"]:.2f} | '
                     f'{wildcard["objective"]}')
    if report["decision_audit"]:
        audit = report["decision_audit"]
        lines.append(f'Unpromoted common-continuation challenger | {audit["rolling_challenger"]}')
        for name, score in audit["alternatives"].items():
            if score["status"] == "feasible":
                lines.append(f'{name} | common-continuation projected net {score["cumulative_expected_net"]:.2f}')
    return "\n".join(lines + report["limitations"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("squad", type=Path)
    parser.add_argument("--squad-format", choices=("json", "transcription"), default="json")
    parser.add_argument("--rules", required=True, type=Path)
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--sha256")
    parser.add_argument("--club-games", type=int, choices=(3, 5), default=5)
    parser.add_argument("--allow-hit", action="store_true")
    parser.add_argument("--compare-chips", action="store_true")
    parser.add_argument("--rolling-sequence", action="store_true")
    parser.add_argument("--decision-audit", action="store_true")
    parser.add_argument("--format", choices=("json", "text"), default="text")
    parser.add_argument("--prior-archives", type=Path)
    parser.add_argument("--settlements", type=Path)
    opts = parser.parse_args()
    if bool(opts.prior_archives) != bool(opts.settlements) or opts.archive and opts.prior_archives:
        parser.error("Live settlement requires both prior archive and separate output directories")
    snapshot, captured = inputs(opts.archive, opts.sha256)
    settings = (parse_transcription(opts.squad.read_text(encoding="utf-8"))
                if opts.squad_format == "transcription" else read(opts.squad))
    result = advise(snapshot, captured, settings, read(opts.rules),
                    club_games=opts.club_games, allow_hit=opts.allow_hit,
                    compare_chips=opts.compare_chips, rolling_sequence=opts.rolling_sequence, decision_audit=opts.decision_audit)
    result["mode"] = "historical input demonstration" if opts.archive else "private on-demand advice"
    if opts.prior_archives:
        repository = Path(__file__).resolve().parents[1]
        protected = (opts.prior_archives, repository / "experiments/prospective", repository / "experiments/protocols")
        if any(opts.settlements.resolve().is_relative_to(path.resolve()) for path in protected):
            parser.error("Settlement output must be outside the frozen archive directory")
        result["prior_audit"] = settle_archives(opts.prior_archives, opts.settlements)
    else:
        result["prior_audit"] = "No frozen archive supplied. Prospective comparison unavailable."
    print(json.dumps(result, indent=2) if opts.format == "json" else render(result) + "\n" + str(result["prior_audit"]))


if __name__ == "__main__":
    main()
