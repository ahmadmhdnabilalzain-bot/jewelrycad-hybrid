#!/usr/bin/env bash
# Phase 3 jobs need engine modules that are still open PRs. This merges their branches into the runner's
# checkout (never pushed), exactly as the Phase 3 integration was tested in a cloud session. A branch that is
# gone or already in main is a no-op, so once every PR has merged the script does nothing.
# A branch that conflicts beyond the dependency files is skipped with a warning (usually: squash-merged since).
# Dependency files: ours is kept, then each branch's extra dependencies are added with `uv add`.
# usage: bash scripts/overlay_modules.sh branch1 branch2 ...
set -uo pipefail
git config user.email "job@jewelrycad.invalid"
git config user.name "phase3 job overlay"
deps=()
for b in "$@"; do
  if ! git fetch -q origin "$b" 2>/dev/null; then echo "overlay: $b not found (merged and deleted?), skipped"; continue; fi
  if git merge-base --is-ancestor FETCH_HEAD HEAD; then echo "overlay: $b already in this checkout"; continue; fi
  # dependencies this branch adds
  while IFS= read -r d; do deps+=("$d"); done < <(git diff HEAD...FETCH_HEAD -- pyproject.toml | sed -n 's/^+    "\(.*\)",$/\1/p')
  if git merge -q --no-edit FETCH_HEAD >/dev/null 2>&1; then echo "overlay: merged $b"; continue; fi
  git checkout --ours pyproject.toml uv.lock 2>/dev/null; git add pyproject.toml uv.lock 2>/dev/null
  left=$(git diff --name-only --diff-filter=U)
  if [ -n "$left" ]; then  # e.g. a branch squash-merged into main since: its module is in main already
    echo "::warning::overlay: $b conflicts in $left; skipped (its steps run from main or are skipped)"
    git merge --abort; continue
  fi
  git commit -q --no-edit && echo "overlay: merged $b (kept our dependency files)"
done
if [ ${#deps[@]} -gt 0 ]; then
  echo "overlay: dependencies ${deps[*]}"
  uv add -q "${deps[@]}"
fi
ls engine/*.py | tr '\n' ' '; echo
