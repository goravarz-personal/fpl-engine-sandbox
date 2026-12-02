#!/usr/bin/env bash
set -euo pipefail
stage="$RUNNER_TEMP/fpl-delta"
api="repos/$GITHUB_REPOSITORY/actions/artifacts/$ARTIFACT_ID"
gh api --include "$api" > "$RUNNER_TEMP/anchor.http"
gh api "$api/zip" > "$RUNNER_TEMP/delivery.zip"
python ops/evidence_packet.py attest "$RUNNER_TEMP/evidence-packet.zip" "$RUNNER_TEMP/delivery.zip" "$RUNNER_TEMP/anchor.http" "$GITHUB_RUN_ID" "$GITHUB_REPOSITORY_ID" "$GITHUB_RUN_ATTEMPT" "$stage"

python - "$stage" "$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT" <<'PY'
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import sys
root, stem = Path(sys.argv[1]), sys.argv[2]
anchor = json.loads((root / "attestations" / f"{stem}.json").read_bytes())
created = datetime.fromisoformat(anchor["created_at"])
source = root / "acceptance" / stem
for name, receipt in json.loads((source / "receipts.json").read_bytes()).items():
    if (sha256((source / f"{name}.json").read_bytes()).hexdigest() != receipt["sha256"]
            or datetime.fromisoformat(receipt["received_at"]) > created):
        raise ValueError("Public FPL receipt was altered or postdates the provider artifact")
PY

git -C evidence-ledger config user.name github-actions
git -C evidence-ledger config user.email '41898282+github-actions[bot]@users.noreply.github.com'
for attempt in 1 2 3; do
  git -C evidence-ledger fetch origin main
  git -C evidence-ledger reset --hard FETCH_HEAD
  initial="$(git -C evidence-ledger rev-parse HEAD)"
  python ops/evidence_packet.py append "$stage" evidence-ledger
  git -C evidence-ledger add --all
  git -C evidence-ledger diff --cached --quiet --diff-filter=CDMRTUXB
  git -C evidence-ledger commit -m "Append public FPL acceptance $GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"
  if git -C evidence-ledger push origin HEAD:refs/heads/main; then break; fi
  [[ "$attempt" != 3 ]]
done
published="$(git -C evidence-ledger rev-parse HEAD)"
python ops/evidence_packet.py append "$stage" evidence-ledger
test -z "$(git -C evidence-ledger status --porcelain)"

tree="$(git -C evidence-ledger rev-parse HEAD^{tree})"
stale="$(git -C evidence-ledger commit-tree "$tree" -p "$initial" -m "Stale writer rehearsal $GITHUB_RUN_ID")"
if git -C evidence-ledger push origin "$stale:refs/heads/main" >"$RUNNER_TEMP/stale-writer.log" 2>&1; then
  echo '::error::Git accepted a stale writer'
  exit 1
fi
cat "$RUNNER_TEMP/stale-writer.log"
grep -Eq 'non-fast-forward|fetch first' "$RUNNER_TEMP/stale-writer.log"
git -C evidence-ledger fetch origin main
git -C evidence-ledger merge-base --is-ancestor "$published" FETCH_HEAD

git clone --quiet --depth 1 --branch main https://github.com/goravarz-personal/fpl-engine-evidence.git "$RUNNER_TEMP/fpl-recovered"
python ops/evidence_packet.py verify-recovery "$RUNNER_TEMP/fpl-recovered" "$GITHUB_RUN_ID" "$GITHUB_RUN_ATTEMPT" "$GITHUB_REPOSITORY_ID" > "$RUNNER_TEMP/recovered.json"
printf 'Published %s. Idempotent replay, stale writer rejection and fresh clone verified.\n' "$published"
