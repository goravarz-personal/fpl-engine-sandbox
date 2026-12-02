"""Offline-clock, full-pool GW14 rehearsal of the pinned GW15 implementation."""
import argparse
from datetime import datetime, timedelta, timezone
import faulthandler
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic
from unittest.mock import patch
from zipfile import ZipFile


SOURCE_SHA256 = "7930b506cf58a725537045639e708760b645ee0bdbc4acd19a731c8ece6bb69c"


def child(source, config, trial):
    import fpl_engine.__main__ as cli
    from fpl_engine.snapshots import CaptureEvidence
    from ops import run_guarded_plan as guard

    faulthandler.dump_traceback_later(60, repeat=True)
    settings = json.loads(config.read_bytes())
    origin = datetime.fromisoformat(settings["deadline"])
    now = origin - timedelta(hours=5)
    stage = {"archived_endpoint_reads": 0.0}
    with ZipFile(source) as archive:
        bootstrap = json.loads(archive.read("raw_bootstrap.json"))
        assert settings["week"] == 14
        assert [e["id"] for e in bootstrap["events"] if e["is_next"]] == [14]
        pool = len(bootstrap["elements"])
        assert pool >= 600

        def fixture(_, endpoint):
            start = monotonic()
            if endpoint == "bootstrap-static/":
                body = archive.read("raw_bootstrap.json")
            elif endpoint == "fixtures/":
                body = archive.read("raw_fixtures.json")
            else:
                _, week, _ = endpoint.strip("/").split("/")
                body = archive.read(f"raw_event_{week}.json")
            digest = sha256(body).hexdigest()
            result = (body, CaptureEvidence("https://fantasy.premierleague.com/api/" + endpoint,
                      digest, digest, now, now, "SYNTHETIC archived rehearsal"))
            stage["archived_endpoint_reads"] += monotonic() - start
            return result

        def time_call(label, fn):
            def measured(*args, **kwargs):
                start = monotonic()
                try:
                    return fn(*args, **kwargs)
                finally:
                    stage[label] = round(monotonic() - start, 6)
                    print(f"::notice title=Rehearsal {label} seconds::{stage[label]}", flush=True)
            return measured

        print(f"::notice title=Rehearsal full player pool::{pool}", flush=True)
        with patch.object(cli, "datetime", wraps=datetime) as cli_clock, \
             patch("fpl_engine.official.datetime", wraps=datetime) as public_clock, \
             patch("fpl_engine.weekly.datetime", wraps=datetime) as freeze_clock, \
             patch("fpl_engine.official.read_public", side_effect=fixture), \
             patch.object(guard, "plan", side_effect=time_call("planning_and_freeze", guard.plan)), \
             patch.object(guard, "seal_archive", side_effect=time_call("sealing", guard.seal_archive)):
            for clock in (cli_clock, public_clock, freeze_clock):
                clock.now.return_value = now
            result = guard.guarded_plan(config, trial, paired=True)
            if result["status"] != "created":
                raise ValueError("Rehearsal did not create a new sealed pair")
    faulthandler.cancel_dump_traceback_later()
    (trial.parent / ".sealed.lock").unlink(missing_ok=True)
    (trial.parent / "SYNTHETIC_REHEARSAL.json").write_text(json.dumps({
        "classification": "SYNTHETIC_OFFLINE_CLOCK_GW14_NOT_PROSPECTIVE",
        "historical_origin": origin.isoformat(), "synthetic_clock": now.isoformat(),
        "source_sha256": SOURCE_SHA256, "full_player_pool": pool,
        "phase_seconds": stage, "real_completed_at": datetime.now(timezone.utc).isoformat(),
    }, indent=2, sort_keys=True) + "\n")


def run(source, stage, run_id):
    from ops.gw15_locked import REVISION, restore

    if not run_id.isascii() or not run_id.isdecimal():
        raise ValueError("Expected numeric run identity")
    if sha256(source.read_bytes()).hexdigest() != SOURCE_SHA256:
        raise ValueError("Archived inputs do not match the registered rehearsal source")
    with ZipFile(source) as archive:
        bootstrap = json.loads(archive.read("raw_bootstrap.json"))
    deadline = next(e["deadline_time"] for e in bootstrap["events"] if e["id"] == 14)
    destination = stage / "rehearsals" / f"{run_id}-GW14-SYNTHETIC" / "sealed"
    destination.parent.mkdir(parents=True)
    with TemporaryDirectory(prefix="locked-historical-rehearsal-") as directory:
        root = Path(directory)
        config = restore(root)
        settings = json.loads(config.read_bytes())
        settings.update(week=14, deadline=deadline, model_revision=REVISION)
        config.write_text(json.dumps(settings) + "\n")
        prefix = "import sys;sys.path.insert(0,'.');sys.argv.pop(1);"
        program = prefix + Path(__file__).read_text()
        subprocess.run([sys.executable, "-I", "-c", program, "rehearsal", "--child",
                        str(source.resolve()), str(config), str(destination.resolve())],
                       cwd=root, check=True)


if __name__ == "__main__":
    if len(sys.argv) == 5 and sys.argv[1] == "--child":
        child(*map(Path, sys.argv[2:]))
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("source", type=Path)
        parser.add_argument("stage", type=Path)
        parser.add_argument("run_id")
        args = parser.parse_args()
        run(args.source, args.stage, args.run_id)
