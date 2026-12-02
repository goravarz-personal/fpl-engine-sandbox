"""Fetch one cached Wikidata entity batch for receipt-linked venue candidates."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


def source_url(ids):
    return "https://www.wikidata.org/w/api.php?" + urlencode(
        {"action": "wbgetentities", "ids": "|".join(ids), "props": "info|claims|labels",
         "languages": "en", "format": "json"})


def record(registry, cache):
    candidates = {row["wikidata_candidate"]: venue for venue, row in registry["venues"].items()
                  if row["wikidata_candidate"]}
    url = source_url(sorted(candidates))
    evidence_path = cache.with_suffix(".receipt.json")
    if cache.exists():
        raw = cache.read_bytes()
        receipt = json.loads(evidence_path.read_bytes())
        if receipt["url"] != url or receipt["sha256"] != sha256(raw).hexdigest():
            raise ValueError("Cached coordinate batch does not match its receipt")
    else:
        try:
            with urlopen(Request(url, headers={"User-Agent": "FPL Selection Engine venue research"}),
                         timeout=15) as response:
                raw = response.read(8_000_001)
                status = response.status
        except HTTPError as error:
            return {"url": url, "http": error.code, "retry_after": error.headers.get("Retry-After"),
                    "received_at": datetime.now(timezone.utc).isoformat(), "coordinates": []}
        if len(raw) > 8_000_000:
            raise ValueError("Coordinate batch exceeds size limit")
        receipt = {"url": url, "http": status, "sha256": sha256(raw).hexdigest(),
                   "received_at": datetime.now(timezone.utc).isoformat()}
        cache.write_bytes(raw)
        evidence_path.write_text(json.dumps(receipt, indent=2))
    entities = json.loads(raw)["entities"]
    records = []
    for identifier, venue in candidates.items():
        row = entities.get(identifier, {})
        values = [item["mainsnak"]["datavalue"]["value"]
                  for item in row.get("claims", {}).get("P625", ())
                  if item["rank"] != "deprecated" and "datavalue" in item["mainsnak"]]
        if len(values) != 1 or not values[0]["globe"].endswith("/Q2"):
            continue
        records.append({"ground": venue, "entity": identifier, "revision": row["lastrevid"],
                        "source_label": row["labels"]["en"]["value"], "coordinate": values[0]})
    return {"classification": "Coordinates for observed ground candidates, no inferred assignment intervals",
            **receipt, "coordinates": sorted(records, key=lambda row: row["ground"])}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("cache", type=Path)
    args = parser.parse_args()
    path = Path("research/sources/observed-venue-registry.json")
    print(json.dumps(record(json.loads(path.read_bytes()), args.cache), indent=2))
