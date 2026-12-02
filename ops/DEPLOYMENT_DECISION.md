# Production deployment decision

**Recommendation:** use GitHub-hosted Actions with a separate, protected
Git evidence branch for public trial bundles as the first production
option, subject to the acceptance checks below. The measured ~25 MiB
per season before settlement and backups does not justify a dedicated
server on storage grounds. If deadline-window reliability proves
insufficient, run the already-tested persistent wrapper on an approved
Linux host. Neither architecture depends on Codex Cloud.

| Consideration | Hosted Actions + durable evidence ref | Dedicated persistent Linux |
| --- | --- | --- |
| Scheduling | Default-branch cron can be delayed or dropped. Run off the hour, check the official event each attempt, provide manual dispatch inside the original window, and record missed windows. | Local timer has a more predictable cadence; still depends on host uptime, clock and network. Monitor timer heartbeat. |
| Integrity and concurrent publication | One workflow concurrency group, never cancel active publishing. Append one immutable trial directory per ID. Each normal Git push conditionally advances a ref, so a competing push fails. Refetch and verify existing bytes or retry a distinct append. Reject changed configuration or conflicting same-ID bytes. | Existing per-trial filesystem lock, stage and seal, then atomic rename on the same filesystem. Reverify config, archive and receipt digests on reuse. Use separate storage for immutable backups. |
| Retention and timestamps | Git evidence survives hosted job retention, but commit dates are self-asserted. Independently retain the accepted GitHub push/audit event and archive SHA-256 before the deadline. Workflow artifacts are convenience copies and expire. Protect the evidence branch against deletion, force pushes and retroactive edits. | Files persist across runs. File mtimes alone are insufficient. Export archive hash and bytes to an independently timestamped append-only destination before the deadline. Retain through the independent evaluation period. |
| Settlement/recovery | Check out the evidence ref each run, settle all sealed archives when official results are checked, then append a settlement receipt under its own immutable key. After network or ref conflict, retry; a missed forecast stays missed. | Use the capture and settlement timer examples. Reuse valid archives, retry pending receipts and restore corrupt bytes from verified off-host backups. |
| Security | Avoid PR execution. Keep trial inputs public/hypothetical unless a separate private evidence store is approved. Use read-only workflow permissions by default. Restrict an App installation token or equivalent environment-scoped writer to the evidence repository and approved publication workflow. | Dedicated unprivileged runner identity, private configuration paths, pinned dependencies and only trusted branches. Restrict network egress to approved services. Patch the OS and monitor disk, time and backups. |
| Recurring cost | No dedicated VM. Billed or included Actions minutes, Git storage/size limits and optional artifact storage. Start by measuring real job minutes. | Host or VM, disk, backup and maintenance. Existing spare approved capacity may be sufficient. |

## Hosted configuration and approvals

1. Approve a separate public evidence repository or restricted evidence
   branch, its retention, and who can publish. Keep PR #2 draft.
   Configure rules to forbid deletion and non-fast-forward updates.
   Only a trusted publication identity may write. Branch rules alone
   cannot prevent ordinary deletion by a permitted writer; require the
   append-only check, independent audit copies, and remove bypass roles
   that are not required.
2. Approve the default-branch Actions workflow and daily off-peak
   schedule with separate approved deadline windows. Use a pinned Python environment, public-source capture,
   guarded planner, archive sealing and batch settlement. Use explicit
   trial configs and an exact revision. Read receipts from the evidence
   ref; do not project into an origin that missed the guard.
3. Provide narrowly scoped evidence-repo Contents write via approved
   GitHub App token or equivalent secret. A read-only setup/PR workflow
   must never receive it. Use protected environment approvals and review
   allowed branches. Store no FPL keys for public research ingestion.
4. Use a second independently timestamped channel for accepted digests
   and record missed captures. Run a synthetic two-writer collision,
   guarded late job, retention check and restore rehearsal before
   scheduling production. Keep archived private squad/config material
   out of an evidence repository used for public publication.

## Alternative object storage

AWS S3 conditional create via PutObject with If-None-Match: * is a
suitable design. Require conditional writes in bucket policy, enable
versioning and separately approve Object Lock/retention where needed.
Use short-lived GitHub OIDC credentials, restrict repository/branch
claims and bucket prefix, allow Get/List/Put for that prefix, exclude
delete for the writer. Cloudflare R2 is a verified-on-paper low-volume candidate. Its public
S3 API documentation describes atomic If-None-Match: * writes, and its
bucket lock feature can protect archives from overwrite/deletion.
Verify the chosen endpoint and account using the sandbox contract before
selecting it. Other S3-compatible stores must pass
the same real sandbox contract. Check write conflicts (HTTP 412 or
equivalent), verify downloaded SHA-256, and retain the storage service's
timestamp independently. Put planning, inputs and settlement in
separate immutable keys. Storage charges include retained bytes,
requests and potential egress. A bucket and billing approval are needed
before creating resources. No provider account or credential was used.

GitHub artifacts alone have a retention limit and can be deleted.
Caches are evictable and unsuitable. Releases can be useful as a human
distribution copy, but publication of same-name assets is not the
engine's conditional-commit protocol. Choose the Git evidence branch
first for this data volume, then reassess at one-season retention.

## Persistent configuration and approvals

The project owner must select the host and pay for any new VM, disk or
backup service. Register a repository-scoped runner labelled
fpl-persistent, set FPL_STATE_ROOT, prepare the pinned venv and
directories, and approve the backup destination and retention.
Limit the runner to trusted workflow changes. Install the staged
workflow from ops only after approval, or use the existing timer
examples directly. Keep clocks synchronized. Use signed or independently
retained receipts and test restore from a second copy.

Direct documentation sites returned CONNECT 403, but the providers'
public GitHub documentation source was available. No account
entitlement, retention guarantee, or live scheduler SLA was verified.
GitHub documents default-branch-only scheduling and automatic disabling
for public repositories after 60 days without activity.
See [GitHub scheduling](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule),
[GitHub Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions),
[S3 conditional writes](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes.html)
and [R2 pricing](https://developers.cloudflare.com/r2/pricing/).

An offline two-writer test confirmed that a stale non-force Git push
cannot replace a competing same-origin bundle and a fresh clone can
restore the accepted bytes. Reproduce with bash ops/test-evidence-ref.sh.
The fixture tests Git's CAS behavior, not GitHub branch rules, runtime
SLA or independent timestamp retention.


## R2 acceptance and indicative cost

R2 Standard documentation lists a free monthly allowance of 10 GB-month,
1 million Class A operations and 10 million Class B operations.
Listed request rates beyond the applicable allowance are USD 4.50/million
Class A and USD 0.36/million Class B. The observed ~25 MiB per season
is comfortably below the documented storage allowance in isolation.
Other account workload, Actions minutes and taxes are separate.
This is a pricing comparison, not a verified bill or spending approval.

If selected, approve an R2 Standard bucket and a retention rule scoped
to the evidence prefix. A bucket-scoped Object Read & Write token can
publish via the S3-compatible endpoint, with its credentials stored in
a protected GitHub environment. A separately scoped Object Read token
can restore bundles and verify bytes. Do not give the workflow admin
privileges over retention. R2 requires bucket lock configuration rather
than the S3 Object Lock headers. On a duplicate PUT, reconcile 412
PreconditionFailed or 409 ObjectLockedByBucketPolicy by downloading the
winning bytes and comparing digests. Reject unexpected bytes and keep
an independent timestamp. Test retention expiry and restoration in a
separate authorized bucket before live scheduling. No bucket was created.

Documentation source hashes from the read-only probe:

- Cloudflare R2 pricing, 6b4e4b98e64b6edb38e894ee699b63ebff51d87c68571eeb0d13d4c4899113aa. [Source](https://raw.githubusercontent.com/cloudflare/cloudflare-docs/production/src/content/docs/r2/pricing.mdx)
- R2 S3 behavior, b9895436f96f7e6236cc6a761be118688f2e45263789ca2d7c67c597396eaa51. [Source](https://raw.githubusercontent.com/cloudflare/cloudflare-docs/production/src/content/docs/r2/api/s3/api.mdx)
- R2 bucket locks, b781315141389b48a12443548f5515fa95cfe4ec5416a3a73070295ca0440810. [Source](https://raw.githubusercontent.com/cloudflare/cloudflare-docs/production/src/content/docs/r2/buckets/bucket-locks.mdx)
- GitHub workflow events, ba31a0fdeec576b1a431164bd855d8dc6e8d4900cfe310de6fecb8d6954a3c40. [Source](https://raw.githubusercontent.com/github/docs/main/content/actions/reference/workflows-and-actions/events-that-trigger-workflows.md)

## Staged hosted implementation

The inactive ops/hosted-production.workflow.example.yml is the deployable
starting point. Copy it into the default branch's workflow directory only
with owner approval. Create and seed the evidence repository and branch
before enabling the workflow. Set FPL_EVIDENCE_REPOSITORY and
FPL_EVIDENCE_BRANCH, and configure protected environment
fpl-evidence-publication with FPL_EVIDENCE_TOKEN. The token requires
Contents write only on the evidence repository. The workflow token needs
Contents read and Actions read. Use owner-restricted workflow changes
and an evidence writer with no branch protection bypass. Require
non-force fast-forward updates and block deletion. Start with manual
dispatch and verify the remote append and restore contract. Configure
FPL_APPROVED_TRIAL only for an explicitly approved public trial. With
it empty, scheduling collects source inputs and checks settlement only.
A missed window is recorded and stays missed. GW15 and all existing
protocols remain unchanged. The hosted allowlist currently contains the
single already-predeclared public GW15 pair. Private squad files and
authenticated feeds are rejected. Future public trials require code
review and an explicit allowlist entry.

Run the same guarded plan and seal operation previously tested. The cycle
can additionally capture approved upcoming weather and completed-match
context by explicit fixture ID. These supplemental receipts are separate
from the already-sealed predictions. No implicit new model inputs are
introduced. Weekly output is the settlement report with net, score
components and changed transfers, captain, vice, starters and bench.

The timestamp anchor is the GitHub artifact service. Upload the exact
packet, read authenticated metadata and independently download the outer
archive. Verify repository/run identity, artifact name, outer digest,
inner bytes, and creation time before the deadline for newly sealed
forecasts. The ledger retains metadata, delivery bytes and per-file
digests past the provider artifact lifetime. A timestamp too late to
certify a forecast fails closed. If upload succeeds but publication is
interrupted, recover the original packet and provider receipt from that
run rather than recapturing after the deadline. Compare same-key bytes
on retry. A differing value requires human investigation. The staged
workflow retries up to three non-force publications from the latest ref.
Workflow artifacts use 90-day evidence and 30-day convenience review
retention, subject to repository limits. Agree season-plus-review
retention for the evidence ledger and an independent audit copy before
enabling deletion or expiry policies.

Hourly scheduling is about 720 invocations per 30-day month. At an assumed
one to two runner minutes for a routine cached cycle this is about
720–1,440 minutes/month, plus forecast, context and retry overhead.
Those are planning estimates, not measured hosted usage. Owner billing
limits and public/private entitlement can change the cost. Start with
manual staging and measure before authorizing hourly operation. The
offline tests used an archived pair, synthetic provider timestamps,
a missed deadline and a local evidence ref race. GitHub provider metadata,
actual workflow egress, branch rules and hosted acceptance remain
unverified until an authorized sandbox run. No hosted scheduler, secrets
or repository protections were changed.

The timestamp gate also requires the successful GitHub metadata
response's HTTP Date before the deadline. This prevents an early
artifact creation timestamp from certifying evidence only observed
after the deadline. Retain the status, Date and metadata body, alongside
the exact downloaded archive, while discarding unrelated headers.

## Owner approval checklist and a lower-cost schedule

1. Choose private versus public evidence visibility, the repository and
   branch, a season-plus-review minimum retention period, and a separate
   read-only auditor. Seed the branch. In Settings → Rules → Rulesets,
   target the evidence branch, restrict writers to an approved publisher,
   disable deletion/force pushes, and review all bypass roles. Git
   checks protect the append path from conventional writes, while
   independent copies protect against later privileged edits.
2. In Settings → Actions → General, allow only approved actions and
   use read-only default workflow permissions. Restrict the production
   workflow to the protected default branch. In Settings → Environments,
   create fpl-evidence-publication and restrict its source branches.
   Require an owner for initial manual acceptance. A mandatory human
   approval on each scheduled run can miss deadlines; resolve that
   explicitly before enabling unattended execution.
3. Set Actions repository variables FPL_EVIDENCE_REPOSITORY and
   FPL_EVIDENCE_BRANCH. Install a repository-scoped writer with Contents
   write on the evidence repository only. Store FPL_EVIDENCE_TOKEN
   in the protected environment, not the research checkout. The job's
   workflow token needs Contents read and Actions read for the artifact
   anchor. Public FPL needs no credentials. Confirm artifact settings
   permit 90 days for evidence and 30 for convenience reviews.
4. In the owner billing settings, confirm included Actions/retention
   quotas and authorize a spending limit and budget alerts for this
   repository or organization. Do not infer a plan's actual charge.
5. Copy the staged workflow only after approval. First run no-trial
   manual acceptance in an authorized sandbox, verify public inputs
   and checked settlement, and save the exact artifact metadata HTTP
   Date and outer SHA. Use an archived pair to verify early, late and
   duplicate behavior locally. Test two writers, a denied conflicting
   write, interrupted publication recovery, and expired-artifact
   restore from the ledger. Independently verify the exact sealed
   artifact digest before relying on scheduled production.
6. Separately approve the scheduled cadence and any FPL_APPROVED_TRIAL
   variable. Validate in-window manual dispatch, and preserve the GW15
   guard. Keep PR #2 in draft until explicitly instructed.

The staged default runs once daily, at 09:17 UTC, for source discovery
and independent settlement retry. It does not request a forecast.
Add only approved, date-scoped acquisition and window entries in UTC
when the official deadline is known, plus independent settlement
retry entries following expected finalization. These schedules are
static and require review on reschedules. Polling within a forecast
window cannot certify a forecast after the guard closes. The GW15
example uses 07:47 through 12:47 UTC on December 12, six attempts
within its unchanged six-hour guard. The original Date and timezone
checks remain authoritative, including on the annual recurrence.
GitHub cron can delay or drop events, so use a manual retry inside
the guard, then report a missed window when it closes.

A 30-day planning example with four six-attempt windows and eight
extra settlement retries has 62 starts versus 720 hourly starts.
At one to two minutes per invocation, that is 62–124 runner minutes
versus 720–1,440, plus separately measured heavy cycles. Every job
start can consume billable or included minutes even when source
acquisition and settlement no-op. A cheap preflight minimizes work,
not the existence of a runner invocation. Daily acquisition outside
verified source windows may no-op; extra source-only triggers and
manual retries have separate cost. Estimates are not hosted timings.
No workflow was activated.

## Owner sign-off for hosted acceptance

- Confirm both hosted checks on the exact reviewed revision. Runs
  46905594794 and 46905612027 passed for 04a1fb4. Passing code CI
  leaves the production acceptance steps below open.
- Review the staged workflow, protect the evidence ref from deletion
  and rewrites, restrict its writer identity, and keep public audit
  material free of private squad data.
- Run a manual hosted acceptance on an explicitly approved sandbox
  using synthetic or archived inputs. Verify immutable bytes and the
  independent receipt time against the deadline, run competing
  writers, and rehearse recovery after artifact expiration.
- Confirm verified settlement, recorded missed windows, durable
  retention and recovery documentation. Review measured runner
  minutes, the billing budget and alerts, and the chosen retention.
- Give separate explicit approval for production activation, schedule
  and evidence credentials. Existing schedules remain inactive.

## Minimal manual acceptance setup

1. On the reviewed checkout, run the following offline checks. They
   require the repository history and its pinned Python environment.

   ```sh
   python -m unittest discover -s tests -v
   bash ops/test-evidence-ref.sh
   ```

2. For hosted acceptance, the owner approves a manual-only sandbox on
   its default branch and an evidence repository and branch. Preserve
   the Git object `661eaa9e5f5a5f412a868a6b78c7b9e3cd553ea7` in the
   sandbox history. Copy the staged workflow into `.github/workflows/`
   there with the entire `schedule` block removed. Keep the existing
   draft PR and production repository unmerged and inactive.
3. Protect the evidence branch against deletions and non-fast-forward
   pushes. Configure the sandbox environment
   `fpl-evidence-publication` with required reviewers and its default
   branch restriction. Set `FPL_EVIDENCE_REPOSITORY` and
   `FPL_EVIDENCE_BRANCH` to the approved destination. Give
   `FPL_EVIDENCE_TOKEN` Contents write for that one evidence repository.
   Leave `FPL_APPROVED_TRIAL` unset. Use only public evidence and
   read-only default workflow permissions.
4. Check allowed retention of 90 days for evidence artifacts and 30
   days for convenience reports. Check included Actions minutes, a
   billing cap and alerts before dispatch. Run the manual workflow with
   empty trial and fixture inputs. In a separate authorized archived
   acceptance, verify append-only publication, recorded receipt timing
   and ZIP digest, an idempotent retry, a rejected conflicting write
   and recovery from the protected ledger. Retain run IDs and timing.
5. Approve production separately. Only an explicit approval can
   enable scheduling, production evidence writes or a guarded trial.

The original GW15 forecast can also be run manually from the reviewed
branch, inside the existing six-hour window, with pinned dependencies:

```sh
mkdir -p artifacts/protocol-gw15
PYTHONPATH=. python ops/gw15_locked.py artifacts/protocol-gw15/sealed
```

This launcher restores the original protocol, season rules, model
source and guard from the pinned Git object. Its seal binds the
configuration and both variants. Independently retain the sealed
archive digest before the unchanged deadline. Subsequent trial
research cannot participate in that subprocess.

### Acceptance sign-off

**Offline:** run the full unittest suite and evidence-ref rehearsal.
The tests exercise the original opening and closing UTC boundaries,
including a late dispatch, the pinned environment and retained packet
recovery. Run the following from a fresh protected-ledger checkout
after publication, using the numeric IDs recorded at dispatch:

```sh
PYTHONPATH=. python ops/evidence_packet.py verify-recovery LEDGER RUN_ID RUN_ATTEMPT REPOSITORY_ID
```

**Owner/GitHub:** approve the manual sandbox and billing limits, bind
the scoped publisher credential, set evidence branch rules and reviewers,
and run only a manual acceptance. Verify that GitHub's artifact creation
and metadata receipt dates both precede the cutoff and compare the
retained packet with a fresh ledger checkout. Offline synthetic clocks
do not verify hosted provider behavior. A job that starts too late
records a miss and must not recreate the forecast.
