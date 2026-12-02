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
