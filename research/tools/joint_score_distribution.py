"""Retrospective fixed player-points PMF comparison on archived official inputs."""

from collections import Counter, defaultdict
from datetime import datetime
import json
from statistics import mean
from zipfile import ZipFile

from fpl_engine.fixture_outcomes import checked_fixture_outcomes
from fpl_engine.forecast import before_deadline
from fpl_engine.input_archive import read_input_archive
from fpl_engine.snapshots import CaptureEvidence
from fpl_engine.usage_inputs import usage_labels
from research.tools.appearance_checkpoint import GW13, GW14, ROOT, SHA13, SHA14

BANDS = (0, 1, 2)
PRIOR_WEIGHT = 3
THRESHOLDS = (5, 7, 10, 15)
MODELS = ("position", "recent_shrunk", "minutes_hurdle")


def minute_band(minutes):
    return 0 if minutes == 0 else 1 if minutes < 60 else 2


def empirical(values):
    counts = Counter(values)
    total = counts.total()
    return {value: count / total for value, count in counts.items()}


def shrink(values, prior):
    counts = Counter(values)
    denominator = counts.total() + PRIOR_WEIGHT
    return {value: (counts[value] + PRIOR_WEIGHT * prior.get(value, 0)) / denominator
            for value in sorted(counts.keys() | prior.keys())}


def pmfs(position, recent):
    """Fit priors using (minute band, FPL points) pairs, including nonappearances."""
    role_points = empirical(score for _, score in position)
    role_bands = empirical(band for band, _ in position)
    recent_points = shrink((score for _, score in recent), role_points)
    bands = shrink((band for band, _ in recent), role_bands)
    hurdle = defaultdict(float)
    for band in BANDS:
        if not bands.get(band):
            continue
        conditioned = empirical(score for state, score in position if state == band) or role_points
        points = shrink((score for state, score in recent if state == band), conditioned)
        for score, probability in points.items():
            hurdle[score] += bands[band] * probability
    return {"position": role_points, "recent_shrunk": recent_points, "minutes_hurdle": dict(hurdle)}


def forecasts(snapshot, receipts):
    roles = {player.player_id: player.position for player in snapshot.players}
    by_position, by_player = defaultdict(list), defaultdict(list)
    fixtures = {fixture.fixture_id: fixture for fixture in snapshot.fixtures}
    labels = [label for label in usage_labels(snapshot, receipts)
              if fixtures[label.fixture_id].kickoff_at is not None
              and before_deadline(fixtures[label.fixture_id].kickoff_at, label.available_at)]
    for label in sorted(labels, key=lambda row: (fixtures[row.fixture_id].kickoff_at, row.fixture_id)):
        sample = minute_band(label.minutes), label.points
        by_position[roles[label.player_id]].append(sample)
        by_player[label.player_id].append(sample)
    return {pid: pmfs(by_position[role], by_player[pid][-5:])
            for pid, role in roles.items() if by_position[role]}


def quantile(distribution, alpha):
    cumulative = 0.0
    ordered = sorted(distribution)
    for value in ordered:
        cumulative += distribution[value]
        if cumulative >= alpha:
            return value
    return ordered[-1]


def summary(rows):
    """CRPS for integer scores, with no assumed parametric tail."""
    errors, crps, widths, contained = [], [], [], []
    below_support = above_support = 0
    for _, predicted, actual in rows:
        errors.append(sum(score * prob for score, prob in predicted.items()) - actual)
        lower, upper = quantile(predicted, .1), quantile(predicted, .9)
        widths.append(upper - lower)
        contained.append(lower <= actual <= upper)
        below_support += actual < min(predicted)
        above_support += actual > max(predicted)
        running = 0.0
        loss = 0.0
        for cutoff in range(min(min(predicted), actual), max(max(predicted), actual)):
            running += predicted.get(cutoff, 0.0)
            loss += (running - (actual <= cutoff)) ** 2
        crps.append(loss)

    tails = {}
    for cutoff in THRESHOLDS:
        cases = [(sum(p for score, p in pmf.items() if score >= cutoff), actual >= cutoff, pid)
                 for pid, pmf, actual in rows]
        buckets = defaultdict(list)
        for prob, label, _ in cases:
            buckets[min(int(prob * 5), 4)].append((prob, label))
        ranked = sorted(cases, key=lambda case: (-case[0], case[2]))
        tails[cutoff] = {"observed": sum(y for _, y, _ in cases),
                         "top_20_hits": sum(y for _, y, _ in ranked[:20]),
                         "brier": mean((p - y) ** 2 for p, y, _ in cases),
                         "calibration": [{"bin": b, "n": len(items),
                                          "predicted": mean(p for p, _ in items),
                                          "observed": mean(y for _, y in items)}
                                         for b, items in sorted(buckets.items())]}
    return {"n": len(rows), "mae": mean(map(abs, errors)),
            "rmse": mean(error * error for error in errors) ** .5,
            "crps": mean(crps), "tails": tails,
            "central_80_interval": {"observed_coverage": mean(contained), "mean_width": mean(widths)},
            "outside_empirical_support": {"below": below_support, "above": above_support}}


def evaluate(snapshot, estimates, receipts):
    settlements = checked_fixture_outcomes(snapshot, receipts)
    # Require exactly one labeled fixture. A single-match PMF cannot score a blank or double.
    single_match = {row["id"] for row in json.loads(receipts["event"][0])["elements"]
                    if len(row["explain"]) == 1}
    aligned = {pid: result for pid, result in settlements.players.items()
               if pid in estimates and pid in single_match}
    groups = {"all": aligned}
    for role in sorted({row.position for row in aligned.values()}):
        groups[role] = {pid: row for pid, row in aligned.items() if row.position == role}
    return {group: {model: summary([(pid, estimates[pid][model], row.points)
                                    for pid, row in sorted(labels.items())])
                    for model in MODELS}
            for group, labels in groups.items() if labels}


def read_checked(path):
    with ZipFile(path) as archive:
        metadata = json.loads(archive.read("settlement.json"))["sources"]
        return {
            name: (archive.read(f"{name}.json"), CaptureEvidence(
                **{**value, **{field: datetime.fromisoformat(value[field])
                               for field in ("captured_at", "available_at")}}))
            for name, value in metadata.items()
        }


def run():
    reports = {}
    for path, digest, checked in ((GW13, SHA13, "gw13-checked-receipts.zip"),
                                  (GW14, SHA14, "gw14-checked-receipts.zip")):
        origin, captures = read_input_archive(path, digest)
        predictions = forecasts(origin, captures)
        receipts = read_checked(ROOT / checked)
        reports[origin.week] = {"origin_sha256": digest,
                                "checked_sha256": {name: receipt.digest for name, (_, receipt) in receipts.items()},
                                "metrics": evaluate(origin, predictions, receipts)}
    return {"classification": "Retrospective single-fixture PMF audit; no independent seal",
            "configuration": {"recent_fixtures": 5, "prior_weight": PRIOR_WEIGHT,
                              "minutes_bins": ["0", "1–59", "60–90"]},
            "origins": reports}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
