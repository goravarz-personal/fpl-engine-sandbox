"""Coverage audit for the unregistered narrow xG research comparison."""

from collections import Counter, defaultdict
import json
from pathlib import Path

from fpl_engine.forecast import before_deadline
from fpl_engine.input_archive import read_input_archive
from fpl_engine.recommend import operational_forecasts, rules_from
from fpl_engine.usage_inputs import usage_labels
from research.tools.ability_form_backtest import predictions
from research.tools.appearance_checkpoint import GW13, GW14, SHA13, SHA14
from research.tools.opponent_components import context_coverage
from research.tools.underlying_event_coverage import explicit_number


def admitted_rows(snapshot, captures, identities):
    labels = {(row.player_id, row.fixture_id): row for row in usage_labels(snapshot, captures)}
    market = {p.player_id: p for p in snapshot.players}
    admitted = {}
    for name, (body, _) in captures.items():
        if not name.startswith("raw_event_"):
            continue
        for row in json.loads(body)["elements"]:
            if len(row["explain"]) != 1:
                continue
            fixture, = row["explain"]
            key = row["id"], fixture["fixture"]
            label = labels.get(key)
            if label is None:
                continue
            player = market[label.player_id]
            evidence = identities.get(key, ())
            if label.minutes and (len(evidence) != 1 or evidence[0][0] != player.club):
                continue
            xg = explicit_number(row["stats"].get("expected_goals"))
            goals = explicit_number(row["stats"].get("goals_scored"))
            if xg is not None and goals is not None:
                admitted[key] = {"minutes": label.minutes, "total_points": label.points,
                                 "goals_scored": goals, "expected_goals": xg, "position": player.position}
    return admitted


def variant(player, base, history, admitted):
    if base is None or player.position == "GK":
        return base, "champion_by_design"
    selected = sorted(history)[-12:]
    if len(selected) <= 5:
        return base, "no_older_window"
    rows = {}
    for week in selected:
        keys = [(player.player_id, obs.fixture_id) for obs in history[week]]
        if any(key not in admitted or admitted[key]["total_points"] != obs.points
               for key, obs in zip(keys, history[week], strict=True)):
            return base, "incomplete_fixture_labels"
        rows[week] = [admitted[key] for key in keys]
    if not any(row["minutes"] for week in selected[:-5] for row in rows[week]):
        return base, "no_older_minutes"
    _, comparison = predictions(rows)
    delta = comparison["older_xg_finishing_prior"] - comparison["recent_five"]
    return base + delta, "supported"


def run_origin(path, digest):
    snapshot, captures = read_input_archive(path, digest)
    bootstrap = json.loads(captures["raw_bootstrap"][0])
    profile = json.loads(Path("configs/official-2026-27.json").read_bytes())
    vectors, *_ = operational_forecasts(snapshot, captures, bootstrap, rules_from(profile, bootstrap), 3)
    counts = Counter(club for fixture in snapshot.fixtures if fixture.week == snapshot.week
                     for club in (fixture.home, fixture.away))
    if any(count > 1 for count in counts.values()):
        raise ValueError("Narrow xG audit requires one current fixture per club")
    identities = {}
    context_coverage(snapshot, bootstrap, appearances=identities)
    admitted = admitted_rows(snapshot, captures, identities)
    history = defaultdict(lambda: defaultdict(list))
    for row in snapshot.history:
        if row.week < snapshot.week and before_deadline(row.available_at, snapshot.deadline):
            history[row.player_id][row.week].append(row)
    players, reasons = {}, Counter()
    for row in vectors:
        pid = row.player.player_id
        base = row.weekly_points[0]
        if counts[row.player.club]:
            forecast, reason = variant(row.player, base, history[pid], admitted)
        else:
            forecast, reason = base, "no_target_fixture"
        reasons[reason] += 1
        if forecast != base:
            players[pid] = {"baseline": base, "xg": forecast}
    return {"week": snapshot.week, "source_sha256": digest, "admitted_rows": len(admitted),
            "coverage": reasons, "changed_predictions": players}


if __name__ == "__main__":
    result = {"classification": "Offline coverage audit, no prospective forecast",
              "origins": [run_origin(path, digest) for path, digest in ((GW13, SHA13), (GW14, SHA14))]}
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))
