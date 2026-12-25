#!/usr/bin/env bash
# Request a reviewer for a PR: whoever authored the most merged PRs touching the same files,
# according to Qodo's PR history index.
# Usage: recommend.sh <owner/repo> <pr-number> [--dry-run]
# Needs: gh + jq, qodo CLI with QODO_API_KEY and QODO_BASE_URL.
set -euo pipefail
if [ "$#" -ne 2 ] && ! { [ "$#" -eq 3 ] && [ "$3" = --dry-run ]; }; then
  echo "Usage: recommend.sh owner/repo PR [--dry-run]. Use expertise.py for suggestions." >&2
  exit 2
fi
repo=$1 pr=$2 err=$(mktemp)
trap 'rm -f "$err"' EXIT

author=$(gh pr view "$pr" -R "$repo" --json author -q .author.login)

# One author login per past merged PR, per changed file.
history=$(gh pr diff "$pr" -R "$repo" --name-only | awk -v max="${MAX_FILES:-20}" 'NR <= max' | while read -r path; do
  status=0
  out=$(qodo read pull-request by-file --repo "$repo" --file-path "$path" --limit 20 --json 2>"$err") || status=$?
  # Like launcher-lib.mjs: try the whole output, individual lines, then the outer braces.
  payload=$(jq -Rse '
    . as $text | first(
      ($text, ($text | split("\n")[]),
        ($text | index("{") as $start | rindex("}") as $end |
          select($start != null and $end != null) | .[$start:$end+1])) |
      fromjson? | select(type == "object")
    ) // error("Qodo stdout contains no valid JSON object")
  ' <<<"$out") || exit 1
  code=$(jq -r '.error.code? // .code? // empty' <<<"$payload")
  [ "$code" = MT-NOT-FOUND ] && continue # new file = no history
  if [ "$status" -ne 0 ] || ! jq -e '
    (.error | not) and (.code | not) and
    (.qar_operation_result_truncated != true) and (.pull_requests | type == "array")
  ' <<<"$payload" >/dev/null; then
    echo "qodo failed for $path: $payload" >&2; cat "$err" >&2; exit 1
  fi
  jq -r '.pull_requests[].metadata.author_login // empty' <<<"$payload"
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
