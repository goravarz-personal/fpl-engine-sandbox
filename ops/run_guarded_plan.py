"""Publish a read-only guarded forecast and sealed receipts on a persistent runner."""
import argparse
from contextlib import contextmanager
import fcntl
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from fpl_engine.__main__ import parse_time, plan
from fpl_engine.archive import seal_archive
from fpl_engine.settlement import archived_snapshot, json_bytes


def configuration_digest(config):
    raw = config.read_bytes()
    settings = json.loads(raw)
    files = {"config": sha256(raw).hexdigest()}
    for key in ("rules_file", "squad_file"):
        if key in settings:
            files[key] = sha256((config.parent / settings[key]).read_bytes()).hexdigest()
    return settings, sha256(json_bytes(files)).hexdigest()


@contextmanager
def trial_lock(destination):
    """Serialize writers across processes sharing the persistent archive filesystem."""
    lockfile = destination.parent / f".{destination.name}.lock"
    with lockfile.open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def guarded_plan(config, destination, *, paired):
    with trial_lock(destination):
        return _guarded_plan(config, destination, paired=paired)


def _guarded_plan(config, destination, *, paired):
    settings, digest = configuration_digest(config)
    deadline = parse_time(settings["deadline"])
    window = settings.get("capture_window_hours")
    if (settings.get("provider") != "official" or type(window) is not int
            or not 1 <= window <= 24 or (settings["week"] == 15 and window != 6)):
        raise ValueError("Persistent planning requires an official guarded configuration")
    variants = ("recommendation", "benchmark") if paired else ("recommendation",)
    binding = {"config_sha256": digest, "variants": list(variants)}

    def validated_existing():
        if json.loads((destination / "run.json").read_bytes()) != binding:
            raise ValueError("Existing archive belongs to a different plan configuration")
        for variant in variants:
            record, _, _ = archived_snapshot(destination, variant)
            if (record["season"], record["week"], parse_time(record["deadline"])) != (
                settings["season"], settings["week"], deadline
            ):
                raise ValueError("Sealed archive origin disagrees with plan configuration")
        return json.loads((destination / "evidence.json").read_bytes())

    if destination.exists():
        return {"status": "already_sealed", "evidence": validated_existing()}
    with TemporaryDirectory(dir=destination.parent) as directory:
        staging = Path(directory)
        benchmark = staging / "benchmark.json" if paired else None
        result = plan(config, staging / "recommendation.json", staging / "captures", benchmark)
        sealed = staging / "sealed"
        evidence = seal_archive(staging, sealed, result["sha256"],
                                result["benchmark"]["sha256"] if paired else None)
        if configuration_digest(config)[1] != digest:
            raise ValueError("Plan configuration changed during capture")
        (sealed / "run.json").write_bytes(json_bytes(binding))
        try:
            sealed.rename(destination)
        except OSError:
            if not destination.exists():
                raise
            return {"status": "already_sealed", "evidence": validated_existing()}
    return {"status": "created", "evidence": evidence}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--paired", action="store_true")
    args = parser.parse_args()
    print(json.dumps(guarded_plan(args.config, args.destination, paired=args.paired), indent=2))
