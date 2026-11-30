"""Prospective adapter for the public Fantasy Premier League API."""

from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
import json
from urllib.request import Request, build_opener

from fpl_engine.forecast import before_deadline
from fpl_engine.live import MAX_PAYLOAD, NoRedirect
from fpl_engine.snapshots import CaptureEvidence

API = "https://fantasy.premierleague.com/api/"
POSITIONS = {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}


@dataclass(frozen=True)
class OfficialFeed:
    history_weeks: int = 5

    def capture(self, season: str, week: int, deadline: datetime, token: str | None = None):
        if token is not None:
            raise ValueError("The public FPL feed does not use credentials")
        if not 1 <= self.history_weeks <= 8:
            raise ValueError("Official history window must be between one and eight weeks")
        if not before_deadline(datetime.now(timezone.utc), deadline):
            raise ValueError("Live capture deadline has passed")
        client = build_opener(NoRedirect())
        captures = {}

        def read(key, endpoint):
            url = API + endpoint
            request = Request(url, headers={"Accept": "application/json"}, method="GET")
            with client.open(request, timeout=15) as response:
                if response.status != 200 or response.headers.get_content_type() != "application/json":
                    raise ValueError(f"Invalid official FPL response for {key}")
                payload = response.read(MAX_PAYLOAD + 1)
            received = datetime.now(timezone.utc)
            if len(payload) > MAX_PAYLOAD or not before_deadline(received, deadline):
                raise ValueError(f"Official {key} response exceeded its size limit or deadline")
            digest = sha256(payload).hexdigest()
            captures[key] = payload, CaptureEvidence(
                url, digest, digest, received, received, "Public FPL HTTPS receipt",
            )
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
        players = [
            {"player_id": row["id"], "club": row["team"], "position": POSITIONS[row["element_type"]],
             "price_tenths": row["now_cost"], "buyable": row["status"] in {"a", "d", "i", "s"}}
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
                     "home": row["team_h"], "away": row["team_a"]} for row in fixtures_raw]
        fixtures_by_id = {row["fixture_id"]: row for row in fixtures}
        history = []
        parents = ["raw_bootstrap", "raw_fixtures"]
        for past in range(max(1, week - self.history_weeks), week):
            if not (events[past]["finished"] and events[past]["data_checked"]):
                continue
            key = f"raw_event_{past}"
            past_live = read(key, f"event/{past}/live/")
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
                        "appeared": any(
                            stat["identifier"] in {"minutes", "yellow_cards", "red_cards"}
                            and stat["value"] > 0 for stat in stats
                        ),
                    })
        normalize("players", {"week": week, "players": players}, ["raw_bootstrap"])
        normalize("fixtures", {"covered_weeks": sorted(events), "fixtures": fixtures}, ["raw_fixtures", "raw_bootstrap"])
        normalize("history", {"through_week": week - 1, "observations": history}, parents)
        return captures
