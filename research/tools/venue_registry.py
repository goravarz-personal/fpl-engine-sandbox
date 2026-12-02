"""Build source-bound observed fixture grounds without extrapolating assignments."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

# Candidate external IDs from the dated Wikidata entity-search probe.
CANDIDATES = {
    "Old Trafford, Manchester": ("Old Trafford", "Q83457"),
    "Hill Dickinson Stadium, Liverpool": ("Hill Dickinson Stadium", "Q29347805"),
    "Anfield, Liverpool": ("Anfield", "Q45671"),
    "The City Ground, Nottingham": ("City Ground", "Q593446"),
    "Elland Road, Leeds": ("Elland Road", "Q619505"),
    "Emirates Stadium, London": ("Emirates Stadium", "Q163995"),
    "Selhurst Park, London": ("Selhurst Park", "Q1066373"),
    "American Express Stadium, Falmer": ("Falmer Stadium", "Q619409"),
    "St. James' Park, Newcastle": ("St James’ Park", "Q191774"),
    "Portman Road, Ipswich": ("Portman Road", "Q619558"),
}
RATE_LIMITED = {
    "Etihad Stadium, Manchester": "City of Manchester Stadium",
    "Craven Cottage, London": "Craven Cottage",
    "Stadium of Light, Sunderland": "Stadium of Light",
    "Tottenham Hotspur Stadium, London": "Tottenham Hotspur Stadium",
    "Villa Park, Birmingham": "Villa Park",
    "Stamford Bridge, London": "Stamford Bridge",
    "MKM Stadium, Hull": "MKM Stadium",
    "Coventry Building Society Arena, Coventry": "Coventry Building Society Arena",
    "Vitality Stadium, Bournemouth": "Dean Court",
    "Gtech Community Stadium, Brentford": "Brentford Community Stadium",
}


def observations(paths):
    fixtures = {}
    sources = {}
    for root in paths:
        archive = root / "captures.zip"
        digest = sha256(archive.read_bytes()).hexdigest()
        if digest != json.loads((root / "evidence.json").read_bytes())["sha256"]:
            raise ValueError("Ground source archive digest mismatch")
        sources[root.name] = digest
        with ZipFile(archive) as package:
            for path in package.namelist():
                if not path.endswith("/match.json"):
                    continue
                raw = package.read(path)
                evidence = json.loads(package.read(path.replace("match.json", "evidence.json")))
                receipt = evidence["receipts"]["match"]
                match = json.loads(raw)
                fixture = evidence["mapping"]["fixture_id"]
                if (sha256(raw).hexdigest() != receipt["sha256"]
                        or int(match["matchId"]) != evidence["mapping"]["provider_match_code"]
                        or fixture in fixtures or not match["ground"]):
                    raise ValueError("Invalid or duplicate fixture ground receipt")
                fixtures[fixture] = dict(fixture=fixture, ground=match["ground"], kickoff=match["kickoff"],
                                         timezone=match["kickoffTimezoneString"], home=match["homeTeam"]["name"],
                                         received_at=receipt["received_at"], sha256=receipt["sha256"])
    return sources, fixtures


def registry(paths, emirates):
    sources, fixtures = observations(paths)
    clubs = defaultdict(set)
    venues = {}
    for row in fixtures.values():
        name = row["ground"]
        clubs[row["home"]].add(name)
        if name in CANDIDATES:
            search, identifier = CANDIDATES[name]
            venues[name] = {"search": search, "wikidata_candidate": identifier, "search_http": 200}
        elif name in RATE_LIMITED:
            venues[name] = {"search": RATE_LIMITED[name], "wikidata_candidate": None, "search_http": 429}
        else:
            venues[name] = {"wikidata_candidate": None}
    name = emirates["match"]["ground"]
    venues[name]["verified_coordinate_evidence"] = emirates["coordinates"]
    venues[name]["verified_coordinate_receipt"] = emirates["venue_receipt"]
    return {"classification": "Observed assignments only; no inferred effective periods or alternate grounds",
            "archives": sources, "venues": dict(sorted(venues.items())),
            "clubs": {club: sorted(grounds) for club, grounds in sorted(clubs.items())},
            "fixtures": [fixtures[key] for key in sorted(fixtures)]}


if __name__ == "__main__":
    context = Path("experiments/context")
    seed = json.loads(Path("research/sources/emirates-weather-feasibility.json").read_bytes())
    print(json.dumps(registry([context / "gw9-gw11", context / "gw12-batch"], seed), indent=2))
