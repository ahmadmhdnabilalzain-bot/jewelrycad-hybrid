#!/usr/bin/env bash
# build.sh <work folder>: the clay with its hand work from nothing (about 14 min, 8.3 GB); log in <work>/build.log
cd "$(dirname "$0")"; P=../../.venv/bin/python; W=$1; mkdir -p $W; rm -f $W/build.ok
for s in "masks.py photos $W" "head.py $W" "ground.py $W .07" "sculpt.py $W ease" "sculpt.py $W closed" "detail.py $W"; do echo "== $s"; $P $s || { echo "FAIL $s"; exit 1; }; done > $W/build.log 2>&1 && echo ok > $W/build.ok
