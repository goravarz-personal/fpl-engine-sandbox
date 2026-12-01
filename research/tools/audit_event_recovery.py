from collections import Counter
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile
import json

from fpl_engine.event_training import fixture_event_values

artifact = Path("experiments/prospective/2026-27-gw14/captures.zip")
summary = {"classification": "Retained official GW9–12 payload format audit; no GW14 outcomes"}
with ZipFile(artifact) as package:
    manifest = json.loads(package.read("manifest.json"))
    def receipt(name):
        raw = package.read(f"{name}.json")
        if sha256(raw).hexdigest() != manifest[name]["sha256"]:
            raise ValueError(f"Receipt digest mismatch for {name}")
        return raw

    fixtures = json.loads(receipt("raw_fixtures"))
    eligible = {row["id"]: row["team"]
                for row in json.loads(receipt("raw_bootstrap"))["elements"]}
    for week in (9, 10, 11, 12):
        name = f"raw_event_{week}"
        raw = receipt(name)
        candidates = {row["id"]: (row["team_h"], row["team_a"])
                      for row in fixtures if row["event"] == week}
        club_counts = Counter(club for teams in candidates.values() for club in teams)
        added, matched = Counter(), 0
        for player in json.loads(raw)["elements"]:
            team = eligible.get(player["id"])
            for exp in player["explain"]:
                if team not in candidates.get(exp["fixture"], ()):
                    continue
                base = fixture_event_values(player, exp, single_club_fixture=False)
                richer = fixture_event_values(player, exp, single_club_fixture=club_counts[team] == 1)
                added.update(richer.keys() - base.keys())
                matched += 1
        summary[name] = {"sha256": manifest[name]["sha256"], "matched_observations": matched,
                         "additional_reported_targets": dict(sorted(added.items()))}
print(json.dumps(summary, indent=2))
