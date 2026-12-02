"""Probe a real named venue and an archive weather payload, without backdating receipts."""
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zipfile import ZipFile

root = Path("experiments/context/gw12-batch")
archive = root / "captures.zip"
if sha256(archive.read_bytes()).hexdigest() != json.loads((root / "evidence.json").read_bytes())["sha256"]:
    raise ValueError("Official match archive digest mismatch")
with ZipFile(archive) as package:
    match_body = package.read("111/match.json")
    match = json.loads(match_body)
    if "Emirates Stadium" not in match["ground"]:
        raise ValueError("Unexpected official ground")


def acquire(url):
    with urlopen(Request(url, headers={"User-Agent": "FPL Selection Engine source audit"}), timeout=10) as response:
        data = response.read(4_000_001)
        if len(data) > 4_000_000:
            raise ValueError("Source exceeds audit size limit")
        evidence = {"url": url, "http": response.status, "sha256": sha256(data).hexdigest(),
                    "received_at": datetime.now(timezone.utc).isoformat()}
    return json.loads(data), evidence


venue, venue_receipt = acquire("https://www.wikidata.org/wiki/Special:EntityData/Q163995.json")
item = venue["entities"]["Q163995"]
if item["labels"]["en"]["value"] != match["ground"].split(",")[0]:
    raise ValueError("Official ground and Wikidata label differ")
coordinate, = [claim["mainsnak"]["datavalue"]["value"] for claim in item["claims"]["P625"]
               if claim["rank"] != "deprecated"]
date = match["kickoff"][:10]
url = "https://historical-forecast-api.open-meteo.com/v1/forecast?" + urlencode(
    {"latitude": coordinate["latitude"], "longitude": coordinate["longitude"],
     "start_date": date, "end_date": date, "hourly": "temperature_2m,wind_speed_10m", "timezone": "GMT"})
weather, weather_receipt = acquire(url)
print(json.dumps({
    "classification": "Post-match venue join and weather endpoint feasibility; no verified historical forecast issue time",
    "match": {"fixture": 111, "official_match_sha256": sha256(match_body).hexdigest(),
              "kickoff": match["kickoff"], "timezone": match["kickoffTimezoneString"], "ground": match["ground"]},
    "coordinates": {"entity": item["id"], "revision": item["lastrevid"], **coordinate},
    "venue_receipt": venue_receipt, "weather_receipt": weather_receipt,
    "weather_keys": sorted(weather), "hourly_rows": len(weather["hourly"]["time"]),
}, indent=2))
