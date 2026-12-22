#!/usr/bin/env bash
# launch-gate.yml: every output of this run so far → gate/{plan.json,c_plan.json,out,c_out,c_in,regression_items,judged}.
# A design or pair job that left nothing stays missing: the reports count it as a failure.
set -euo pipefail
mkdir -p gate/dl gate/regression_items
gh run download "$GITHUB_RUN_ID" -D gate/dl
cp gate/dl/gate-plan/*.json gate/
for t in gate/dl/design-*/up.tar gate/dl/pair-*/up.tar gate/dl/scored-*/up.tar; do  # scored-* replaces the pair's result
  if [ -f "$t" ]; then tar -xf "$t" -C gate; fi
done
if [ -d gate/dl/judged ]; then cp -r gate/dl/judged gate/judged; fi
