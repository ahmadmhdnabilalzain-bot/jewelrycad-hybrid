#!/usr/bin/env bash
# Rewrites the pinned "Live project status" issue. Run by .github/workflows/status.yml.
set -euo pipefail
R="$GITHUB_REPOSITORY"
out=$(mktemp)
open_prs=$(gh pr list -R "$R" --state open --json headRefName --jq '.[].headRefName')
branches=$(gh api "repos/$R/branches?per_page=100" --paginate --jq '.[].name' | grep -vx main || true)
no_pr=$(comm -23 <(printf '%s\n' "$branches" | sort -u | sed '/^$/d') <(printf '%s\n' "$open_prs" | sort -u | sed '/^$/d'))
n_branches=$(printf '%s\n' "$branches" | sed '/^$/d' | wc -l)
n_prs=$(printf '%s\n' "$open_prs" | sed '/^$/d' | wc -l)
{
  echo "# 📊 Live project status"
  echo "_Auto-updated every ~10 min and on every PR change by \`.github/workflows/status.yml\`. Last update: **$(date -u '+%Y-%m-%d %H:%M UTC')**._"
  echo
  echo "| Agents working now (active branches) | Open PRs awaiting CI/merge |"
  echo "|---|---|"
  echo "| **$n_branches** | **$n_prs** |"
  echo
  echo "Exact live list of the cloud agent sessions: **https://claude.ai/code**. Each agent works on its own branch and opens a PR, so everything it produces shows up below."
  echo
  echo "## In progress: open pull requests"
  echo "| PR | What | Branch | CI | Last update (UTC) |"
  echo "|---|---|---|---|---|"
  gh pr list -R "$R" --state open --json number,title,headRefName,updatedAt,statusCheckRollup --jq '.[] | "| #\(.number) | \(.title) | `\(.headRefName)` | \((.statusCheckRollup // []) as $c | if ($c|length)==0 then "⏳ waiting" elif ($c|any((.conclusion // .state)=="FAILURE")) then "❌ failing" elif ($c|all((.conclusion // .state)=="SUCCESS" or (.conclusion // .state)=="SKIPPED")) then "✅ passing" else "🔄 running" end) | \(.updatedAt[0:16]|sub("T";" ")) |"'
  echo
  echo "## Working, no PR yet"
  if [ -n "$no_pr" ]; then printf '%s\n' "$no_pr" | sed 's/.*/- `&`/'; else echo "_none_"; fi
  echo
  echo "## Done: recently merged"
  echo "| PR | What | Merged (UTC) |"
  echo "|---|---|---|"
  gh pr list -R "$R" --state merged --limit 12 --json number,title,mergedAt --jq '.[] | "| #\(.number) | \(.title) | \(.mergedAt[0:16]|sub("T";" ")) |"'
  echo
  echo "## Recent runs on GitHub Actions"
  echo "| Workflow | Branch | Result | Started (UTC) |"
  echo "|---|---|---|---|"
  gh run list -R "$R" --limit 12 --json workflowName,headBranch,status,conclusion,createdAt,url --jq '.[] | select(.workflowName!="status") | "| [\(.workflowName)](\(.url)) | `\(.headBranch)` | \(if .status!="completed" then "🔄 \(.status)" elif .conclusion=="success" then "✅ success" else "❌ \(.conclusion)" end) | \(.createdAt[0:16]|sub("T";" ")) |"'
  echo
  echo "## Data and results (releases)"
  gh release list -R "$R" --limit 20 --json tagName,name --jq '.[] | "- [`\(.tagName)`](https://github.com/'"$R"'/releases/tag/\(.tagName)): \(.name)"'
  echo
  echo "Plan and decisions: [README](https://github.com/$R#readme) · [PLAN.md](https://github.com/$R/blob/main/PLAN.md)"
} > "$out"
gh label create status-board -R "$R" --color 0E8A16 --description "Auto-updated live status" >/dev/null 2>&1 || true
num=$(gh issue list -R "$R" --label status-board --state open --json number --jq '.[0].number // empty')
if [ -z "$num" ]; then
  url=$(gh issue create -R "$R" --title "📊 Live project status" --label status-board --body-file "$out")
  num=${url##*/}
  gh issue pin "$num" -R "$R" || true
else
  gh issue edit "$num" -R "$R" --body-file "$out" >/dev/null
fi
echo "status board: https://github.com/$R/issues/$num"
