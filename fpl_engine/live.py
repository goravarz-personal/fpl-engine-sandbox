"""Read prospective snapshots from an authenticated, normalized HTTPS feed."""

from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from fpl_engine.captaincy import select_captains
from fpl_engine.chips import Chip, ChipState, SeasonRules
from fpl_engine.forecast import HORIZONS, before_deadline, forecast, limit_to_club_games
from fpl_engine.planning import plan_chips, plan_sequence
from fpl_engine.snapshots import CaptureEvidence, load_deadline
from fpl_engine.transfers import SquadState, draft_squad, optimize
from fpl_engine.weekly import freeze_recommendation

MAX_PAYLOAD = 16 * 1024 * 1024


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


@dataclass(frozen=True)
class LiveFeed:
    base_url: str

    def capture(self, season: str, week: int, deadline: datetime, token: str):
        """Fetch only the three normalized snapshot resources using TLS and GET."""
        parsed = urlsplit(self.base_url)
        if (
            parsed.scheme != "https" or not parsed.hostname or parsed.username is not None
            or parsed.password is not None or parsed.query or parsed.fragment
            or not token or "\r" in token or "\n" in token
            or not season or not all(ch.isascii() and (ch.isalnum() or ch == "-") for ch in season)
            or week < 1
        ):
            raise ValueError("Expected an authenticated HTTPS feed and valid season/week")
        if not before_deadline(datetime.now(timezone.utc), deadline):
            raise ValueError("Live capture deadline has passed")
        client = build_opener(NoRedirect())
        root = f"{self.base_url.rstrip('/')}/{quote(season, safe='')}/{week}"
        captures = {}
        for resource in ("players", "fixtures", "history"):
            url = f"{root}/{resource}.json"
            request = Request(url, headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/json",
            }, method="GET")
            with client.open(request, timeout=15) as response:
                if response.status != 200 or response.headers.get_content_type() != "application/json":
                    raise ValueError(f"Feed returned an invalid {resource} response")
                data = response.read(MAX_PAYLOAD + 1)
            received = datetime.now(timezone.utc)
            if len(data) > MAX_PAYLOAD or not before_deadline(received, deadline):
                raise ValueError(f"{resource} exceeded its size limit or deadline")
            digest = sha256(data).hexdigest()
            captures[resource] = data, CaptureEvidence(
                url, digest, digest, received, received, "Authenticated HTTPS receipt",
            )
        return captures


def freeze_live_plan(
    destination: Path, *, feed, token: str | None, season: str, week: int,
    deadline: datetime, model_revision: str, squad: SquadState | None, horizon: int,
    rules: SeasonRules | None = None, inventory: ChipState = ChipState(), final_week: int = 38,
    capture_directory: Path | None = None,
    draft_budget_tenths: int | None = None,
    draft_policy: str = "projected",
    benchmark_destination: Path | None = None,
    prior_fixtures: float = 6,
    benchmark_policy: str = "matched_hold",
    availability_cap: bool = False,
    club_games: int | None = None,
    free_only: bool = False,
    role_window_trial: bool = False,
    usage_blend_trial: bool = False,
) -> str:
    """Read deadline data, derive one prospective recommendation, and freeze it."""
    if rules is not None:
        if rules.season != season:
            raise ValueError("Season does not match the rules profile")
        final_week = rules.final_week
    if horizon not in (1, *HORIZONS):
        raise ValueError("Unsupported planning horizon")
    if (squad is None) == (draft_budget_tenths is None):
        raise ValueError("Provide either an existing squad or a hypothetical draft budget")
    if benchmark_destination is not None and (
        destination.resolve() == benchmark_destination.resolve()
        or benchmark_destination.exists()
    ):
        raise ValueError("Benchmark requires a distinct unused path")
    if benchmark_policy not in {"matched_hold", "matched_lag", "budget_hold"} or (
        benchmark_destination is not None and benchmark_policy == "budget_hold" and squad is not None
    ):
        raise ValueError("Budget-hold comparison requires a hypothetical draft")
    if role_window_trial and usage_blend_trial:
        raise ValueError("Role-window and usage trials require distinct origins")
    immediate_trial = role_window_trial or usage_blend_trial
    if immediate_trial and (
        benchmark_policy != "matched_lag" or benchmark_destination is None or squad is None
        or not free_only or horizon != 1 or club_games is not None or prior_fixtures
        or availability_cap or inventory != ChipState() or rules is None
    ):
        raise ValueError("Immediate trial requires a matched free-only comparison without chips")
    captures = feed.capture(season, week, deadline, token)
    snapshot = load_deadline(season=season, week=week, deadline=deadline,
                             final_week=final_week,
                             **{name: captures[name] for name in ("players", "fixtures", "history")})
    if rules is not None and "raw_bootstrap" in captures:
        bootstrap = json.loads(captures["raw_bootstrap"][0])
        names = {"wildcard": Chip.WILDCARD, "freehit": Chip.FREE_HIT,
                 "bboost": Chip.BENCH_BOOST, "3xc": Chip.TRIPLE_CAPTAIN}
        official_windows = sorted(
            (names[row["name"]], row["start_event"], row["stop_event"], row["number"])
            for row in bootstrap["chips"]
        )
        planned_windows = sorted((row.chip, row.first_week, row.last_week, row.count)
                                 for row in rules.chips.allowances)
        if (official_windows != planned_windows
                or rules.final_week != max(row["id"] for row in bootstrap["events"])
                or rules.free_transfer_cap != 1 + bootstrap["game_settings"]["max_extra_free_transfers"]):
            raise ValueError("Rules profile differs from the current official bootstrap")
    if capture_directory is not None:
        capture_directory.mkdir()
        manifest = {}
        for name, (payload, evidence) in captures.items():
            (capture_directory / f"{name}.json").write_bytes(payload)
            manifest[name] = {
                "source": evidence.source, "sha256": evidence.digest,
                "received_at": evidence.available_at.isoformat(),
            }
        (capture_directory / "manifest.json").write_text(
            json.dumps(manifest, sort_keys=True, indent=2) + "\n", encoding="utf-8",
        )

    def project(prior, cap=False, gameweek_form=None):
        return forecast(
            start_week=week, deadline=deadline, players_captured_at=snapshot.players_captured_at,
            fixtures_captured_at=snapshot.fixtures_captured_at, players=snapshot.players,
            fixtures=snapshot.fixtures, history=snapshot.history, covered_weeks=snapshot.covered_weeks,
            final_week=final_week, prior_fixtures=prior, availability_cap=cap,
            gameweek_form=gameweek_form, **({"forecast_weeks": 1} if gameweek_form else {}),
        )

    form = "role_windows" if role_window_trial else "recent_five" if usage_blend_trial else None
    forecasts = project(prior_fixtures, availability_cap, form)
    if usage_blend_trial:
        from fpl_engine.usage_blend import blend_usage
        from fpl_engine.usage_inputs import usage_labels
        forecasts = blend_usage(snapshot, forecasts, usage_labels(snapshot, captures))
    if club_games is not None:
        forecasts = limit_to_club_games(forecasts, snapshot.fixtures, week, club_games)
    drafted = squad is None
    if drafted:
        if "raw_bootstrap" in captures:
            budget = json.loads(captures["raw_bootstrap"][0])["game_settings"]["squad_total_spend"]
            if draft_budget_tenths > budget:
                raise ValueError("Draft budget exceeds the official budget")
        squad = draft_squad(forecasts, draft_budget_tenths, policy=draft_policy)

    def state_digest(state):
        binding = (sorted(state.purchase_prices), state.bank_tenths, state.free_transfers, inventory.played)
        return sha256(json.dumps(binding, sort_keys=True).encode()).hexdigest()

    length = min(horizon, final_week - week + 1)
    chip = None
    def immediate_trial_choice(estimates):
        return optimize(
            estimates, squad, 1, free_transfer_cap=rules.free_transfer_cap,
            hit_cost=rules.hit_cost, max_transfers=squad.free_transfers,
        )

    if immediate_trial:
        transfer = immediate_trial_choice(forecasts)
    elif drafted and draft_policy == "budget_hold":
        transfer = optimize(forecasts, squad, 1, max_transfers=0)
    elif rules is None:
        transfer = plan_sequence(forecasts, squad, length, free_only=free_only).weeks[0]
    else:
        planned = plan_chips(
            forecasts, squad, week, length, rules=rules.chips, inventory=inventory,
            free_transfer_cap=rules.free_transfer_cap, hit_cost=rules.hit_cost, free_only=free_only,
        ).first
        chip, transfer = planned.chip, planned.transfer

    def freeze_choice(path, transfer, chip, policy, initial, estimates, prior, cap, games, form=None):
        lineup = transfer.weekly_lineups[0]
        scores = {entry.player.player_id: entry.weekly_points[0] for entry in estimates}

        def bench_rank(player):
            score = scores[player]
            return (score is None, -score if score is not None else 0, player)

        bench = tuple(sorted(set(dict(transfer.state.purchase_prices)) - set(lineup), key=bench_rank))
        captain, vice = select_captains(lineup, estimates, snapshot)
        # Use only this week's XI forecast. Transfer plans can report a multiweek objective.
        expected = sum(scores[player] for player in lineup) - transfer.hit_points + scores[captain]
        if chip == Chip.TRIPLE_CAPTAIN:
            expected += scores[captain]
        if chip == Chip.BENCH_BOOST:
            expected += sum(scores[player] for player in bench)
        return freeze_recommendation(
            path, season=season, week=week, deadline=deadline, model_revision=model_revision,
            input_digests=tuple(evidence.digest for _, evidence in captures.values()),
            starters=lineup, bench=bench, captain=captain, vice=vice, hit_points=transfer.hit_points,
            chip=chip, incoming=transfer.incoming, outgoing=transfer.outgoing,
            hypothetical_draft=drafted, policy=policy,
            expected_net_points=expected, forecast_prior_fixtures=prior,
            initial_state_sha256=state_digest(initial), availability_cap=cap,
            forecasting_settings={"club_games": games, "free_only": free_only,
                                  **({"gameweek_form": form} if form else {})},
            player_forecasts=scores if form else None,
        )

    benchmark = None
    baseline_chip = None
    baseline = squad
    baseline_prior = prior_fixtures
    baseline_cap = availability_cap
    baseline_forecast = forecasts
    if benchmark_destination is not None:
        if benchmark_policy == "budget_hold":
            baseline = draft_squad(forecasts, draft_budget_tenths, policy="budget_hold")
            benchmark = optimize(forecasts, baseline, 1, max_transfers=0)
        elif benchmark_policy == "matched_lag":
            baseline_prior = 0
            baseline_cap = False
            baseline_forecast = project(baseline_prior, gameweek_form="recent_five" if immediate_trial else None)
            if immediate_trial:
                benchmark = immediate_trial_choice(baseline_forecast)
            elif rules is None:
                benchmark = plan_sequence(baseline_forecast, baseline, length, free_only=free_only).weeks[0]
            else:
                option = plan_chips(
                    baseline_forecast, baseline, week, length, rules=rules.chips, inventory=inventory,
                    free_transfer_cap=rules.free_transfer_cap, hit_cost=rules.hit_cost, free_only=free_only,
                ).first
                baseline_chip, benchmark = option.chip, option.transfer
        elif rules is None:
            benchmark = optimize(forecasts, baseline, 1, max_transfers=0)
        else:
            option = plan_chips(
                forecasts, baseline, week, length, rules=rules.chips, inventory=inventory,
                free_transfer_cap=rules.free_transfer_cap, hit_cost=rules.hit_cost, max_transfers=0,
            ).first
            baseline_chip, benchmark = option.chip, option.transfer
    digest = freeze_choice(destination, transfer, chip, draft_policy if drafted else None,
                           squad, forecasts, prior_fixtures, availability_cap, club_games,
                           "usage_blend" if usage_blend_trial else form)
    if benchmark is not None:
        freeze_choice(benchmark_destination, benchmark, baseline_chip, benchmark_policy,
                      baseline, baseline_forecast, baseline_prior, baseline_cap,
                      None if benchmark_policy == "matched_lag" else club_games,
                      "recent_five" if immediate_trial else None)
    return digest
