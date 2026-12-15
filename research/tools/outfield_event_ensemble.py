"""Fixed fixture-context probability blend on already-observed checked origins."""

from collections import defaultdict
import json
from statistics import mean

from fpl_engine.fixture_outcomes import checked_fixture_outcomes
from fpl_engine.forecast import before_deadline
from fpl_engine.input_archive import read_input_archive
from fpl_engine.usage_inputs import usage_labels
from research.tools.appearance_checkpoint import GW13, GW14, ROOT, SHA13, SHA14
from research.tools.joint_score_distribution import minute_band, read_checked
from research.tools.opponent_components import context_coverage

WEIGHT = 3
WINDOW = 5
MODELS = ("position", "recent", "venue", "minutes_hurdle", "ensemble")
EVENTS = ("goal", "assist", "clean_sheet_credit", "bonus", "points_7_plus")


def events(points, stats):
    result = {"points_7_plus": points >= 7}
    for name, field in (("goal", "goals_scored"), ("assist", "assists"),
                        ("clean_sheet_credit", "clean_sheets"), ("bonus", "bonus")):
        value = stats.get(field)
        if type(value) is int and value >= 0:
            result[name] = value > 0
    return result


def shrink(values, prior):
    return (sum(values) + WEIGHT * prior) / (len(values) + WEIGHT)


def predict(position, recent, venue):
    probabilities = {model: {} for model in MODELS}
    band_mass = {band: shrink([b == band for b, _, _ in recent],
                              mean(b == band for b, _, _ in position)) for band in range(3)}
    for event in EVENTS:
        if not (pool := [row[event] for _, _, row in position if event in row]):
            continue
        base = mean(pool)
        personal = shrink([row[event] for _, _, row in recent if event in row], base)
        contextual = shrink([row[event] for _, home, row in position
                             if home == venue and event in row], base)
        conditional = 0.0
        for band, mass in band_mass.items():
            role_band = shrink([row[event] for b, _, row in position
                                if b == band and event in row], base)
            conditional += mass * shrink([row[event] for b, _, row in recent
                                          if b == band and event in row], role_band)
        probabilities["position"][event] = base
        probabilities["recent"][event] = personal
        probabilities["venue"][event] = contextual
        probabilities["minutes_hurdle"][event] = conditional
        probabilities["ensemble"][event] = (personal + contextual + conditional) / 3
    return probabilities


def single_stats(raw):
    return {(row["id"], row["explain"][0]["fixture"]): row["stats"]
            for row in json.loads(raw)["elements"] if len(row["explain"]) == 1}


def forecasts(origin, captures):
    players = {p.player_id: p for p in origin.players if p.position != "GK"}
    fixtures = {f.fixture_id: f for f in origin.fixtures}
    raw = {}
    for name, (body, _) in captures.items():
        if name.startswith("raw_event_"):
            raw.update(single_stats(body))
    position, individual = defaultdict(list), defaultdict(list)
    named = {}
    context_coverage(origin, json.loads(captures["raw_bootstrap"][0]), match_squads=named)
    for label in usage_labels(origin, captures):
        player = players.get(label.player_id)
        fixture = fixtures[label.fixture_id]
        if (player is None or fixture.kickoff_at is None
                or not before_deadline(fixture.kickoff_at, label.available_at)):
            continue
        clubs = named.get(label.fixture_id, {}).get(label.player_id)
        home = player.club == fixture.home if clubs == {player.club} else None
        sample = (minute_band(label.minutes), home,
                  events(label.points, raw.get((label.player_id, label.fixture_id), {})))
        position[player.position].append(sample)
        individual[player.player_id].append((fixture.kickoff_at, fixture.fixture_id, sample))
    upcoming = defaultdict(list)
    for fixture in origin.fixtures:
        if fixture.week == origin.week:
            upcoming[fixture.home].append((fixture.fixture_id, True))
            upcoming[fixture.away].append((fixture.fixture_id, False))
    estimates = {}
    for pid, player in players.items():
        if len(upcoming[player.club]) != 1 or not position[player.position]:
            continue
        fid, venue = upcoming[player.club][0]
        recent = [item[2] for item in sorted(individual[pid])[-WINDOW:]]
        estimates[pid, fid] = predict(position[player.position], recent, venue)
    return estimates, {
        role: {"historical_fixtures": len(rows), "venue_bound": sum(home is not None for _, home, _ in rows)}
        for role, rows in position.items()
    }


def metrics(rows):
    bins = defaultdict(list)
    for _, probability, outcome in rows:
        bins[min(int(probability * 5), 4)].append((probability, outcome))
    ranked = sorted(rows, key=lambda row: (-row[1], row[0]))
    return {"n": len(rows), "brier": mean((p-y)**2 for _, p, y in rows),
            "bias": mean(p-y for _, p, y in rows), "top_20_hits": sum(y for _, _, y in ranked[:20]),
            "calibration": [{"bin": key, "n": len(rows), "predicted": mean(p for p, _ in rows),
                             "observed": mean(y for _, y in rows)} for key, rows in sorted(bins.items())]}


def evaluate(origin, predictions, receipts):
    outcome = checked_fixture_outcomes(origin, receipts)
    results = defaultdict(list)
    for key, stats in single_stats(receipts["event"][0]).items():
        pid, _ = key
        if key not in predictions or pid not in outcome.players:
            continue
        player = outcome.players[pid]
        labels = events(player.points, stats)
        for name, truth in labels.items():
            if any(name not in predictions[key][model] for model in MODELS):
                continue
            for model in MODELS:
                results[player.position, model, name].append((pid, predictions[key][model][name], truth))
    report = defaultdict(lambda: defaultdict(dict))
    for (role, model, event), rows in sorted(results.items()):
        report[role][model][event] = metrics(rows)
    return report


def run():
    origins = {}
    for week, path, digest in ((13, GW13, SHA13), (14, GW14, SHA14)):
        origin, captures = read_input_archive(path, digest)
        predictions, training = forecasts(origin, captures)
        receipts = read_checked(ROOT / f"gw{week}-checked-receipts.zip")
        origins[week] = {"input_sha256": digest,
                         "checked_sha256": {name: evidence.digest for name, (_, evidence) in receipts.items()},
                         "predicted_fixtures": len(predictions), "training": training,
                         "metrics": evaluate(origin, predictions, receipts)}
    return {"classification": "Already-observed retrospective outfield event calibration; no independent seal",
            "settings": {"recent_window": WINDOW, "prior_weight": WEIGHT,
                         "ensemble": "Equal recent, independently named venue and minute-band probabilities, no fitted weights"},
            "origins": origins}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
