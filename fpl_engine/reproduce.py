"""Run the archived experiments with only their data directory relocated."""

import argparse
import importlib.metadata
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
from sklearn.metrics import mean_absolute_error, root_mean_squared_error

from fpl_engine.inventory import sha256

SCRIPTS = ("deadline_audit", "model_backtest", "rotation_hybrid", "legal_weekly", "continuous")
INPUTS = ("FPL-Core-Insights-main.zip", "FPL_rotation_predictions.csv")


def stage(source: Path, work: Path, inputs: tuple[str, ...]) -> None:
    work.mkdir(parents=True)
    for name in SCRIPTS:
        filename = f"FPL_{name}.py"
        script = (source / filename).read_text(encoding="utf-8")
        (work / filename).write_text(script.replace("/mnt/data/", "./"), encoding="utf-8")
    for filename in inputs:
        shutil.copyfile(source / filename, work / filename)


def execute(work: Path, name: str) -> None:
    env = dict(os.environ, OMP_NUM_THREADS="2", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
    with (work / f"{name}.log").open("wb") as log:
        subprocess.run(
            [sys.executable, f"FPL_{name}.py"], cwd=work, env=env,
            stdout=log, stderr=subprocess.STDOUT, check=True,
        )


def compare(source: Path, output: Path) -> dict:
    comparisons = {}
    for directory, filenames in {
        "fresh": (
            "FPL_rotation_predictions.csv", "FPL_deadline_audit.csv",
            "FPL_legal_weekly_results.csv", "FPL_continuous_results.csv",
        ),
        "archived-predictions": ("FPL_legal_weekly_results.csv", "FPL_continuous_results.csv"),
    }.items():
        for filename in filenames:
            with (source / filename).open("rb") as original:
                expected = sha256(original)
            with (output / directory / filename).open("rb") as regenerated:
                actual = sha256(regenerated)
            comparisons[f"{directory}/{filename}"] = {
                "archive_sha256": expected, "regenerated_sha256": actual,
                "exact_match": actual == expected,
            }
    return comparisons


def replay_metrics(fresh: Path) -> dict:
    predictions = pd.read_csv(fresh / "FPL_rotation_predictions.csv")
    weekly = pd.read_csv(fresh / "FPL_legal_weekly_results.csv")
    continuous = pd.read_csv(fresh / "FPL_continuous_results.csv")
    return {
        "classification": "Legacy diagnostic replay with unverified forecast-time inputs",
        "scored_rounds": sorted(predictions.week.unique().tolist()),
        "prediction_rows": len(predictions),
        "prediction_metrics": {
            model: {
                "mae": mean_absolute_error(predictions.event_points, predictions[model]),
                "rmse": root_mean_squared_error(predictions.event_points, predictions[model]),
            }
            for model in ("M5", "M6R", "M7T", "blend")
        },
        "weekly_reset_totals": weekly.groupby("model")[["points", "bonus", "total"]]
        .sum().to_dict(orient="index"),
        "continuous_totals": continuous.groupby("policy")[["points", "hit", "net", "transfers"]]
        .sum().to_dict(orient="index"),
    }


def reproduce(source: Path, output: Path) -> None:
    output.mkdir(parents=True)
    fresh = output / "fresh"
    reference = output / "archived-predictions"
    stage(source, fresh, INPUTS[:1])
    stage(source, reference, INPUTS[1:])
    runtime = {
        "python": sys.version.split()[0],
        **{name: importlib.metadata.version(name)
           for name in ("numpy", "pandas", "scipy", "scikit-learn")},
    }
    (output / "runtime.json").write_text(json.dumps(runtime, indent=2) + "\n")
    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs = [pool.submit(execute, fresh, name) for name in SCRIPTS[:3]]
        jobs.extend(pool.submit(execute, reference, name) for name in SCRIPTS[3:])
        for job in jobs:
            job.result()
        fresh_jobs = [pool.submit(execute, fresh, name) for name in SCRIPTS[3:]]
        for job in fresh_jobs:
            job.result()

    (output / "metrics.json").write_text(json.dumps(replay_metrics(fresh), indent=2) + "\n")
    comparisons = compare(source, output)
    (output / "comparison.json").write_text(json.dumps(comparisons, indent=2) + "\n")
    if not all(result["exact_match"] for result in comparisons.values()):
        raise SystemExit(f"Legacy output differences recorded in {output / 'comparison.json'}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path, help="new directory for logs and CSV outputs")
    args = parser.parse_args()
    reproduce(args.source, args.output)


if __name__ == "__main__":
    main()
