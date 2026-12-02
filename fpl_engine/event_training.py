"""Construct event training rows from retained deadline inputs and later labels."""

from statistics import mean

from fpl_engine.context_inputs import FootballContext
from fpl_engine.football import build_features, model_features, official_fixture_load
from fpl_engine.forecast import Observation, before_deadline
from fpl_engine.models import EventRow

FEATURE_NAMES = ("home", "hours_since_confirmed_league_kickoff", "league_matches_in_seven_days",
                 "prior_fixture_points_mean", "prior_fixture_appearance_mean")


def event_row(snapshot, outcome: Observation, *, context: FootballContext | None = None) -> EventRow:
    """Join a finalized fixture label to the matching original deadline snapshot."""
    if outcome.week != snapshot.week or not before_deadline(snapshot.deadline, outcome.available_at):
        raise ValueError("Event label must match the target gameweek and postdate its deadline")
    if not (
        before_deadline(snapshot.players_captured_at, snapshot.deadline)
        and before_deadline(snapshot.fixtures_captured_at, snapshot.deadline)
    ):
        raise ValueError("Event features require deadline-verified player and fixture captures")
    players = [player for player in snapshot.players if player.player_id == outcome.player_id]
    fixtures = [fixture for fixture in snapshot.fixtures
                if fixture.fixture_id == outcome.fixture_id and fixture.week == snapshot.week]
    if len(players) != 1 or len(fixtures) != 1 or players[0].club not in (fixtures[0].home, fixtures[0].away):
        raise ValueError("Event label does not match one eligible player and scheduled fixture")
    player, fixture = players[0], fixtures[0]
    if fixture.kickoff_at is not None and not before_deadline(fixture.kickoff_at, outcome.available_at):
        raise ValueError("Event label availability must follow its scheduled kickoff")
    rest, congestion = official_fixture_load(snapshot, player.club)
    prior = [
        row for row in snapshot.history if row.player_id == player.player_id
        and row.week < snapshot.week and before_deadline(row.available_at, snapshot.deadline)
    ]
    availability = max(
        [snapshot.players_captured_at, snapshot.fixtures_captured_at]
        + [row.available_at for row in prior]
    )
    appeared = [row.appeared for row in prior if row.appeared is not None]
    values = (
        float(fixture.home == player.club), rest, congestion,
        mean(row.points for row in prior) if prior else None,
        mean(appeared) if appeared else None,
    )
    if context is not None:
        if fixture.kickoff_at is None or not before_deadline(context.available_at, snapshot.deadline):
            raise ValueError("Football context requires an admissible capture and known kickoff")
        opponent = fixture.away if fixture.home == player.club else fixture.home
        validated = build_features(
            deadline=snapshot.deadline, kickoff=fixture.kickoff_at, club=player.club, opponent=opponent,
            player=player.player_id, fixture_id=fixture.fixture_id, opposing_player=None,
            appointments=context.appointments, reports=context.reports, weather=context.weather,
        )
        values += model_features(validated)
        availability = max(availability, context.available_at)
    targets = dict(outcome.events or {})
    targets["fpl_points"] = outcome.points
    if outcome.appeared is not None:
        targets["appeared"] = float(outcome.appeared)
    return EventRow(
        player.position, tuple(float(value) if value is not None else float("nan") for value in values),
        availability, snapshot.deadline, outcome.available_at, targets,
    )


SCORING_TARGETS = ("goals_scored", "assists", "clean_sheets", "saves", "bonus",
                   "defensive_contribution", "minutes", "starts", "appeared", "fpl_points")


def fixture_event_values(element, explanation, *, single_club_fixture):
    """Use explicit Gameweek totals only when they map to exactly one fixture."""
    values = {field["identifier"]: field["value"] for field in explanation["stats"]}
    if single_club_fixture and len(element["explain"]) == 1:
        totals = element.get("stats", {})
        for target in SCORING_TARGETS[:-2]:
            total = totals.get(target)
            if total is None:
                continue
            if target in values and values[target] != total:
                raise ValueError(f"Single-fixture total disagrees with explanation for {target}")
            values[target] = total
    return values


def target_coverage(rows):
    """Count explicit labels separately from missing labels and genuine zeros."""
    from collections import Counter

    positions = sorted({row["position"] for row in rows})
    totals = {position: Counter() for position in positions}
    observed = {position: Counter() for position in positions}
    zero = {position: Counter() for position in positions}
    for row in rows:
        role, targets = row["position"], row["targets"]
        totals[role]["rows"] += 1
        for name in SCORING_TARGETS:
            value = targets.get(name)
            observed[role][name] += value is not None
            zero[role][name] += value == 0
    return {
        role: {"rows": totals[role]["rows"], "targets": {
            name: {"observed": observed[role][name], "zero": zero[role][name],
                   "missing": totals[role]["rows"] - observed[role][name]}
            for name in SCORING_TARGETS
        }}
        for role in positions
    }


def export_finalized_events(artifact, settlement_root) -> dict:
    """Join raw event explanations to the archived inputs without network calls."""
    from collections import Counter
    from dataclasses import asdict
    from datetime import datetime
    from hashlib import sha256
    import json

    from fpl_engine.official import API
    from fpl_engine.settlement import archived_snapshot

    _, digest, snapshot = archived_snapshot(artifact)
    settled = settlement_root / digest
    if not settled.is_dir():
        raise ValueError("Run settle-archive successfully before exporting event rows")
    binding = json.loads((settled / "identity.json").read_bytes())
    normalized = (settled / "outcomes.json").read_bytes()
    if binding != {"recommendation_sha256": digest,
                   "outcomes_sha256": sha256(normalized).hexdigest()}:
        raise ValueError("Stored event label identity mismatch")
    receipts = json.loads((settled / "receipts.json").read_bytes())
    payloads = {}
    sources = {"bootstrap": API + "bootstrap-static/", "event": API + f"event/{snapshot.week}/live/"}
    for name, source in sources.items():
        if receipts[name]["source"] != source:
            raise ValueError("Archived event receipt has an unexpected source")
        raw = (settled / f"{name}.json").read_bytes()
        if sha256(raw).hexdigest() != receipts[name]["sha256"]:
            raise ValueError("Stored official receipt digest mismatch")
        payloads[name] = json.loads(raw)
    label_time = datetime.fromisoformat(receipts["event"]["received_at"])
    normalized = json.loads(normalized)
    if (normalized["season"], normalized["week"]) != (snapshot.season, snapshot.week):
        raise ValueError("Stored labels do not match the deadline snapshot")
    if label_time != datetime.fromisoformat(normalized["finalized_at"]):
        raise ValueError("Label timestamps disagree")
    event = next((row for row in payloads["bootstrap"]["events"] if row["id"] == snapshot.week), None)
    if not (event and event["finished"] and event["data_checked"] and
            datetime.fromisoformat(event["deadline_time"]) == snapshot.deadline):
        raise ValueError("Archived bootstrap does not confirm finalization")

    eligible = {player.player_id: player for player in snapshot.players}
    fixtures = {match.fixture_id: match for match in snapshot.fixtures if match.week == snapshot.week}
    club_matches = Counter(club for fixture in fixtures.values() for club in (fixture.home, fixture.away))
    rows, excluded, seen = [], Counter(), set()
    for element in payloads["event"]["elements"]:
        player = eligible.get(element["id"])
        for explanation in element["explain"]:
            fixture = fixtures.get(explanation["fixture"])
            identity = element["id"], explanation["fixture"]
            if identity in seen:
                raise ValueError("Duplicate official player fixture label")
            seen.add(identity)
            if player is None or fixture is None or player.club not in (fixture.home, fixture.away):
                excluded["not_in_deadline_player_fixture_universe"] += 1
                continue
            stats = explanation["stats"]
            values = fixture_event_values(element, explanation, single_club_fixture=club_matches[player.club] == 1)
            appeared = any(values.get(key, 0) > 0 for key in ("minutes", "yellow_cards", "red_cards"))
            joined = event_row(snapshot, Observation(
                player.player_id, player.position, fixture.fixture_id, snapshot.week,
                sum(field["points"] for field in stats), label_time, appeared, values,
            ))
            output = asdict(joined)
            for time_key in ("deadline", "outcome_available_at", "feature_available_at"):
                output[time_key] = output[time_key].isoformat()
            output["features"] = [value if value == value else None for value in joined.features]
            output["player_id"], output["fixture_id"] = identity
            rows.append(output)
    return {"season": snapshot.season, "week": snapshot.week, "feature_names": FEATURE_NAMES,
            "rows": rows, "excluded": dict(excluded), "target_coverage": target_coverage(rows)}


def evaluate_event_exports(
    manifest_path, *, target: str, holdout_start, audit_at,
    models: tuple[str, ...] = ("mean", "hist_gradient_boosting"),
) -> dict:
    """Compare frozen-position models on one digest-bound chronological holdout."""
    from dataclasses import asdict
    from datetime import datetime
    from hashlib import sha256
    import json

    from fpl_engine.models import evaluate_ablations

    manifest = json.loads(manifest_path.read_bytes())
    rows, identities, weeks = [], set(), set()
    features = None
    for entry in manifest["exports"]:
        raw = (manifest_path.parent / entry["path"]).read_bytes()
        if sha256(raw).hexdigest() != entry["sha256"]:
            raise ValueError("Event export digest mismatch")
        export = json.loads(raw)
        week = export["season"], export["week"]
        if week in weeks:
            raise ValueError("Duplicate event export gameweek")
        weeks.add(week)
        names = tuple(export["feature_names"])
        if not names or len(set(names)) != len(names) or features is not None and features != names:
            raise ValueError("Event exports require one common feature schema")
        features = names
        for row in export["rows"]:
            identity = (*week, row["player_id"], row["fixture_id"])
            if identity in identities:
                raise ValueError("Duplicate player-fixture event row")
            identities.add(identity)
            rows.append(EventRow(
                row["position"], tuple(float("nan") if value is None else value for value in row["features"]),
                datetime.fromisoformat(row["feature_available_at"]), datetime.fromisoformat(row["deadline"]),
                datetime.fromisoformat(row["outcome_available_at"]), row["targets"],
            ))
    if not rows:
        raise ValueError("No verified event rows to evaluate")
    groups = {
        name: tuple(features.index(member) for member in members)
        for name, members in manifest.get("ablation_groups", {}).items()
    }
    results = {}
    for model in models:
        results[model] = {
            name: asdict(score) for name, score in evaluate_ablations(
                tuple(rows), target=target, holdout_start=holdout_start,
                audit_at=audit_at, groups=groups, model=model,
            ).items()
        }
    return {
        "target": target, "holdout_start": holdout_start.isoformat(),
        "audit_at": audit_at.isoformat(), "verified_gameweek_exports": len(weeks),
        "models": results,
    }
