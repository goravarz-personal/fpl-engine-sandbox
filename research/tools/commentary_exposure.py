"""Replay player shot rates only on reconciled named positive match exposure."""

from collections import Counter, defaultdict
from datetime import datetime, timedelta
from hashlib import sha256
import json
from math import exp, lgamma, log
from statistics import mean
from zipfile import ZipFile

from fpl_engine.event_training import fixture_event_values
from fpl_engine.fixture_outcomes import checked_fixture_outcomes
from fpl_engine.forecast import before_deadline
from fpl_engine.providers import LEAGUE
from fpl_engine.official import API
from fpl_engine.input_archive import read_input_archive
from research.tools.appearance_checkpoint import GW13, GW14, ROOT as OFFICIAL, SHA13, SHA14
from research.tools.historical_context_readiness import INDEX, INDEX_SHA, load_index
from research.tools.joint_score_distribution import read_checked
from research.tools.official_team_shots import ARCHIVES, ROOT, run as official_shots
from research.tools.player_commentary_evidence import GROUPS, MANIFESTS, TEAM_SHOT_BATCHES, captures

POSITIONS = {"Goalkeeper", "Defender", "Midfielder", "Forward"}
METRICS = ("attempts", "on_target")
METHODS = ("role", "individual", "minute_shrinkage")


def official_events(weeks=range(8, 15)):
    """Recover positive checked match outcomes while retaining actual receipt times."""
    _, source = read_input_archive(GW13, SHA13)
    bootstrap = json.loads(source["raw_bootstrap"][0])
    valid = {e["id"] for e in bootstrap["events"] if e["finished"] and e["data_checked"]}
    result = {}
    for week in range(8, 13):
        payload, receipt = source[f"raw_event_{week}"]
        if week not in valid or not receipt.source.endswith(f"/event/{week}/live/"):
            raise ValueError("Ineligible historical FPL event")
        result[week] = payload, receipt.available_at, None
    for week, path, digest in ((13, GW13, SHA13), (14, GW14, SHA14)):
        snapshot, _ = read_input_archive(path, digest)
        receipts = read_checked(OFFICIAL / f"gw{week}-checked-receipts.zip")
        settled = checked_fixture_outcomes(snapshot, receipts, audit_same_round_kickoff_revision=True)
        payload, receipt = receipts["event"]
        result[week] = payload, receipt.available_at, set(settled.players)
    extended = sorted(set(weeks) & set(range(3, 8)))
    if extended:
        if sha256(INDEX.read_bytes()).hexdigest() != INDEX_SHA:
            raise ValueError("Extended FPL context archive digest changed")
        with ZipFile(INDEX) as archive:
            flags = {r["id"]: r for r in json.loads(archive.read("bootstrap.json"))["events"]}
            receipts = json.loads(archive.read("receipts.json"))
            for week in extended:
                payload = archive.read(f"event_{week}.json")
                receipt = receipts[f"event_{week}"]
                available = datetime.fromisoformat(receipt["available_at"])
                captured = datetime.fromisoformat(receipt["captured_at"])
                if (not flags[week]["finished"] or not flags[week]["data_checked"]
                        or available.utcoffset() is None or captured.utcoffset() is None or available < captured
                        or receipt["source"] != API + f"event/{week}/live/"
                        or sha256(payload).hexdigest() != receipt["digest"]):
                    raise ValueError("Extended FPL history is not a bound checked event")
                result[week] = payload, available, None
    return result


def explicit_minutes(payload, admitted):
    """Keep exact single-fixture starts and positive FPL minutes."""
    result = {}
    for row in json.loads(payload)["elements"]:
        if (admitted is not None and row["id"] not in admitted) or len(row["explain"]) != 1:
            continue
        explanation, = row["explain"]
        values = fixture_event_values(row, explanation, single_club_fixture=True)
        minutes, starts = values.get("minutes"), values.get("starts")
        if type(minutes) is not int or type(starts) is not int or not 0 < minutes <= 90 or starts not in (0, 1):
            continue
        key = explanation["fixture"], row["id"]
        if key in result:
            raise ValueError("Duplicate checked player-fixture")
        result[key] = minutes, starts
    return result


def side_samples(fixture, lineup, substitutions, shots, codes, labels, totals):
    """Admit zero shots only on a fully reconciled side with positive minutes."""
    if not totals["attempts_reconciled"] or not totals["on_target_reconciled"]:
        return [], "team_totals_disagree"
    roster = {str(row["id"]): row for row in lineup["players"]}
    if len(roster) != len(lineup["players"]):
        return [], "duplicate_roster"
    named = {str(item) for line in lineup["formation"]["lineup"] for item in line}
    if len(named) != 11 or not named <= roster.keys():
        return [], "invalid_lineup_substitutions"
    active, entered = set(named), set()
    for step in sorted(substitutions, key=lambda item: item.get("timestamp", "")):
        on, off = str(step.get("playerOnId")), str(step.get("playerOffId"))
        if off not in active or on not in roster or on in named or on in entered:
            return [], "invalid_lineup_substitutions"
        active.remove(off)
        active.add(on)
        entered.add(on)
    positive = {p for p in roster if (fixture, codes.get(p)) in labels}
    if positive != named | entered:
        return [], "incomplete_player_minutes"
    if any(pid in shots for pid in roster.keys() - positive):
        return [], "attempt_without_exposure"
    samples = []
    for pid in sorted(positive):
        fpl = codes[pid]
        minutes, starts = labels[fixture, fpl]
        if starts != (pid in named):
            return [], "start_disagrees"
        role = roster[pid]["position"] if starts else roster[pid].get("subPosition")
        counts = shots.get(pid, {})
        attempts, on_target = (counts.get(key, 0) for key in METRICS)
        if role not in POSITIONS or not 0 <= on_target <= attempts:
            return [], "ambiguous_role_or_attempts"
        samples.append({"player": fpl, "role": role, "minutes": minutes, "starts": starts,
                        "attempts": attempts, "on_target": on_target})
    if any(sum(row[m] for row in samples) != totals["official_team_statistics"][m] for m in METRICS):
        return [], "player_totals_disagree"
    return samples, None



def event_gap(official, commentary, *, admitted):
    """Quantify differences without netting excess and missing descriptions."""
    counts = Counter()
    for metric, field in (("attempts", "shots"), ("on_target", "shots_on_target")):
        expected = official.get(field)
        if expected is None:
            counts[f"{metric}_unknown_official_sides"] += 1
            continue
        counts[f"{metric}_reported_official"] += expected
        if not admitted:
            counts[f"{metric}_excluded_from_exposure"] += expected
        observed = commentary.get(metric) if commentary is not None else None
        if observed is None:
            counts[f"{metric}_without_commentary_side"] += expected
            continue
        counts[f"{metric}_fewer_descriptions"] += max(0, expected - observed)
        counts[f"{metric}_extra_descriptions"] += max(0, observed - expected)
    return counts


def load_exposure(weeks=range(8, 15)):
    snapshot, bootstrap = load_index()
    calendar = {f.fixture_id: f for f in snapshot.fixtures}
    counts = Counter((f.week, club) for f in snapshot.fixtures for club in (f.home, f.away))
    mapping = defaultdict(set)
    for player in bootstrap["elements"]:
        mapping[str(player["code"])].add(player["id"])
    codes = {code: next(iter(ids)) for code, ids in mapping.items() if len(ids) == 1}
    events = official_events(weeks)
    deadlines = {e["id"]: datetime.fromisoformat(e["deadline_time"]) for e in bootstrap["events"]}
    rows, coverage, digests = [], {}, {}
    shot_batches = {batch: official_shots(batch=batch)["fixtures"]
                    for batch in sorted({TEAM_SHOT_BATCHES[week] for week in weeks})}
    for week in weeks:
        group = GROUPS[week]
        source = ROOT / f"experiments/diagnostics/gw{week}-player-commentary-coverage.json"
        raw = source.read_bytes()
        report = json.loads(raw)
        manifest = MANIFESTS[week].read_bytes()
        page_receipts = json.loads(manifest)
        expected = sha256(manifest).hexdigest()
        if report["commentary_manifest_sha256"] != expected or report["fixture_context_sha256"] != ARCHIVES[group]:
            raise ValueError("Commentary replay evidence binding changed")
        digests[week] = {"derived_artifact": sha256(raw).hexdigest(), "official_event": sha256(events[week][0]).hexdigest(),
                         "commentary_manifest": expected}
        labels = explicit_minutes(events[week][0], events[week][2])
        rejected, differences = Counter(), Counter()
        accepted = 0
        with ZipFile(ROOT / "experiments/context" / group / "captures.zip") as bundle:
            for fixture_id, code, evidence, mapped_at in captures(week):
                target = report["fixtures"].get(fixture_id)
                if target is None:
                    rejected["commentary_unavailable"] += 2
                    for official_side in shot_batches[TEAM_SHOT_BATCHES[week]][fixture_id]["teams"].values():
                        differences.update(event_gap(official_side, None, admitted=False))
                    continue
                fid = int(fixture_id)
                fixture = calendar[fid]
                if fixture.week != week or fixture.finished is not True or fixture.kickoff_at is None:
                    raise ValueError("Unverified checked match")
                proved_shots = shot_batches[TEAM_SHOT_BATCHES[week]][fixture_id]
                available_at = max(mapped_at, datetime.fromisoformat(proved_shots["available_at"]),
                                   *(datetime.fromisoformat(page["received_at"]) for page in page_receipts[fixture_id]))
                if (target["provider_match"] != code
                        or datetime.fromisoformat(target["available_at"]) != available_at):
                    raise ValueError("Commentary fixture or aggregate receipt time changed")
                binding = json.loads(bundle.read(f"{fid}/evidence.json"))
                raw_events = bundle.read(f"{fid}/events.json")
                receipt = binding["receipts"]["events"]
                if (receipt["source"] != f"{LEAGUE}v1/matches/{code}/events"
                        or sha256(raw_events).hexdigest() != receipt["sha256"]):
                    raise ValueError("Match substitution receipt changed")
                match_events = json.loads(raw_events)
                for side, club in (("home", fixture.home), ("away", fixture.away)):
                    totals = target["teams"][side]
                    official = proved_shots["teams"][side]
                    if counts[week, club] != 1:
                        rejected["multiple_club_fixtures"] += 1
                        differences.update(event_gap(official, totals["commentary"], admitted=False))
                        continue
                    if totals["official_team_statistics"] != {
                        "attempts": official.get("shots"), "on_target": official.get("shots_on_target")
                    }:
                        raise ValueError("Commentary denominator is not the official team total")
                    items, problem = side_samples(fid, evidence["lineups"][f"{side}_team"],
                                                  match_events[f"{side}Team"]["subs"],
                                                  target["provider_player_attempts"], codes,
                                                  labels, totals)
                    differences.update(event_gap(official, totals["commentary"], admitted=problem is None))
                    if problem:
                        rejected[problem] += 1
                        continue
                    accepted += 1
                    available = max(events[week][1], available_at)
                    opponent = fixture.away if side == "home" else fixture.home
                    rows.extend(row | {"week": week, "fixture": fid, "club": club, "opponent": opponent,
                                        "kickoff": fixture.kickoff_at, "available_at": available} for row in items)
        coverage[week] = {"reconciled_sides": accepted, "rejected_sides": dict(rejected),
                          "event_gaps": dict(differences)}
    return rows, deadlines, coverage, digests


def predict(training, player, metric):
    """Compare role and last-five individual rates on the same support."""
    personal = [r for r in training if r["player"] == player][-5:]
    if not personal:
        return None
    role = personal[-1]["role"]
    positional = [r for r in training if r["role"] == role and r["player"] != player]
    if not positional:
        return None
    role_rate = 90 * sum(r[metric] for r in positional) / sum(r["minutes"] for r in positional)
    attempts = sum(r[metric] for r in personal)
    minutes = sum(r["minutes"] for r in personal)
    return role, {
        "role": role_rate, "individual": 90 * attempts / minutes,
        "minute_shrinkage": 90 * (attempts + 5 * role_rate) / (minutes + 450),
    }


def score(labels, methods=METHODS):
    return {method: {"count_mae": mean(abs(a - estimate[method]) for a, estimate in labels),
                     "any_shot_brier": mean(((1-exp(-est[method])) - (actual > 0))**2
                                            for actual, est in labels),
                     "two_plus_brier": mean(((1-exp(-est[method])*(1 + est[method])) - (actual >= 2))**2
                                             for actual, est in labels),
                     "count_log_loss": mean(rate - actual*log(max(1e-15, rate)) + lgamma(actual + 1)
                                            for actual, est in labels for rate in (est[method],))}
            for method in methods}


def replay(rows, deadlines, *, strict, prior_minutes=False):
    ordered = sorted(rows, key=lambda r: (r["kickoff"], r["fixture"], r["player"]))
    result = {}
    combined = defaultdict(list)
    for week, deadline in sorted(deadlines.items()):
        targets = [r for r in ordered if r["week"] == week]
        if not targets:
            continue
        training = [r for r in ordered if r["week"] < week and r["kickoff"] + timedelta(hours=3) < deadline
                    and (not strict or before_deadline(r["available_at"], deadline))]
        grouped = defaultdict(list)
        previous_minutes = defaultdict(list)
        for row in training:
            previous_minutes[row["player"]].append(row["minutes"])
        for target in targets:
            for metric in METRICS:
                projection = predict(training, target["player"], metric)
                if projection is None:
                    continue
                role, rates = projection
                # Both offsets are conditional on appearance in the observed cohort.
                # Only the sensitivity arm derives the offset from prediction-time history.
                minutes = (mean(previous_minutes[target["player"]][-5:]) if prior_minutes else target["minutes"])
                adjusted = {method: rate * minutes / 90 for method, rate in rates.items()}
                for stratum in ("all", role):
                    grouped[metric, stratum].append((target[metric], adjusted))
                    combined[metric, stratum].append((target[metric], adjusted))
        result[week] = {"training_rows": len(training), "target_rows": len(targets), "metrics": {
            f"{metric}/{group}": {"n": len(labels), "observed_zero": sum(v == 0 for v, _ in labels),
                                  "methods": score(labels)}
            for (metric, group), labels in sorted(grouped.items())
        }}
    return {"minute_offset": "own_recent_positive" if prior_minutes else "observed_target",
            "weeks": result, "pooled": {
        f"{metric}/{group}": {"n": len(labels), "observed_zero": sum(v == 0 for v, _ in labels),
                              "methods": score(labels)}
        for (metric, group), labels in sorted(combined.items())
    }}


def run(weeks=range(8, 15)):
    rows, deadlines, coverage, digests = load_exposure(weeks)
    return {"classification": "Retrospective shot rates conditional on observed positive minutes; no prospective xG or complete appearance forecast",
            "evidence": digests, "coverage": coverage, "positive_appearance_rows": len(rows),
            "zero_shot_appearances": sum(r["attempts"] == 0 for r in rows),
            "retrospective": replay(rows, deadlines, strict=False),
            "prior_minutes_sensitivity": replay(rows, deadlines, strict=False, prior_minutes=True),
            "strict_receipts": replay(rows, deadlines, strict=True)}


if __name__ == "__main__":
    from argparse import ArgumentParser

    parser = ArgumentParser(description=__doc__)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--include-gw7", action="store_true")
    selection.add_argument("--first-week", type=int, choices=range(3, 9), default=8)
    args = parser.parse_args()
    weeks = range(7 if args.include_gw7 else args.first_week, 15)
    print(json.dumps(run(weeks), sort_keys=True, separators=(",", ":")))
