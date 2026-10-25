#!/usr/bin/env bash
# Mechanical coordinator, run every 15 min by .github/workflows/coordinator.yml.
# For every open, NON-DRAFT pull request (agents mark a PR ready when its work is done):
#   - conflicts only in pyproject.toml dependency lists and/or uv.lock → merge main, keep both deps, re-lock, push, re-run CI
#   - required check `self-checks` passed (and `web`, when present) and the PR is mergeable → squash-merge and delete the branch
#   - any other conflict → label `needs-coordinator` and leave it for the hourly AI coordinator
set -euo pipefail
R="$GITHUB_REPOSITORY"
git config user.name "jewelrycad-coordinator"
git config user.email "coordinator@users.noreply.github.com"
gh label create needs-coordinator -R "$R" --color D93F0B --description "Coordinator could not resolve automatically" >/dev/null 2>&1 || true

for n in $(gh pr list -R "$R" --state open --json number,isDraft --jq '.[] | select(.isDraft == false) | .number'); do
  info=$(gh pr view "$n" -R "$R" --json mergeable,headRefName,statusCheckRollup)
  mergeable=$(jq -r .mergeable <<<"$info")
  head=$(jq -r .headRefName <<<"$info")
  checks=$(jq -r '[.statusCheckRollup[]? | select(.name == "self-checks")] | sort_by(.startedAt // "") | [.[] | (.conclusion // .state)] | (map(select(. != "SKIPPED" and . != "CANCELLED")) | last) // last // "NONE"' <<<"$info")
  # latest real run of each check wins: a SKIPPED run left over from the PR's draft days must not shadow it
  # the web app job (web/) must not be red either; NONE = no such check on this PR
  web=$(jq -r '[.statusCheckRollup[]? | select(.name == "web")] | sort_by(.startedAt // "") | [.[] | (.conclusion // .state)] | (map(select(. != "SKIPPED" and . != "CANCELLED")) | last) // last // "NONE"' <<<"$info")
  echo "PR #$n [$head] mergeable=$mergeable self-checks=$checks web=$web"

  if [ "$mergeable" = "CONFLICTING" ]; then
    git fetch -q origin main "$head:refs/remotes/origin/$head"
    git checkout -q -B "$head" "origin/$head"
    if ! git merge --no-edit -q origin/main; then
      conflicted=$(git diff --name-only --diff-filter=U | sort | tr '\n' ' ')
      if [ "$conflicted" = "pyproject.toml uv.lock " ] || [ "$conflicted" = "uv.lock " ] || [ "$conflicted" = "pyproject.toml " ]; then
        if grep -q '^<<<<<<<' pyproject.toml; then
          python3 - <<'PY'
import re
s = open('pyproject.toml', encoding='utf-8').read()
def keep_both(m):
    lines = [l for l in (m.group(1) + m.group(2)).splitlines(keepends=True) if l.strip()]
    seen, out = set(), []
    for l in lines:
        if l.strip() not in seen:
            seen.add(l.strip()); out.append(l)
    return ''.join(sorted(out, key=str.lower))
s = re.sub(r'<<<<<<<[^\n]*\n(.*?)=======\n(.*?)>>>>>>>[^\n]*\n', keep_both, s, flags=re.S)
assert '<<<<<<<' not in s
open('pyproject.toml', 'w', encoding='utf-8', newline='\n').write(s)
PY
        fi
        git checkout --theirs uv.lock 2>/dev/null || true
        uv lock -q
        git add pyproject.toml uv.lock
        git commit -q --no-edit
      else
        git merge --abort
        gh pr edit "$n" -R "$R" --add-label needs-coordinator >/dev/null
        echo "  conflicts in: $conflicted → labelled needs-coordinator"
        continue
      fi
    fi
    git push -q origin "HEAD:$head"
    gh workflow run ci.yml -R "$R" --ref "$head"   # pushes by the workflow token don't trigger CI on their own
    echo "  merged main into $head, CI re-dispatched"
    continue
  fi

  if [ "$checks" = "SUCCESS" ] && [ "$mergeable" = "MERGEABLE" ] && { [ "$web" = "SUCCESS" ] || [ "$web" = "NONE" ] || [ "$web" = "SKIPPED" ]; }; then
    gh pr merge "$n" -R "$R" --squash --delete-branch && echo "  merged #$n"
  fi
done
