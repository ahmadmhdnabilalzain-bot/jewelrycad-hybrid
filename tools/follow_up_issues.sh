#!/usr/bin/env bash
# One issue per entry of an issues.json ([{title, body}]), labelled `follow-up` and $2. An open issue with the same
# title is left alone.    bash tools/follow_up_issues.sh gate/report/issues.json launch-gate
set -euo pipefail
issues="$1" label="$2"
gh label create follow-up --color FBCA04 --description "Engine follow-up" 2> /dev/null || true  # exists already
gh label create "$label" --color B60205 2> /dev/null || true
open=$(gh issue list --state open --label "$label" --limit 1000 --json title --jq '.[].title')
body=$(mktemp)
for i in $(seq 0 $(($(jq length "$issues") - 1))); do
  title=$(jq -r ".[$i].title" "$issues")
  if grep -Fxq -- "$title" <<< "$open"; then echo "open already: $title"; continue; fi
  jq -r ".[$i].body" "$issues" > "$body"
  gh issue create --title "$title" --body-file "$body" --label follow-up --label "$label"
done
