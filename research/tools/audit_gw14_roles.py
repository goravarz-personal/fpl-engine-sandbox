"""Compare the genuine frozen and later source-only GW14 official receipts."""
from collections import Counter
from datetime import datetime
import json
from pathlib import Path
from zipfile import ZipFile

from fpl_engine.input_archive import read_input_archive
from fpl_engine.role_evidence import official_roles, ORDER_FIELDS

OLD = Path("experiments/prospective/2026-27-gw14")
NEW = Path("research/sources/official/2026-27-gw14-2026-12-02.zip")
DIGEST = "7930b506cf58a725537045639e708760b645ee0bdbc4acd19a731c8ece6bb69c"


def audit():
    old = official_roles(OLD)
    assert old["week"] == 14
    snapshot, captures = read_input_archive(NEW, DIGEST)
    raw, receipt = captures["raw_bootstrap"]
    if (snapshot.season != old["season"] or snapshot.week != old["week"]
            or datetime.fromisoformat(old["received_at"]) >= receipt.available_at):
        raise ValueError("Source revisions do not establish an ordered common origin")
    with ZipFile(OLD / "captures.zip") as archive:
        earlier = {p["id"]: p for p in json.loads(archive.read("raw_bootstrap.json"))["elements"]}
    later = {p["id"]: p for p in json.loads(raw)["elements"]}
    common = earlier.keys() & later.keys()
    fields = ("status", "chance_of_playing_next_round", "news_added", *ORDER_FIELDS)
    changes = {field: sum(earlier[p].get(field) != later[p].get(field) for p in common) for field in fields}
    transitions = Counter(f'{earlier[p]["status"]}->{later[p]["status"]}' for p in common
                          if earlier[p]["status"] != later[p]["status"])
    revised = []
    for identifier in sorted(common):
        before, after = earlier[identifier], later[identifier]
        if (before["status"] == "i" and after["status"] == "a"
                and after.get("news_added")):
            date = datetime.fromisoformat(after["news_added"])
            if datetime.fromisoformat(old["received_at"]) < date <= receipt.available_at:
                revised.append(identifier)
    return {"classification": "Observed official metadata revisions, not confirmed recovery or causal roles",
            "original_bootstrap_sha256": old["bootstrap_sha256"],
            "new_source_archive_sha256": DIGEST, "received_at": receipt.available_at.isoformat(),
            "common_players": len(common), "changed_fields": changes, "status_transitions": dict(sorted(transitions.items())),
            "injured_to_available_with_new_dated_news_candidates": revised}


if __name__ == "__main__":
    print(json.dumps(audit(), indent=2))
