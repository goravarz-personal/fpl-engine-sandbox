# FPL autonomous runbook

Work on `dev/fpl-engine-phase2`. Fetch and fast-forward safely, then read
the remote `SUPERVISOR.md`, AGENTS.md, ROADMAP.md and PROGRESS.md.
Audit capabilities from code, data, tests and runnable integration, including
items missing from [the queue](research/task-queue.json). See
[the capability audit](research/CAPABILITY_AUDIT.md).

Resolve each task's dependencies recursively. A READY task is runnable once
its listed task dependencies are DONE. A blocked verification task may
contain smaller independent engineering, test, acquisition or exploratory
tasks. Add those as separate entries, with their own prerequisites and
acceptance evidence. Do not apply predictive acceptance gates to unrelated
software or data work. Prioritize runnable work by impact and dependency
order, using queue priority among similarly actionable items. Check an
external dependency when its scheduled window arrives or there is new
evidence. Repeated unchanged checks do not make the whole project blocked.

Mark task completion with evidence at the appropriate level: software,
retrospective, independent, or production. Before stopping for blockers,
perform a fresh repository-wide audit, resolve the dependencies that can
be advanced locally, and record the exact remaining triggers. Update the
queue, ROADMAP and PROGRESS after each checkpoint. Run the full suite and
dependency checks, commit and push, then fetch and reread SUPERVISOR.md.

```sh
git fetch origin
git show origin/dev/fpl-engine-phase2:SUPERVISOR.md
python -m unittest discover -s tests
python -m pip check
git diff --exit-code d968745 -- experiments/prospective experiments/protocols
```

Recent Five remains provisional champion. Keep verified point-in-time,
retrospective and prospective results distinct. Evaluate both forecast errors
and paired net FPL decisions from identical resources. Keep PR #2 draft and
use read-only data access. The frozen GW13/GW14 archives and GW15 protocol
are immutable. The objective remains active while independent work or
external validation is outstanding.

For future trial outputs, retain both digests independently before the
deadline. Use the documented `seal-archive` command on a fresh destination
to verify and package the frozen files for `settle-archive`.

Source acquisition can run independently of planning. Use
`python -m fpl_engine capture-inputs NEW_ZIP --season SEASON --week WEEK
--deadline OFFSET_AWARE_DEADLINE` for a fresh verified official next
event. Save the announced bundle digest separately. This is a source-only
read and does not grant permission to run a guarded forecast early.

For a persistent runner, see `ops/input-capture.cron.example`. The
source-only scheduler discovers the official next event and names its
bundle by the published deadline. A revised deadline gets a new
destination. Forecasts retain their separate, predeclared capture rules.
