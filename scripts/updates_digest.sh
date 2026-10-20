#!/usr/bin/env bash
# Posts a short progress update as a COMMENT on the "📣 Updates" issue, so the founder gets a GitHub notification.
# Covers the last WINDOW_MIN minutes (default 16). Run by .github/workflows/coordinator.yml on its 15-min schedule.
set -euo pipefail
R="$GITHUB_REPOSITORY"; W="${WINDOW_MIN:-16}"
since=$(date -u -d "-$W min" +%Y-%m-%dT%H:%M:%SZ)
merged=$(gh pr list -R "$R" --state merged --limit 50 --json number,title,mergedAt --jq ".[] | select(.mergedAt > \"$since\") | \"- ✅ merged #\(.number) \(.title)\"")
opened=$(gh pr list -R "$R" --state open --limit 50 --json number,title,createdAt,isDraft --jq ".[] | select(.createdAt > \"$since\") | \"- 🆕 #\(.number) \(.title)\(if .isDraft then \" (draft)\" else \"\" end)\"")
failed=$(gh run list -R "$R" --limit 40 --json workflowName,conclusion,createdAt,url,headBranch --jq ".[] | select(.createdAt > \"$since\" and .conclusion==\"failure\" and .workflowName!=\"status\") | \"- ❌ [\(.workflowName)](\(.url)) on \(.headBranch)\"")
issues=$(gh issue list -R "$R" --state all --limit 50 --json number,title,createdAt,labels --jq ".[] | select(.createdAt > \"$since\") | select([.labels[].name] | index(\"follow-up\")) | \"- 📝 new task #\(.number) \(.title)\"")
n_open=$(gh pr list -R "$R" --state open --json number --jq length)
n_branches=$(gh api "repos/$R/branches?per_page=100" --jq '[.[] | select(.name != "main")] | length')
n_tasks=$(gh issue list -R "$R" --label follow-up --state open --json number --jq length)
body="**Update $(date -u '+%H:%M') UTC** · agents working (branches): **$n_branches** · open PRs: **$n_open** · queued tasks: **$n_tasks**"
changes=$(printf '%s\n' "$merged" "$opened" "$issues" "$failed" | sed '/^$/d')
if [ -n "$changes" ]; then body="$body
$changes"; else body="$body
- no merges or new PRs in the last $W min; agents still building"; fi
body="$body
[status board](https://github.com/$R/issues?q=label%3Astatus-board) · [coordinator log](https://github.com/$R/issues/26)"
gh label create updates -R "$R" --color 5319E7 --description "15-min progress updates" >/dev/null 2>&1 || true
num=$(gh issue list -R "$R" --label updates --state open --json number --jq '.[0].number // empty')
if [ -z "$num" ]; then
  url=$(gh issue create -R "$R" --title "📣 Updates (every 15 min)" --label updates --body "A progress comment is posted here every 15 minutes. Subscribe to this issue to get notified.")
  num=${url##*/}; gh issue pin "$num" -R "$R" || true
fi
# throttle: GitHub's cron never fired on this repo, so this runs on every coordinator event; post at most every 15 min
last=$(gh api "repos/$R/issues/$num/comments?per_page=100" --jq 'last(.[].created_at) // empty')
if [ -n "$last" ] && [ $(( $(date -u +%s) - $(date -u -d "$last" +%s) )) -lt 840 ]; then echo "last update < 14 min ago; skipped"; exit 0; fi
gh issue comment "$num" -R "$R" --body "$body" >/dev/null
echo "posted update to #$num"
