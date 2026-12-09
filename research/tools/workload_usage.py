"""Research-only fixture usage forecasts with a positive workload evidence gate."""
from collections import defaultdict
from dataclasses import asdict
from datetime import datetime
import json
from statistics import mean

from fpl_engine.appearance_audit import chronological_audit
from fpl_engine.football import official_fixture_load
from fpl_engine.forecast import before_deadline
from fpl_engine.minutes import counts, minutes_forecast
from fpl_engine.input_archive import read_input_archive
from fpl_engine.usage_inputs import usage_labels
from fpl_engine.workload_evidence import workload_features
from research.tools.appearance_checkpoint import GW13, GW14, SHA13, SHA14

PRIOR_WEIGHT = 3
MIN_EXPOSED_ROLE_LABELS = 5


def admitted_short_turnarounds(snapshot, captures, deadlines):
    """Join separately verified, identity-resolved competitive appearances.

    Callers supply trusted evidence for normalized source bytes. This gate
    requires positive observed workload. An omitted player is unknown.
    """
    fixtures = {row.fixture_id: row for row in snapshot.fixtures}
    eligible = set()
    for payload, evidence in captures:
        data = evidence.read(payload, snapshot.deadline)
        if data["season"] != snapshot.season:
            raise ValueError("Workload season mismatch")
        for row in data["appearances"]:
            fixture = fixtures[row["target_fixture_id"]]
            target_deadline = deadlines[fixture.week]
            played = datetime.fromisoformat(row["prior_kickoff"])
            published = datetime.fromisoformat(row["published_at"]) if row.get("published_at") else None
            if (row["target_club"] not in (fixture.home, fixture.away)
                    or not row["provider_player_id"] or not row["prior_fixture_id"]
                    or row["competition"] not in {"domestic_cup", "europe", "international"}
                    or type(row["minutes"]) is not int or not 1 <= row["minutes"] <= 120
                    or not fixture.kickoff_at or not before_deadline(target_deadline, fixture.kickoff_at)
                    or not before_deadline(played, evidence.captured_at)
                    or published and (published.utcoffset() is None or published < played
                                      or published > evidence.captured_at)):
                raise ValueError("Invalid cross-competition appearance evidence")
            hours = (fixture.kickoff_at - played).total_seconds() / 3600
            if 0 < hours <= 72 and before_deadline(evidence.available_at, target_deadline):
                eligible.add((row["player_id"], fixture.fixture_id, row["target_club"]))
    return eligible



def strict_short_turnarounds(origins):
    """Collect verified positive exposure keys from separately archived deadlines.

    Each item contains the original snapshot and its fixture, appearance
    and identity receipts. Reuse these keys in usage_vectors, which still
    requires enough exposed prior usage labels for the player's position.
    """
    eligible = set()
    seen = set()
    for snapshot, fixtures, appearances, identities in origins:
        identity = snapshot.season, snapshot.week
        if identity in seen:
            raise ValueError("Duplicate workload origin")
        seen.add(identity)
        features = workload_features(snapshot, fixtures, appearances, identities)
        eligible.update(key for key, row in features.items() if row["hours_since_last_kickoff"] <= 72)
    if len({season for season, _ in seen}) > 1:
        raise ValueError("Workload keys must belong to one FPL season")
    return eligible


def usage_vectors(snapshot, labels, short_turnarounds=frozenset()):
    players = {p.player_id: p for p in snapshot.players}
    fixtures = {f.fixture_id: f for f in snapshot.fixtures}
    pooled, recent, exposed = defaultdict(list), defaultdict(list), defaultdict(list)
    seen = set()
    for row in sorted(labels, key=lambda r: (r.week, fixtures[r.fixture_id].kickoff_at, r.fixture_id)):
        player = players[row.player_id]
        fixture = fixtures[row.fixture_id]
        key = row.player_id, row.fixture_id
        if (key in seen or row.week != fixture.week or row.week >= snapshot.week
                or player.club not in (fixture.home, fixture.away)
                or not before_deadline(row.available_at, snapshot.deadline)):
            raise ValueError("Expected unique and timely prior usage")
        seen.add(key)
        observation = row.starts, row.minutes
        pooled[player.position].append(observation)
        recent[player.player_id].append(observation)
        if (*key, player.club) in short_turnarounds:
            exposed[player.position].append(observation)

    priors = {role: counts(values) for role, values in pooled.items()}
    by_club = defaultdict(list)
    for fixture in snapshot.fixtures:
        if fixture.week == snapshot.week:
            by_club[fixture.home].append(fixture.fixture_id)
            by_club[fixture.away].append(fixture.fixture_id)
    vectors = []
    for player in players.values():
        role = player.position
        if role not in priors:
            continue
        observations = recent[player.player_id]
        prior = priors[role]
        a = minutes_forecast((), prior=prior, prior_weight=1)
        b = minutes_forecast(observations[-1:], prior=prior, prior_weight=PRIOR_WEIGHT)
        c = minutes_forecast(observations[-5:], prior=prior, prior_weight=PRIOR_WEIGHT)
        forecasts = {"A": asdict(a), "B": asdict(b), "C": asdict(c)}
        for fixture_id in by_club[player.club]:
            key = player.player_id, fixture_id, player.club
            d = c
            if key in short_turnarounds and len(exposed[role]) >= MIN_EXPOSED_ROLE_LABELS:
                recent_prior = counts(observations[-5:]) + PRIOR_WEIGHT * prior / prior.sum()
                d = minutes_forecast(exposed[role], prior=recent_prior, prior_weight=MIN_EXPOSED_ROLE_LABELS)
            vectors.append({"player_id": player.player_id, "fixture_id": fixture_id, "position": role,
                            "workload_used": d is not c, "forecasts": forecasts | {"D": asdict(d)}})
    return vectors


def position_projections(vectors):
    fields = ("probability_start", "probability_zero", "expected_minutes",
              "start_minutes", "probability_substitute_given_not_start", "substitute_minutes")
    result = {}
    groups = defaultdict(list)
    for row in vectors:
        groups[row["position"]].append(row)
    for role, rows in sorted(groups.items()):
        result[role] = {"rows": len(rows), "models": {}}
        for model in ("A", "B", "C", "D"):
            estimates = [row["forecasts"][model] for row in rows]
            summary = {}
            for field in fields:
                values = [row[field] for row in estimates if row[field] is not None]
                summary[field] = round(mean(values), 4) if values else None
            summary["probability_appearance"] = round(mean(1 - row["probability_zero"]
                                                            for row in estimates), 4)
            result[role]["models"][model] = summary
    return result


def run():
    origins = []
    for path, digest in ((GW13, SHA13), (GW14, SHA14)):
        snapshot, captures = read_input_archive(path, digest)
        labels = usage_labels(snapshot, captures)
        bootstrap = json.loads(captures["raw_bootstrap"][0])
        clubs = {entry["id"] for entry in bootstrap["teams"]}
        rest = {club: official_fixture_load(snapshot, club)[0] for club in clubs}
        dated = [row for row in bootstrap["elements"] if row.get("news_added")
                 and before_deadline(datetime.fromisoformat(row["news_added"]), snapshot.deadline)]
        # No season-linked, point-in-time cross-competition captures are admitted.
        vectors = usage_vectors(snapshot, labels)
        def changed(left, right):
            return sum(abs(r["forecasts"][left]["expected_minutes"]
                           - r["forecasts"][right]["expected_minutes"]) > 1e-8 for r in vectors)

        origins.append({"week": snapshot.week, "source_sha256": digest,
                        "clubs_with_verified_league_spacing": sum(value is not None for value in rest.values()),
                        "clubs_with_league_spacing_at_most_72h": sum(
                            value is not None and value <= 72 for value in rest.values()),
                        "players_with_nonempty_dated_news": sum(bool(row.get("news")) for row in dated),
                        "training_labels": len(labels), "rows": len(vectors),
                        "changed_B_vs_A": changed("B", "A"),
                        "changed_C_vs_A": changed("C", "A"),
                        "changed_C_vs_B": changed("C", "B"),
                        "workload_used": sum(r["workload_used"] for r in vectors),
                        "position_projections": position_projections(vectors),
                        "mean_minutes": {model: round(sum(r["forecasts"][model]["expected_minutes"]
                                                         for r in vectors) / len(vectors), 4)
                                         for model in ("A", "B", "C", "D")}})
    def predictor(snapshot, labels):
        return {(row["player_id"], row["fixture_id"]): row["forecasts"]
                for row in usage_vectors(snapshot, labels)}

    evaluation = chronological_audit(GW13, SHA13, GW14, SHA14, predictor=predictor,
                                     policies=("A", "B", "C", "D"), by_position=True)
    return {"origins": origins, "evaluation_gate": evaluation}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
