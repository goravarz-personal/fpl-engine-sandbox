"""Compare the independently retained GW13 input bundle with the original receipt."""
import json
from pathlib import Path

from fpl_engine.calendar_audit import changes, fixture_version
from fpl_engine.input_archive import read_input_archive

path = Path("research/sources/official/2026-27-gw13-2026-12-01.zip")
digest = "0201c0dd799121b4d7ca5658e10756180118de3bf979739578a25e602d93863e"
snapshot, captures = read_input_archive(path, digest)
raw, evidence = captures["raw_fixtures"]
original = fixture_version(Path("experiments/prospective/2026-27-gw13"))
newer = snapshot.season, digest, evidence.available_at, json.loads(raw)
print(json.dumps({
    "classification": "Official predeadline input-only receipt; no forecast",
    "players": len(snapshot.players), "fixtures": len(snapshot.fixtures),
    "history_rows": len(snapshot.history), "receipts": len(captures),
    "calendar": changes(original, newer),
}, indent=2))
