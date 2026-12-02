"""Record bounded read-only availability probes without retaining upstream content."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

SOURCES = (
    ("statsbomb-pl-managers", "https://raw.githubusercontent.com/statsbomb/open-data/master/data/matches/2/27.json"),
    ("vaastav-historical-players", "https://raw.githubusercontent.com/vaastav/Fantasy-Premier-League/master/data/2024-25/players_raw.csv"),
    ("pl-manager-index", "https://www.premierleague.com/en/managers"),
    ("fifa-international-calendar", "https://inside.fifa.com/international-match-calendars"),
    ("open-meteo-historical-forecast", "https://historical-forecast-api.open-meteo.com/v1/forecast?latitude=51.5&longitude=-0.1&start_date=2025-08-15&end_date=2025-08-15&hourly=temperature_2m"),
    ("football-data-service", "https://api.football-data.org/v4/competitions/PL/matches?season=2025"),
    ("wikidata-venue-search", "https://www.wikidata.org/w/api.php?action=wbsearchentities&search=Emirates%20Stadium&language=en&format=json"),
    ("github-catalogue", "https://github.com/oladeeayo/pl-catalogue"),
)


def probe(record):
    name, url = record
    result = {"name": name, "url": url, "checked_at": datetime.now(timezone.utc).isoformat()}
    try:
        request = Request(url, headers={"User-Agent": "FPL Selection Engine source audit"})
        with urlopen(request, timeout=10) as response:
            raw = response.read(5_000_001)
            result.update(http=response.status, final_url=response.geturl())
            if len(raw) <= 5_000_000:
                result.update(bytes=len(raw), sha256=sha256(raw).hexdigest())
            if name == "statsbomb-pl-managers":
                matches = json.loads(raw)
                result["coverage"] = {"matches": len(matches), "both_manager_lists": sum(
                    bool(m["home_team"].get("managers")) and bool(m["away_team"].get("managers")) for m in matches)}
    except HTTPError as error:
        result.update(http=error.code, final_url=error.geturl())
    except (URLError, OSError, ValueError) as error:
        result["error"] = str(error)
    return result


if __name__ == "__main__":
    with ThreadPoolExecutor() as pool:
        print(json.dumps(list(pool.map(probe, SOURCES)), indent=2))
