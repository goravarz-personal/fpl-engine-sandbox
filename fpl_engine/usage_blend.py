"""Conservative usage estimates from checked, predeadline player labels."""
from collections import defaultdict
from dataclasses import replace
from statistics import mean

from sklearn.linear_model import LogisticRegression

from fpl_engine.forecast import before_deadline


def features(history):
    last = history[-1]
    return [mean(row[0] for row in history), mean(row[1] for row in history) / 90,
            last[0], last[1] / 90]


def blend_usage(snapshot, baseline, labels):
    by_week = defaultdict(list)
    players = {p.player_id: p for p in snapshot.players}
    for label in labels:
        if (label.week >= snapshot.week or not before_deadline(label.available_at, snapshot.deadline)
                or label.player_id not in players):
            raise ValueError("Usage labels must be available, prior and identity-matched")
        by_week[label.player_id, label.week].append(label)
    histories = defaultdict(list)
    pooled = defaultdict(list)
    training, targets = [], []
    for (player, _), rows in sorted(by_week.items()):
        starts = int(any(row.starts for row in rows))
        minutes = sum(row.minutes for row in rows)
        points = sum(row.points for row in rows)
        history = histories[player]
        if history:
            training.append(features(history[-3:]))
            targets.append(starts)
        history.append((starts, minutes, points))
        pooled[players[player].position, starts].append(minutes)
    if set(targets) != {0, 1}:
        raise ValueError("Checked usage labels do not cover both starting classes")
    model = LogisticRegression().fit(training, targets)
    enriched = []
    for entry in baseline:
        player = entry.player
        past = histories[player.player_id]
        points, = entry.weekly_points
        if (past and points is not None and any(
            f.week == snapshot.week and player.club in (f.home, f.away) for f in snapshot.fixtures
        )):
            started = pooled[player.position, 1]
            other = pooled[player.position, 0]
            if started and other:
                prob = model.predict_proba([features(past[-3:])])[0][1]
                expected = prob * mean(started) + (1 - prob) * mean(other)
                minutes = (mean(row[1] for row in past[-3:]) + expected) / 2
                points_per_minute = sum(row[2] for row in past[-5:]) / max(1, sum(row[1] for row in past[-5:]))
                points = .8 * points + .2 * minutes * points_per_minute
        enriched.append(replace(entry, weekly_points=(points,)))
    return tuple(enriched)
