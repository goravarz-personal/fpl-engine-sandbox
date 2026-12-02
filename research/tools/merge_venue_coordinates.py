"""Rebuild the observed-ground coordinate registry from immutable cached bytes."""
from gzip import decompress
from hashlib import sha256
import json
from pathlib import Path

from research.tools.venue_coordinates import source_url

TITLES = {
    "Craven Cottage, London": "Craven Cottage",
    "Stadium of Light, Sunderland": "Stadium of Light",
    "Tottenham Hotspur Stadium, London": "Tottenham Hotspur Stadium",
    "Villa Park, Birmingham": "Villa Park",
    "Stamford Bridge, London": "Stamford Bridge (stadium)",
    "MKM Stadium, Hull": "MKM Stadium",
    "Coventry Building Society Arena, Coventry": "Coventry Building Society Arena",
    "Vitality Stadium, Bournemouth": "Dean Court",
    "Gtech Community Stadium, Brentford": "Brentford Community Stadium",
}


def source(cache, name):
    raw = decompress((cache / f"{name}.json.gz").read_bytes())
    receipt = json.loads((cache / f"{name}.receipt.json").read_bytes())
    if receipt["http"] != 200 or receipt["sha256"] != sha256(raw).hexdigest():
        raise ValueError(f"Coordinate source mismatch for {name}")
    return json.loads(raw)["entities"], receipt


def registry(observed, cache):
    candidates, first_receipt = source(cache, "entity-ids")
    articles, title_receipt = source(cache, "article-titles")
    etihad, etihad_receipt = source(cache, "etihad")
    by_title = {item.get("sitelinks", {}).get("enwiki", {}).get("title"): item for item in articles.values()}
    venues = {}
    for ground, item in observed["venues"].items():
        key = item["wikidata_candidate"]
        if key:
            payload, receipt = candidates[key], first_receipt
        elif ground in TITLES:
            payload, receipt = by_title[TITLES[ground]], title_receipt
        elif ground == "Etihad Stadium, Manchester":
            payload, receipt = etihad["Q48159"], etihad_receipt
            if etihad_receipt["url"] != source_url(["Q48159"]):
                raise ValueError("Unexpected Manchester venue source")
        else:
            raise ValueError(f"Unmapped observed ground {ground}")
        value, = [claim["mainsnak"]["datavalue"]["value"] for claim in payload["claims"]["P625"]
                  if claim["rank"] != "deprecated" and "datavalue" in claim["mainsnak"]]
        if (not value["globe"].endswith("/Q2") or not -90 <= value["latitude"] <= 90
                or not -180 <= value["longitude"] <= 180):
            raise ValueError(f"Invalid Earth coordinate for {ground}")
        venues[ground] = {"entity": payload["id"], "label": payload["labels"]["en"]["value"],
                          "revision": payload["lastrevid"], "coordinate": value,
                          "source_sha256": receipt["sha256"]}
    return {"classification": "Coordinates for every observed venue; assignments only for receipt-linked fixtures",
            "coordinate_licence": "Wikidata structured data CC0", "sources": [first_receipt, title_receipt, etihad_receipt],
            "fixture_count": len(observed["fixtures"]), "venues": venues}


if __name__ == "__main__":
    sources = Path("research/sources")
    observed = json.loads((sources / "observed-venue-registry.json").read_bytes())
    print(json.dumps(registry(observed, sources / "venue-cache"), indent=2))
