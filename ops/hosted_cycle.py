"""Stage one hosted read-only FPL cycle against a durable Git evidence checkout."""
import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from shutil import copytree
from subprocess import check_output

from fpl_engine.__main__ import parse_time
from fpl_engine.input_archive import capture_next_inputs
from fpl_engine.providers import structured_match
from fpl_engine.settlement import json_bytes, settle_archives
from ops.run_guarded_plan import guarded_plan
from research.tools.capture_fixture_weather import capture

ROOT = Path(__file__).resolve().parents[1]
PUBLIC_PROTOCOLS = {"gw15": "gw15-matched-club-games.json"}


def context_capture(root, trial, artifact, weather_fixtures, past_fixtures, notices):
    deadline = parse_time(json.loads((artifact / "recommendation.json").read_bytes())["deadline"])
    if datetime.now(timezone.utc) >= deadline:
        return
    for kind, numbers in (("weather", weather_fixtures), ("lineup", past_fixtures)):
        for fixture in numbers:
            output = root / "context" / trial / f"{kind}-{fixture}"
            if output.exists():
                continue
            output.parent.mkdir(parents=True, exist_ok=True)
            try:
                if kind == "weather":
                    capture(artifact, fixture, ROOT / "research/sources/observed-venue-coordinates.json", output)
                else:
                    structured_match(artifact, fixture, deadline, output)
            except (ValueError, KeyError, OSError) as error:
                # Keep a failed/partial optional capture out of the public packet.
                if output.exists():
                    from shutil import rmtree
                    rmtree(output)
                notices.append({"context": output.name, "error": str(error)})


def run(ledger, stage, *, trial=None, weather_fixtures=(), past_fixtures=()):
    """Operate in a scratch directory; the ledger itself is read-only."""
    if stage.exists():
        raise FileExistsError(stage)
    stage.mkdir(parents=True)
    notices = []
    for name in ("inputs", "trials", "settlements", "context"):
        source = ledger / name
        if source.is_dir():
            copytree(source, stage / name)
        else:
            (stage / name).mkdir()
    try:
        notices.append(capture_next_inputs(stage / "inputs"))
    except (OSError, ValueError, KeyError) as error:
        notices.append({"inputs": "error", "error": str(error)})

    if trial:
        config_source = ROOT / "experiments/protocols" / PUBLIC_PROTOCOLS[trial]
        config = json.loads(config_source.read_bytes())
        if "squad_file" in config or "feed_url" in config or config["provider"] != "official":
            raise ValueError("Only whitelisted public hypothetical inputs may be published")
        deadline = parse_time(config["deadline"])
        now = datetime.now(timezone.utc)
        destination = stage / "trials" / trial
        if destination.exists():
            notices.append({"trial": trial, "status": "already_retained"})
        elif now >= deadline:
            notices.append({"trial": trial, "status": "missed_window"})
        elif now < deadline - timedelta(hours=config["capture_window_hours"]):
            notices.append({"trial": trial, "status": "outside_window"})
        else:
            from tempfile import TemporaryDirectory
            config["rules_file"] = str((config_source.parent / config["rules_file"]).resolve())
            config["model_revision"] = check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
            with TemporaryDirectory() as directory:
                settings = Path(directory) / "config.json"
                settings.write_bytes(json_bytes(config))
                try:
                    notices.append(guarded_plan(settings, destination, paired=True))
                except (OSError, ValueError, KeyError) as error:
                    notices.append({"trial": trial, "status": "error", "error": str(error)})
        if destination.exists():
            context_capture(stage, trial, destination, weather_fixtures, past_fixtures, notices)

    settlement = {}
    for name, archives in (("legacy", ROOT / "experiments/prospective"), ("hosted", stage / "trials")):
        settlement[name] = settle_archives(archives, stage / "settlements")
    # A fresh report is a run result. Archived settlement receipts are the reusable evidence.
    return {"capture_and_plan": notices, "weekly_performance_and_transfer_review": settlement}


def changes_only(stage, ledger, delta):
    from ops.evidence_packet import files
    from shutil import copyfile

    if delta.exists():
        raise FileExistsError(delta)
    delta.mkdir(parents=True)
    for name, source in files(stage):
        if source.name.endswith(".lock"):
            continue
        previous = ledger / name
        if previous.is_file():
            if previous.read_bytes() != source.read_bytes():
                raise ValueError(f"Staged cycle changed retained evidence: {name}")
            continue
        target = delta / name
        target.parent.mkdir(parents=True, exist_ok=True)
        copyfile(source, target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ledger", type=Path)
    parser.add_argument("stage", type=Path)
    parser.add_argument("delta", type=Path)
    parser.add_argument("--trial", choices=PUBLIC_PROTOCOLS)
    parser.add_argument("--weather-fixture", action="append", type=int, default=[])
    parser.add_argument("--past-fixture", action="append", type=int, default=[])
    args = parser.parse_args()
    result = run(args.ledger, args.stage, trial=args.trial, weather_fixtures=args.weather_fixture,
                 past_fixtures=args.past_fixture)
    changes_only(args.stage, args.ledger, args.delta)
    print(json.dumps(result, indent=2))
