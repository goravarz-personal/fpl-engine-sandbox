#!/usr/bin/env bash
# Offline proof of non-force ref contention with two independent writers.
set -euo pipefail
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
export GIT_AUTHOR_NAME='FPL fixture' GIT_AUTHOR_EMAIL='fixture@example.invalid'
export GIT_COMMITTER_NAME="$GIT_AUTHOR_NAME" GIT_COMMITTER_EMAIL="$GIT_AUTHOR_EMAIL"
git init -q --bare --initial-branch=evidence "$work/remote.git"
git -C "$work/remote.git" config receive.denyNonFastForwards true
git clone --quiet "$work/remote.git" "$work/first"
git -C "$work/first" commit --quiet --allow-empty -m seed
git -C "$work/first" push --quiet origin evidence
git clone --quiet "$work/remote.git" "$work/second"
for actor in first second; do
  mkdir -p "$work/$actor/trials/origin-A"
  printf '%s\n' "$actor" > "$work/$actor/trials/origin-A/evidence.txt"
  git -C "$work/$actor" add trials
  git -C "$work/$actor" commit --quiet -m "publish origin A"
done
git -C "$work/first" push --quiet origin evidence
if git -C "$work/second" push --quiet origin evidence 2>"$work/rejected.log"; then
  printf '%s\n' 'Stale writer unexpectedly advanced evidence' >&2
  exit 1
fi
git -C "$work/second" fetch --quiet origin evidence
test "$(git -C "$work/second" show origin/evidence:trials/origin-A/evidence.txt)" = first
test "$(git -C "$work/second" show HEAD:trials/origin-A/evidence.txt)" = second
git clone --quiet "$work/remote.git" "$work/restored"
cmp "$work/first/trials/origin-A/evidence.txt" "$work/restored/trials/origin-A/evidence.txt"
printf '%s\n' 'Stale competing write rejected; accepted evidence restored byte-for-byte.'
