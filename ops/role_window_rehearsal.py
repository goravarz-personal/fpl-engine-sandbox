"""Rehearse the role-window planner offline on pinned GW14 data."""

import argparse
from datetime import datetime, timedelta
from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from time import monotonic
from unittest.mock import patch
from zipfile import ZipFile

from ops.gw15_full_pool_rehearsal import SOURCE_SHA256
from ops.run_guarded_plan import guarded_plan
from fpl_engine.snapshots import CaptureEvidence

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "research/sources/official/2026-27-gw14-2026-12-02.zip"


def run(revision, destination):
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("An exact revision is required")
    if sha256(SOURCE.read_bytes()).hexdigest() != SOURCE_SHA256:
        raise ValueError("Historical rehearsal input changed")
    with TemporaryDirectory(prefix="role-window-rehearsal-") as directory:
        root = Path(directory)
        staged = root / "inputs.zip"
        with ZipFile(SOURCE) as original, ZipFile(staged, "w") as synthetic:
            bootstrap = json.loads(original.read("raw_bootstrap.json"))
            names = set(original.namelist())
            for event in bootstrap["events"]:
                if event["id"] < 14 and f'raw_event_{event["id"]}.json' not in names:
                    event["data_checked"] = False
            for event in bootstrap["events"]:
                event["id"] = (event["id"] + 1) % 38 + 1
            bootstrap["events"].sort(key=lambda event: event["id"])
            # Season identity still comes from the original checked first-event date.
            bootstrap["events"][0]["deadline_time"] = next(
                event["deadline_time"] for event in bootstrap["events"] if event["id"] == 3
            )
            for name in sorted(names - {"raw_bootstrap.json"}):
                body = original.read(name)
                if name.startswith("raw_event_"):
                    name = f"raw_event_{int(name.removesuffix('.json').rsplit('_', 1)[1]) + 2}.json"
                elif name == "raw_fixtures.json":
                    fixtures = json.loads(body)
                    for fixture in fixtures:
                        if fixture["event"] is not None:
                            fixture["event"] = (fixture["event"] + 1) % 38 + 1
                    body = json.dumps(fixtures)
                synthetic.writestr(name, body)
            synthetic.writestr("raw_bootstrap.json", json.dumps(bootstrap))
        config = json.loads((ROOT / "experiments/protocols/gw15-matched-club-games.json").read_bytes())
        deadline = next(event["deadline_time"] for event in bootstrap["events"] if event["id"] == 16)
        config.update(week=16, deadline=deadline, model_revision=revision, horizon=1,
                      history_weeks=8, role_window_trial=True,
                      rules_file=str(ROOT / "configs/official-2026-27.json"))
        config.pop("club_games", None)
        path = root / "config.json"
        path.write_text(json.dumps(config))
        trial = destination / "sealed"
        destination.mkdir()
        now = datetime.fromisoformat(deadline) - timedelta(hours=5)
        start = monotonic()
        with ZipFile(staged) as archive:
            def replay(_, endpoint):
                source = ("raw_bootstrap.json" if endpoint == "bootstrap-static/" else
                          "raw_fixtures.json" if endpoint == "fixtures/" else
                          f'raw_event_{endpoint.split("/")[1]}.json')
                if not endpoint.endswith("/") or source not in archive.namelist():
                    raise ValueError("Unbound rehearsal endpoint")
                body = archive.read(source)
                sha = sha256(body).hexdigest()
                return body, CaptureEvidence("https://fantasy.premierleague.com/api/" + endpoint, sha, sha,
                                             now, now, "SYNTHETIC role-window rehearsal")

            with patch("fpl_engine.__main__.datetime", wraps=datetime) as plan_clock, \
                 patch("fpl_engine.official.datetime", wraps=datetime) as official_clock, \
                 patch("fpl_engine.weekly.datetime", wraps=datetime) as freeze_clock, \
                 patch("fpl_engine.official.read_public", side_effect=replay):
                for clock in (plan_clock, official_clock, freeze_clock):
                    clock.now.return_value = now
                created = guarded_plan(path, trial, paired=True)
        if created["status"] != "created":
            raise ValueError("Expected new synthetic pair")
        elapsed = monotonic() - start
        result = guarded_plan(path, trial, paired=True)
        if result["status"] != "already_sealed":
            raise ValueError("Rehearsal failed archived pair verification")
        return {"status": "synthetic_seal_verified", "source_sha256": SOURCE_SHA256,
                "role_history_requested": 8, "historical_round": 14,
                "archived_checked_rounds": [event["id"] for event in bootstrap["events"]
                                             if event["id"] < 16 and event["data_checked"]],
                "classification": "SYNTHETIC_GW14_DATA_REINDEXED_NOT_PROSPECTIVE",
                "candidate_count": len(bootstrap["elements"]), "local_plan_and_seal_seconds": elapsed}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("revision")
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.revision, args.destination), indent=2, sort_keys=True))
