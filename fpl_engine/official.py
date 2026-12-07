"""Prospective adapter for the public Fantasy Premier League API."""

from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
import json
from urllib.request import Request, build_opener

from fpl_engine.forecast import before_deadline
from fpl_engine.live import MAX_PAYLOAD, NoRedirect
from fpl_engine.snapshots import CaptureEvidence

class SettlementPending(ValueError):
    """The official gameweek cannot yet be settled."""


API = "https://fantasy.premierleague.com/api/"
POSITIONS = {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}


@dataclass(frozen=True)
class OfficialFeed:
    history_weeks: int = 5
    require_next: bool = False
    research_history: bool = False

    def capture(self, season: str, week: int, deadline: datetime, token: str | None = None):
        if token is not None:
            raise ValueError("The public FPL feed does not use credentials")
        if self.research_history:
            if self.history_weeks != 12 or not self.require_next or week <= 12:
                raise ValueError("Research history requires twelve prior rounds and the official next event")
        elif not 1 <= self.history_weeks <= 8:
            raise ValueError("Official history window must be between one and eight weeks")
        if not before_deadline(datetime.now(timezone.utc), deadline):
            raise ValueError("Live capture deadline has passed")
        client = build_opener(NoRedirect())
        captures = {}

        def read(key, endpoint):
            payload, evidence = read_public(client, endpoint)
            if not before_deadline(evidence.available_at, deadline):
                raise ValueError(f"Official {key} response arrived after the deadline")
            captures[key] = payload, evidence
            return json.loads(payload)

        def normalize(key, payload, parents):
            sources = [captures[name][1] for name in parents]
            received = max(source.available_at for source in sources)
            revision = "/".join(source.digest for source in sources)
            data = json.dumps({"season": season, **payload}, sort_keys=True).encode()
            captures[key] = data, CaptureEvidence(
                API, revision, sha256(data).hexdigest(), received, received,
                "Normalized from retained public FPL HTTPS receipts",
            )

        bootstrap = read("raw_bootstrap", "bootstrap-static/")
        events = {item["id"]: item for item in bootstrap["events"]}
        start = datetime.fromisoformat(events[1]["deadline_time"]).year
        if season != f"{start}-{(start + 1) % 100:02d}":
            raise ValueError("Official FPL season does not match requested season")
        if week not in events or datetime.fromisoformat(events[week]["deadline_time"]) != deadline:
            raise ValueError("Requested deadline does not match the official FPL deadline")
        if self.require_next and events[week].get("is_next") is not True:
            raise ValueError("Requested gameweek is not the official next event")

        def availability(row):
            chance = row.get("chance_of_playing_next_round")
            return chance / 100 if events[week].get("is_next") is True and chance is not None else None

        players = [
            {"player_id": row["id"], "club": row["team"], "position": POSITIONS[row["element_type"]],
             "price_tenths": row["now_cost"], "buyable": row["status"] in {"a", "d", "i", "s"},
             "next_availability": availability(row)}
            for row in bootstrap["elements"]
        ]
        by_id = {player["player_id"]: player for player in players}
        fixtures_raw = read("raw_fixtures", "fixtures/")
        clubs = {row["id"] for row in bootstrap["teams"]}
        pairs = {(row["team_h"], row["team_a"]) for row in fixtures_raw}
        expected = {(home, away) for home in clubs for away in clubs if home != away}
        if len(pairs) != len(fixtures_raw) or pairs != expected:
            raise ValueError("Official fixture calendar is incomplete")
        if any(row["event"] not in events for row in fixtures_raw):
            raise ValueError("Unassigned fixtures prevent verifying gameweek coverage")
        fixtures = [{"fixture_id": row["id"], "week": row["event"],
                     "home": row["team_h"], "away": row["team_a"],
                     "kickoff_at": row.get("kickoff_time"), "finished": row.get("finished")}
                    for row in fixtures_raw]
        fixtures_by_id = {row["fixture_id"]: row for row in fixtures}
        history = []
        parents = ["raw_bootstrap", "raw_fixtures"]
        past_rounds = range(max(1, week - self.history_weeks), week)
        if self.research_history and any(
            past not in events or not (events[past]["finished"] and events[past]["data_checked"])
            for past in past_rounds
        ):
            raise ValueError("Research history requires all twelve rounds officially checked")
        for past in past_rounds:
            if not (events[past]["finished"] and events[past]["data_checked"]):
                continue
            key = f"raw_event_{past}"
            past_live = read(key, f"event/{past}/live/")
            if self.research_history:
                _validate_research_event(fixtures, past, past_live, captures[key][1].available_at)
            parents.append(key)
            for row in past_live["elements"]:
                if row["id"] not in by_id:
                    continue
                for fixture in row["explain"]:
                    fixture_id = fixture["fixture"]
                    if fixtures_by_id.get(fixture_id, {}).get("week") != past:
                        raise ValueError("Past event explanation does not match its fixture")
                    stats = fixture["stats"]
                    history.append({
                        "player_id": row["id"], "position": by_id[row["id"]]["position"],
                        "fixture_id": fixture_id, "week": past,
                        "points": sum(stat["points"] for stat in stats),
                        "events": {stat["identifier"]: stat["value"] for stat in stats},
                        "appeared": any(
                            stat["identifier"] in {"minutes", "yellow_cards", "red_cards"}
                            and stat["value"] > 0 for stat in stats
                        ),
                    })
        normalize("players", {"week": week, "players": players}, ["raw_bootstrap"])
        normalize("fixtures", {"covered_weeks": sorted(events), "fixtures": fixtures}, ["raw_fixtures", "raw_bootstrap"])
        normalize("history", {"through_week": week - 1, "observations": history}, parents)
        return captures


def _validate_research_event(fixtures, week, event, receipt_at):
    assigned = {row["fixture_id"]: row for row in fixtures if row["week"] == week}
    appearances = [(element["id"], row["fixture"]) for element in event["elements"]
                   for row in element["explain"]]
    if len(appearances) != len(set(appearances)) or {fid for _, fid in appearances} != assigned.keys():
        raise ValueError("Research history fixture evidence is missing, duplicate or assigned elsewhere")
    if any(
        row["finished"] is not True or not row["kickoff_at"]
        or not before_deadline(datetime.fromisoformat(row["kickoff_at"]), receipt_at)
        for row in assigned.values()
    ):
        raise ValueError("Research history requires finished fixtures before the event receipt")


def read_public(client, endpoint: str) -> tuple[bytes, CaptureEvidence]:
    url = API + endpoint
    request = Request(url, headers={"Accept": "application/json"}, method="GET")
    with client.open(request, timeout=15) as response:
        if response.status != 200 or response.headers.get_content_type() != "application/json":
            raise ValueError(f"Invalid official FPL response for {endpoint}")
        payload = response.read(MAX_PAYLOAD + 1)
    received = datetime.now(timezone.utc)
    if len(payload) > MAX_PAYLOAD:
        raise ValueError(f"Official response exceeded the size limit for {endpoint}")
    digest = sha256(payload).hexdigest()
    return payload, CaptureEvidence(
        url, digest, digest, received, received, "Public FPL HTTPS receipt",
    )


def official_outcomes(recommendation: dict, players_payload: bytes):
    """Collect settled scores using roles from the digest-bound deadline capture."""
    verify_player_receipt(recommendation, players_payload)
    week = recommendation["week"]
    deadline = datetime.fromisoformat(recommendation["deadline"])
    if not before_deadline(deadline, datetime.now(timezone.utc)):
        raise SettlementPending("Official audit requires an elapsed deadline")
    client = build_opener(NoRedirect())
    bootstrap = read_public(client, "bootstrap-static/")
    check_finalized_event(recommendation, bootstrap[0])
    live = read_public(client, f"event/{week}/live/")
    return outcomes_from_receipt(recommendation, players_payload, live), {"bootstrap": bootstrap, "event": live}


def check_finalized_event(recommendation: dict, bootstrap: bytes):
    week, season = recommendation["week"], recommendation["season"]
    deadline = datetime.fromisoformat(recommendation["deadline"])
    events = {row["id"]: row for row in json.loads(bootstrap)["events"]}
    start = datetime.fromisoformat(events[1]["deadline_time"]).year
    if season != f"{start}-{(start + 1) % 100:02d}" or week not in events:
        raise ValueError("Official feed no longer serves the recommendation season and week")
    event = events[week]
    if datetime.fromisoformat(event["deadline_time"]) != deadline:
        raise ValueError("Official event and recommendation deadlines differ")
    if not (event["finished"] and event["data_checked"]):
        raise SettlementPending("Official event has not finalized")


def verify_player_receipt(recommendation: dict, players_payload: bytes):
    if sha256(players_payload).hexdigest() not in recommendation["input_digests"]:
        raise ValueError("Player snapshot is not bound to the recommendation")
    players = json.loads(players_payload)
    week, season = recommendation["week"], recommendation["season"]
    if players["week"] != week or players["season"] != season:
        raise ValueError("Player snapshot season or gameweek mismatch")
    return players


def outcomes_from_receipt(recommendation: dict, players_payload: bytes, live):
    """Normalize one checked event receipt using deadline player roles."""
    players = verify_player_receipt(recommendation, players_payload)
    week, season = recommendation["week"], recommendation["season"]
    positions = {row["player_id"]: row["position"] for row in players["players"]}
    needed = set(recommendation["starters"] + recommendation["bench"])
    requested = needed | {int(player) for player in recommendation.get("player_forecasts", {})}
    if not requested <= positions.keys():
        raise ValueError("Forecast player is absent from the deadline universe")
    outcomes = {}
    for row in json.loads(live[0])["elements"]:
        player = row["id"]
        if player not in requested:
            continue
        if player in outcomes:
            raise ValueError("Duplicate official player outcome")
        stats = row["stats"]
        outcomes[player] = {
            "player_id": player, "position": positions[player], "points": stats["total_points"],
            "appeared": any(stats[name] > 0 for name in ("minutes", "yellow_cards", "red_cards")),
        }
    if not needed <= outcomes.keys():
        raise ValueError("Official results are missing recommended player outcomes")
    labels = {"season": season, "week": week, "finalized_at": live[1].available_at.isoformat(),
              "players": [outcomes[player] for player in sorted(outcomes)]}
    return labels
