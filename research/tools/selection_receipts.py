"""Inventory directly observed manager selection and formation changes."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile


def audit(roots):
    clubs = defaultdict(list)
    source_digests = {}
    for root in roots:
        source = (root / "captures.zip").read_bytes()
        digest = sha256(source).hexdigest()
        if digest != json.loads((root / "evidence.json").read_bytes())["sha256"]:
            raise ValueError("Context archive digest mismatch")
        source_digests[root.name] = digest
        with ZipFile(root / "captures.zip") as archive:
            for path in sorted(archive.namelist()):
                if not path.endswith("/lineups.json"):
                    continue
                fixture = path.split("/")[0]
                evidence = json.loads(archive.read(f"{fixture}/evidence.json"))["receipts"]
                lineup, match = (archive.read(f"{fixture}/{kind}.json") for kind in ("lineups", "match"))
                if any(sha256(body).hexdigest() != evidence[key]["sha256"]
                       for key, body in (("lineups", lineup), ("match", match))):
                    raise ValueError("Match receipt digest mismatch")
                match = json.loads(match)
                teams = json.loads(lineup)
                for side in ("home", "away"):
                    team = teams[f"{side}_team"]
                    identity = team["teamId"]
                    if str(match[f"{side}Team"]["id"]) != str(identity):
                        raise ValueError("Lineup club disagrees with match")
                    manager, = [item for item in team["managers"] if item["type"] == "Manager"]
                    rows = {p: i for i, players in enumerate(team["formation"]["lineup"]) for p in players}
                    if len(rows) != 11:
                        raise ValueError("Expected an 11-player formation")
                    clubs[identity].append({"fixture": fixture, "kickoff": match["kickoff"],
                                            "manager": manager["id"],
                                            "manager_name": manager["firstName"] + " " + manager["lastName"],
                                            "formation": team["formation"]["formation"], "rows": rows})
    transitions = Counter()
    for observations in clubs.values():
        ordered = sorted(observations, key=lambda row: row["kickoff"])
        for first, second in zip(ordered, ordered[1:]):
            relation = "same_manager" if first["manager"] == second["manager"] else "changed_manager"
            common = first["rows"].keys() & second["rows"].keys()
            transitions[relation, "comparisons"] += 1
            transitions[relation, "retained_starts"] += len(common)
            transitions[relation, "formation_changes"] += first["formation"] != second["formation"]
            if first["formation"] == second["formation"]:
                transitions[relation, "same_formation_repeated_players"] += len(common)
                transitions[relation, "same_formation_row_moves"] += sum(
                    first["rows"][p] != second["rows"][p] for p in common)
    return {"classification": "Observed match selection and formation rows; no inferred role, appointment, or direct duel",
            "source_sha256": source_digests, "clubs": len(clubs),
            "team_lineups": sum(map(len, clubs.values())),
            "transitions": {group: {key: count for (category, key), count in sorted(transitions.items())
                                    if group == category}
                            for group in ("same_manager", "changed_manager")},
            "manager_names": dict(sorted({row["manager"]: row["manager_name"]
                                          for observations in clubs.values() for row in observations}.items()))}


if __name__ == "__main__":
    root = Path("experiments/context")
    print(json.dumps(audit([root / "gw9-gw11", root / "gw12-batch"]), indent=2))
