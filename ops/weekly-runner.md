# Persistent weekly runner

Use a POSIX persistent runner with the pinned Python dependencies and a
stable directory outside the checkout. Create private input/config and
public output locations separately. Keep squad files and credentials
out of Git and workflow artifacts. The commands are read-only toward
Fantasy Premier League.

1. Schedule the existing source capture example to discover the next
   official event. This captures evidence without authorizing a forecast.
2. During a predeclared window, invoke the guarded planning wrapper with
   a fixed, already prepared official configuration. The existing trial
   instructions govern how to prepare that configuration and retain
   digests independently. A destination represents exactly one trial.
3. Schedule settle-archives against the sealed output root. It routes
   single and paired archives, preserves official receipts and returns
   pending until the results are checked. A sealed archive can be copied
   byte-for-byte into independently timestamped storage.
4. Use the resulting paired score components and prediction errors in
   the weekly review. Carry forward only a verified hypothetical or
   manager-supplied state; the runner never writes to an FPL account.

  PYTHONPATH=. python ops/run_guarded_plan.py CONFIG /srv/fpl/archives/UNIQUE_TRIAL --paired

The wrapper checks the official capture guard through the normal planner.
It seals into a staging directory and publishes after successful
verification. Reruns verify the configuration and retained bytes before
reusing output. A failed capture leaves no published trial. Never use the
wrapper to extend the existing GW15 six-hour window.

GitHub-hosted Actions can run checks and upload immutable run artifacts.
Separate hosted jobs have ephemeral disks, scheduled runs can be delayed,
and private manager inputs need a dedicated secret store. For this
project, use a persistent runner or explicitly authorized cross-run
storage before scheduling live trials. The workflow example is staged in
ops, outside GitHub's activation directory. It uses manual dispatch only,
read-only repository permissions and the existing guarded executable.
No deployment, credentials, or persistent external jobs were activated.

## Deployment decision

Use a dedicated persistent Linux runner as the primary path. The staged
persistent.workflow.example.yml is a practical GitHub Actions front end
for that runner. Its schedule processes source inputs and settlement
only. Forecast generation requires manual dispatch with a predeclared
configuration. Use local cron on the same host if a deadline-critical
task requires finer cadence. GitHub scheduled runs may be delayed or
dropped; never widen or rerun past the original guard. An early or late
failure has its own outcome, and capture, plan and settlement report
their statuses independently. The GitHub-hosted job example is useful
for tests and one-off artifacts. Those artifacts expire and hosted jobs
do not share a filesystem across runs. A hosted primary would need
separately authorized durable storage and conditional object writes.
A runner filesystem lock is not a distributed object-store lock.

### Activation decisions for repository owner

- Approve the default-branch workflow change and Actions scheduling.
  Enable Actions for this repository and permit the checkout action.
  Use read-only workflow token permissions. Restrict workflow changes
  to authorized maintainers and never expose the runner to PR jobs.
- Approve a dedicated self-hosted Linux runner with the fpl-persistent
  label, restricted to this repository. A maintainer registers the
  runner interactively. Registration credentials are neither committed
  nor passed to the workflow. Allow official FPL HTTPS egress and
  GitHub runner control traffic under the host's configured policy.
- Set repository variable FPL_STATE_ROOT to the approved persistent
  filesystem path. Create inputs, archives, settlements, config and
  the pinned venv there. Permit only the runner account to write.
  Store private squad/config inputs locally with restricted access.
  Public ingestion requires no FPL credentials. Any backup credential
  belongs in the runner secret store, scoped to the chosen destination,
  with no delete privilege on immutable backups.
- Approve off-host append-only backups and a retention period that
  covers the validation season. Retain sealed archives, digests and
  settlement receipts together. Keep independent digest timestamps.
  Never overwrite sealed bytes to resolve a failed run. Quarantine
  corrupt output for investigation and restore verified bytes; retry
  pending settlement. A crashed planner releases its lock; a new
  guarded attempt stages fresh output.
- Confirm billing for the persistent host, disk, backup storage,
  requests and egress. On an existing authorized host the incremental
  compute cost depends on its spare capacity. A new host incurs its
  hourly or monthly price plus persistent disk and backup costs.
  Hosted Actions consumes billed or included minutes and artifact
  storage, plus any external durable storage. No provider, SKU,
  retention contract or price has been selected, so a currency total
  would be speculative. Measure capture and archive growth before
  setting the storage budget, and allow capacity for backups and
  temporary staging. The sample repo archives are only a baseline,
  not a season quota.

The local tests verify retained bytes, configuration binding, subprocess
lock contention and release, and absence of a published archive after
interruption. Hosted scheduler execution and backup recovery require
an approved host and storage destination. No schedule is installed.

Initial size check at the deployment checkpoint found 972 KiB on disk
for three sealed forecast directories and 360 KiB for the one public
input bundle and its small audits. At similar sizes, 38 rounds of one
archive plus one input bundle would be roughly 25 MiB before settlement,
backups and staging. Use that only as a measurement-based lower starting
point. Multiple paired trials, provider payload growth and retention
policy can increase usage. Billing remains dependent on the approved
storage and runner.
