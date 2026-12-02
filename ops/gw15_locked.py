"""Invoke the original GW15 plan from its reviewed Git object."""
import argparse
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory

from fpl_engine.settlement import archived_snapshot, json_bytes
from ops.run_guarded_plan import configuration_digest

REVISION = "661eaa9e5f5a5f412a868a6b78c7b9e3cd553ea7"
CONFIG = "experiments/protocols/gw15-matched-club-games.json"
RULES = "configs/official-2026-27.json"
ROOT = Path(__file__).resolve().parents[1]


def locked_configuration():
    raw = subprocess.check_output(["git", "show", f"{REVISION}:{CONFIG}"], cwd=ROOT)
    return json.loads(raw)


def restore(root):
    raw = subprocess.check_output(
        ["git", "archive", REVISION, "fpl_engine", "ops/run_guarded_plan.py",
         CONFIG, RULES, "requirements.txt", ".python-version"], cwd=ROOT,
    )
    with tarfile.open(fileobj=io.BytesIO(raw)) as archive:
        archive.extractall(root, filter="data")
    source = root / CONFIG
    settings = json.loads(source.read_bytes())
    settings["model_revision"] = REVISION
    target = source.with_name("gw15-run-config.json")
    target.write_bytes(json_bytes(settings))
    return target


def verify_retained(destination):
    with TemporaryDirectory() as directory:
        settings, digest = configuration_digest(restore(Path(directory)))
    variants = ["recommendation", "benchmark"]
    if json.loads((destination / "run.json").read_bytes()) != {"config_sha256": digest, "variants": variants}:
        raise ValueError("Retained GW15 forecast has a different configuration")
    for variant in variants:
        record, _, _ = archived_snapshot(destination, variant)
        if any(record[key] != settings[key] for key in ("season", "week", "deadline", "model_revision")):
            raise ValueError("Retained GW15 forecast has a different model revision")


def run_locked(destination):
    with TemporaryDirectory() as directory:
        root = Path(directory)
        config = restore(root)
        command = """
from importlib.metadata import version
from pathlib import Path
import sys
from ops.run_guarded_plan import guarded_plan
import json
if '.'.join(map(str, sys.version_info[:3])) != Path('.python-version').read_text().strip():
    raise ValueError('The locked GW15 Python version is required')
for requirement in Path('requirements.txt').read_text().splitlines():
    name, expected = requirement.split('==')
    if version(name) != expected:
        raise ValueError(f'The locked GW15 dependency {name}=={expected} is required')
print(json.dumps(guarded_plan(Path(sys.argv[1]), Path(sys.argv[2]), paired=True)))
"""
        try:
            raw = subprocess.check_output(
                [sys.executable, "-I", "-c", "import sys; sys.path.insert(0, '.');" + command,
                 str(config), str(destination.resolve())], cwd=root, text=True,
            )
        except subprocess.CalledProcessError as error:
            raise ValueError("Pinned GW15 planner rejected the run") from error
    verify_retained(destination)
    return json.loads(raw)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    print(json.dumps(run_locked(parser.parse_args().destination), indent=2))
