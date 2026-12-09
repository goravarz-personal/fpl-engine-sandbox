"""Evaluate opponent adjustment of player shot rates using checked appearance exposures."""

from collections import defaultdict
from datetime import timedelta
import json
from statistics import mean

from fpl_engine.forecast import before_deadline
from research.tools.commentary_exposure import METRICS, load_exposure, predict, score


def opponent_factor(training, player, role, opponent, metric):
    """Shrink an opponent's prior role count per minute toward the league role rate."""
    role_sample = [row for row in training if row["role"] == role and row["player"] != player]
    opposing = [row for row in role_sample if row["opponent"] == opponent]
    fixtures = len({row["fixture"] for row in opposing})
    if fixtures < 2:
        return 1, fixtures
    league = sum(row[metric] for row in role_sample) / sum(row["minutes"] for row in role_sample)
    if league <= 0:
        return 1, fixtures
    total = sum(row[metric] for row in opposing)
    exposure = sum(row["minutes"] for row in opposing)
    prior_minutes = 5 * exposure / fixtures
    return (total + prior_minutes * league) / ((exposure + prior_minutes) * league), fixtures


def comparison(rows, deadlines, *, strict):
    ordered = sorted(rows, key=lambda r: (r["kickoff"], r["fixture"], r["player"]))
    pooled, reports = defaultdict(list), {}
    for week, deadline in sorted(deadlines.items()):
        targets = [r for r in ordered if r["week"] == week]
        if not targets:
            continue
        training = [r for r in ordered if r["week"] < week and r["kickoff"] + timedelta(hours=3) < deadline
                    and (not strict or before_deadline(r["available_at"], deadline))]
        minutes = defaultdict(list)
        for row in training:
            minutes[row["player"]].append(row["minutes"])
        period = defaultdict(list)
        for target in targets:
            pid = target["player"]
            if not minutes[pid]:
                continue
            exposure = mean(minutes[pid][-5:]) / 90
            for metric in METRICS:
                common = predict(training, pid, metric)
                if common is None:
                    continue
                role, estimates = common
                factor, n = opponent_factor(training, pid, role, target["opponent"], metric)
                for group in ("all", role):
                    period[metric, group].append((target[metric], estimates["minute_shrinkage"] * exposure,
                                                  factor, n))
        for group, samples in period.items():
            pooled[group].extend(samples)
        reports[week] = summarize(period)
    return {"weeks": reports, "pooled": summarize(pooled)}


def summarize(grouped):
    result = {}
    for (metric, group), samples in sorted(grouped.items()):
        # score uses existing Poisson loss and explicit threshold conventions.
        neutral, adjusted = "opponent_neutral_rate", "opponent_adjusted_rate"
        rows = [(actual, {neutral: baseline, adjusted: baseline * factor})
                for actual, baseline, factor, _ in samples]
        metrics = score(rows, (neutral, adjusted))
        result[f"{metric}/{group}"] = {
            "n": len(samples), "with_opponent_support": sum(n >= 2 for _, _, _, n in samples),
            **metrics,
        }
    return result


def run():
    rows, deadlines, coverage, digests = load_exposure()
    return {"classification": "Exploratory chronological reconstruction; target squad and future publication unverified",
            "method": "Use previous positive minutes; add a role-opponent ratio with five pseudo fixtures and 2 observed opponent fixtures",
            "source_evidence": digests, "coverage": coverage,
            "retrospective": comparison(rows, deadlines, strict=False),
            "strict_receipts": comparison(rows, deadlines, strict=True)}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
