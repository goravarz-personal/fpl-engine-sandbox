"""Run read-only prospective planning and finalized performance audits."""

import argparse
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
from urllib.error import URLError

from fpl_engine.archive import seal_archive
from fpl_engine.chips import Allowance, Chip, ChipRules, ChipState, SeasonRules
from fpl_engine.event_training import evaluate_event_exports, export_finalized_events
from fpl_engine.input_archive import capture_inputs, capture_next_inputs
from fpl_engine.live import LiveFeed, freeze_live_plan
from fpl_engine.official import OfficialFeed, official_outcomes
from fpl_engine.monitoring import FinalizedAudit, performance_report
from fpl_engine.scoring import Outcome
from fpl_engine.providers import structured_match, weather_capture
from fpl_engine.settlement import archived_snapshot, settle_archives, settle_artifact, settle_pair, simulate_artifact, write_outcomes
from fpl_engine.manager import manual_state
from fpl_engine.snapshots import CaptureEvidence
from fpl_engine.weekly import read_frozen


def read_json(path: Path) -> dict:
    return json.loads(path.read_bytes())


def parse_time(value: str) -> datetime:
    time = datetime.fromisoformat(value)
    if time.utcoffset() is None:
        raise ValueError("Timestamp must include a UTC offset")
    return time


def plan(config: Path, output: Path, captures: Path, benchmark: Path | None = None) -> dict:
    settings = read_json(config)
    window = settings.get("capture_window_hours")
    if settings.get("role_window_trial") and (
        settings.get("provider") != "official" or settings.get("history_weeks") != 8
        or window != 6 or settings["week"] <= 15
    ):
        raise ValueError("Role-window trial requires official eight-week history and a six-hour guard after GW15")
    if settings.get("usage_blend_trial"):
        if (settings.get("provider") != "official" or settings.get("history_weeks") != 8 or window != 6
                or settings.get("role_window_trial") or settings["week"] <= 16):
            raise ValueError("Usage trial requires a distinct post-role official guarded origin")
        predecessor = config.parent / settings["role_window_archive"]
        proof = sha256((predecessor / "evidence.json").read_bytes()).hexdigest()
        if proof != settings["role_window_evidence_sha256"]:
            raise ValueError("Role-window predecessor digest mismatch")
        role, _, _ = archived_snapshot(predecessor)
        comparison, _, _ = archived_snapshot(predecessor, "benchmark")
        if (role["season"] != settings["season"] or not 15 < role["week"] < settings["week"]
                or (comparison["season"], comparison["week"], comparison["deadline"])
                != (role["season"], role["week"], role["deadline"])
                or parse_time(role["deadline"]) >= parse_time(settings["deadline"])
                or role.get("forecasting_settings", {}).get("gameweek_form") != "role_windows"
                or comparison.get("forecasting_settings", {}).get("gameweek_form") != "recent_five"):
            raise ValueError("Usage trial requires its sealed matched role-window predecessor")
    if window is not None:
        if type(window) is not int or not 1 <= window <= 24:
            raise ValueError("Capture window must be an integer between 1 and 24 hours")
        deadline = parse_time(settings["deadline"])
        now = datetime.now(timezone.utc)
        if not deadline - timedelta(hours=window) <= now < deadline:
            raise ValueError("Outside the declared predeadline capture window")
    if settings.get("provider") == "official":
        feed, token = OfficialFeed(settings.get("history_weeks", 5), require_next=window is not None), None
    else:
        token = os.environ.get("FPL_FEED_TOKEN")
        if not token:
            raise ValueError("FPL_FEED_TOKEN is required for prospective planning")
        feed = LiveFeed(settings["feed_url"])
    if "rules_file" in settings and "rules" in settings:
        raise ValueError("Provide either rules or rules_file")
    profile = (read_json(config.parent / settings["rules_file"])
               if "rules_file" in settings else settings.get("rules"))
    rules = None
    if profile is not None:
        if profile.get("season", settings["season"]) != settings["season"]:
            raise ValueError("Rules file belongs to a different season")
        chip_settings = profile["chips"]
        rules = SeasonRules(
            settings["season"], profile["source"], profile["final_week"],
            profile["free_transfer_cap"], profile["hit_cost"],
            ChipRules(
                tuple(Allowance(Chip(row["chip"]), row["first_week"], row["last_week"],
                                row.get("count", 1)) for row in chip_settings["allowances"]),
                chip_settings["preserve_saved_transfers"], chip_settings.get("free_hit_min_gap", 1),
            ),
        )
    if "draft_budget_tenths" in settings:
        if "squad" in settings or "squad_file" in settings or "played_chips" in settings:
            raise ValueError("A hypothetical draft cannot specify manager state")
        squad, inventory = None, ChipState()
    else:
        if rules is None:
            raise ValueError("Manager planning requires verified season rules")
        if ("squad" in settings) == ("squad_file" in settings):
            raise ValueError("Provide either squad or squad_file")
        if "squad_file" in settings:
            state = read_json(config.parent / settings["squad_file"])
        else:
            state = dict(settings["squad"])
            if "played_chips" in settings:
                state["played_chips"] = settings["played_chips"]
        squad, inventory = manual_state(state, rules, settings["week"])
    digest = freeze_live_plan(
        output, feed=feed, token=token,
        season=settings["season"], week=settings["week"], deadline=parse_time(settings["deadline"]),
        model_revision=settings["model_revision"], horizon=settings["horizon"],
        squad=squad, draft_budget_tenths=settings.get("draft_budget_tenths"),
        draft_policy=settings.get("draft_policy", "projected"),
        rules=rules, inventory=inventory, capture_directory=captures, benchmark_destination=benchmark,
        prior_fixtures=settings.get("prior_fixtures", 6),
        benchmark_policy=settings.get("benchmark_policy", "matched_hold"),
        availability_cap=settings.get("availability_cap", False),
        club_games=settings.get("club_games"), free_only=settings.get("free_only", False),
        role_window_trial=settings.get("role_window_trial", False),
        usage_blend_trial=settings.get("usage_blend_trial", False),
    )
    result = {"recommendation": str(output), "sha256": digest}
    if benchmark is not None:
        result["benchmark"] = {"recommendation": str(benchmark),
                               "sha256": sha256(benchmark.read_bytes()).hexdigest()}
    return result


def collect(recommendation: Path, digest: str, players: Path, directory: Path) -> dict:
    record = read_frozen(recommendation, digest)
    labels, raw = official_outcomes(record, players.read_bytes())
    directory.mkdir()
    output = write_outcomes(directory, labels, raw)
    return {"outcomes": str(output), "sha256": sha256(output.read_bytes()).hexdigest()}



def report(manifest: Path, as_of: datetime) -> dict:
    entries = []
    for row in read_json(manifest)["weeks"]:
        recommendation = manifest.parent / row["recommendation"]
        outcome_path = manifest.parent / row["outcomes"]
        data = outcome_path.read_bytes()
        if sha256(data).hexdigest() != row["outcomes_sha256"]:
            raise ValueError("Finalized outcomes digest mismatch")
        finalized = json.loads(data)
        record = read_frozen(recommendation, row["recommendation_sha256"])
        if (record["season"], record["week"]) != (finalized["season"], finalized["week"]):
            raise ValueError("Outcome season and gameweek must match the recommendation")
        outcomes = {}
        for player in finalized["players"]:
            identifier = player["player_id"]
            if identifier in outcomes:
                raise ValueError("Duplicate finalized player outcome")
            outcomes[identifier] = Outcome(player["position"], player["points"], player["appeared"])
        entries.append(FinalizedAudit(recommendation, row["recommendation_sha256"],
                                      parse_time(finalized["finalized_at"]), outcomes))
    return performance_report(tuple(entries), as_of)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prospective = commands.add_parser("plan", help="read snapshots and freeze one recommendation")
    prospective.add_argument("config", type=Path)
    prospective.add_argument("output", type=Path)
    prospective.add_argument("captures", type=Path)
    prospective.add_argument("--benchmark", type=Path)
    inputs = commands.add_parser("capture-inputs", help="retain official next-event inputs without forecasting")
    inputs.add_argument("output", type=Path)
    inputs.add_argument("--season", required=True)
    inputs.add_argument("--week", required=True, type=int)
    inputs.add_argument("--deadline", required=True, type=parse_time)
    inputs.add_argument("--history-weeks", type=int, default=5)
    next_inputs = commands.add_parser("capture-next-inputs", help="schedule source-only captures by official deadline")
    next_inputs.add_argument("directory", type=Path)
    next_inputs.add_argument("--window-hours", type=int, default=6)
    next_inputs.add_argument("--history-weeks", type=int, default=5)
    seal = commands.add_parser("seal-archive", help="verify and package frozen plans for settlement")
    seal.add_argument("source", type=Path)
    seal.add_argument("destination", type=Path)
    seal.add_argument("recommendation_digest")
    seal.add_argument("--benchmark-digest")
    official = commands.add_parser("collect-outcomes", help="read finalized public FPL results")
    official.add_argument("recommendation", type=Path)
    official.add_argument("digest")
    official.add_argument("players", type=Path)
    official.add_argument("output", type=Path)
    settlement = commands.add_parser("settle-archive", help="perform an idempotent official settlement pass")
    settlement.add_argument("artifact", type=Path)
    settlement.add_argument("output", type=Path)
    settlement.add_argument("--attempts", type=int, default=3)
    settlement.add_argument("--paired", action="store_true")
    batch = commands.add_parser("settle-archives", help="settle all sealed archives in a directory")
    batch.add_argument("root", type=Path)
    batch.add_argument("output", type=Path)
    batch.add_argument("--attempts", type=int, default=3)
    simulation = commands.add_parser("simulate-archive", help="score fixed policies using retained inputs")
    simulation.add_argument("artifact", type=Path)
    simulation.add_argument("--draws", type=int, default=1000)
    simulation.add_argument("--seed", type=int, default=42)
    training = commands.add_parser("export-event-rows", help="join settled official events to frozen features")
    training.add_argument("artifact", type=Path)
    training.add_argument("settlements", type=Path)
    evaluation = commands.add_parser("evaluate-events", help="compare chronological holdout event predictions")
    evaluation.add_argument("manifest", type=Path)
    evaluation.add_argument("--target", required=True)
    evaluation.add_argument("--holdout-start", required=True, type=parse_time)
    evaluation.add_argument("--as-of", required=True, type=parse_time)
    evaluation.add_argument(
        "--models", nargs="+", choices=("mean", "hist_gradient_boosting", "lightgbm", "catboost"),
        default=("mean", "hist_gradient_boosting"),
    )
    context = commands.add_parser("capture-context", help="capture one official match or kickoff weather")
    context.add_argument("artifact", type=Path)
    context.add_argument("fixture", type=int)
    context.add_argument("output", type=Path)
    context.add_argument("--deadline", type=parse_time, required=True)
    context.add_argument("--venue", nargs=3, metavar=("LAT", "LON", "SOURCE"))
    context.add_argument("--venue-receipt", nargs=2, type=Path, metavar=("MANIFEST", "EVIDENCE"))
    audit = commands.add_parser("report", help="score recommendations against finalized outcomes")
    audit.add_argument("manifest", type=Path)
    audit.add_argument("--as-of", type=parse_time)
    args = parser.parse_args()
    try:
        if args.command == "plan":
            result = plan(args.config, args.output, args.captures, args.benchmark)
        elif args.command == "capture-inputs":
            result = capture_inputs(args.output, season=args.season, week=args.week,
                                    deadline=args.deadline, history_weeks=args.history_weeks)
        elif args.command == "capture-next-inputs":
            result = capture_next_inputs(args.directory, window_hours=args.window_hours,
                                         history_weeks=args.history_weeks)
        elif args.command == "seal-archive":
            result = seal_archive(args.source, args.destination, args.recommendation_digest,
                                  args.benchmark_digest)
        elif args.command == "collect-outcomes":
            result = collect(args.recommendation, args.digest, args.players, args.output)
        elif args.command == "settle-archive":
            runner = settle_pair if args.paired else settle_artifact
            result = runner(args.artifact, args.output, args.attempts)
        elif args.command == "settle-archives":
            result = settle_archives(args.root, args.output, args.attempts)
        elif args.command == "simulate-archive":
            result = simulate_artifact(args.artifact, args.draws, args.seed)
        elif args.command == "export-event-rows":
            result = export_finalized_events(args.artifact, args.settlements)
        elif args.command == "evaluate-events":
            result = evaluate_event_exports(
                args.manifest, target=args.target, holdout_start=args.holdout_start, audit_at=args.as_of,
                models=tuple(args.models),
            )
        elif args.command == "capture-context":
            venue_receipt = None
            if args.venue_receipt:
                if not args.venue:
                    raise ValueError("A venue receipt requires a weather capture")
                manifest, evidence_file = args.venue_receipt
                evidence = read_json(evidence_file)
                for field in ("captured_at", "available_at"):
                    evidence[field] = parse_time(evidence[field])
                venue_receipt = manifest.read_bytes(), CaptureEvidence(**evidence)
            if args.venue:
                lat, lon, source = args.venue
                result = weather_capture(args.artifact, args.fixture, args.deadline,
                                         float(lat), float(lon), source, args.output,
                                         venue_receipt=venue_receipt)
            else:
                result = structured_match(args.artifact, args.fixture, args.deadline, args.output)
        else:
            result = report(args.manifest, args.as_of or datetime.now(timezone.utc))
    except URLError:
        parser.exit(1, "FPL feed request failed. Check provider availability or credentials.\n")
    except (ValueError, OSError, KeyError, TypeError) as error:
        parser.exit(1, f"FPL workflow failed: {error}\n")
    print(json.dumps(result, sort_keys=True, indent=2))
    if args.command == "settle-archives" and result["errors"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
