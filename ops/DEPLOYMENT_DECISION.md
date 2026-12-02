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
2. Approve the default-branch Actions workflow and hourly off-peak
   schedule. Use a pinned Python environment, public-source capture,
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
delete for the writer. Cloudflare R2 is a low-volume candidate; verify
the chosen endpoint's conditional create, retention semantics and
current price before selecting it. Other S3-compatible stores must pass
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

Fresh hosted deployment/pricing documentation requests returned
CONNECT 403 from this environment. No specific plan entitlement,
object-store price, retention guarantee or live scheduler SLA was
verified. Before activation confirm current settings and pricing.
See [GitHub scheduling](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule),
[GitHub Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions),
[S3 conditional writes](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes.html)
and [R2 pricing](https://developers.cloudflare.com/r2/pricing/).

An offline two-writer test confirmed that a stale non-force Git push
cannot replace a competing same-origin bundle and a fresh clone can
restore the accepted bytes. Reproduce with bash ops/test-evidence-ref.sh.
The fixture tests Git's CAS behavior, not GitHub branch rules, runtime
SLA or independent timestamp retention.
