# FPL autonomous runbook

Work on `dev/fpl-engine-phase2`. Fetch and fast-forward safely, then read
the remote `SUPERVISOR.md`, AGENTS.md, ROADMAP.md and PROGRESS.md.
Select the lowest numbered READY task from [the queue](research/task-queue.json).
Work on another READY task while data or time dependencies remain open.
Mark finished work DONE only with executable evidence. Update the queue,
ROADMAP and PROGRESS at each checkpoint, run the full suite and dependency
check, commit and push, then fetch and reread SUPERVISOR.md.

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
