#!/usr/bin/env bash
# Request a reviewer for a PR: whoever authored the most merged PRs touching the same files,
# according to Qodo's PR history index.
# Usage: recommend.sh <owner/repo> <pr-number> [--dry-run]
# Needs: gh + jq, qodo CLI with QODO_API_KEY and QODO_BASE_URL.
set -euo pipefail
repo=$1 pr=$2 err=$(mktemp)
trap 'rm -f "$err"' EXIT

author=$(gh pr view "$pr" -R "$repo" --json author -q .author.login)

# One author login per past merged PR, per changed file.
history=$(gh pr diff "$pr" -R "$repo" --name-only | awk -v max="${MAX_FILES:-20}" 'NR <= max' | while read -r path; do
  if out=$(qodo read pull-request by-file --repo "$repo" --file-path "$path" --limit 20 --json 2>"$err"); then
    jq -r '.pull_requests[].metadata.author_login // empty' <<<"$out"
  elif ! grep -q MT-NOT-FOUND <<<"$out"; then # new file = no history; anything else is real
    echo "qodo failed for $path: $out" >&2; cat "$err" >&2; exit 1
  fi
done)

# Most frequent first, minus the PR author and bots.
candidates=$(grep -vxF "$author" <<<"$history" | grep -v '\[bot\]$' |
  sort | uniq -c | sort -rn | awk 'NF == 2 && ++n <= 3 {print $2}') || true

[ -n "$candidates" ] || { echo "No Qodo PR history for these files."; exit 0; }
echo "Candidates, best first:"; echo "$candidates"
[ "${3:-}" = --dry-run ] && exit 0

# First candidate GitHub accepts wins (a past author may no longer have access).
for login in $candidates; do
  gh pr edit "$pr" -R "$repo" --add-reviewer "$login" >/dev/null && { echo "Requested @$login"; exit 0; }
done
echo "No candidate could be requested."
exit 1
