#!/bin/bash
# All checks after a change, about 6 min. Run in analysis/opus_sculptor_ram:  bash checks/kit/all.sh PHOTOS BEFORE
# PHOTOS = folder with the four museum photos (absolute). BEFORE = folder with the clay_*.jpg of the state to compare with
# and before.npy, the points of its form (see handover/sessions/ram.md).
set -e
export PHOTOS=$1 PYTHONPATH=.; B=$2; K=checks/kit; PY=../../.venv/bin/python
$PY look.py $PHOTOS clay.jpg .1 > clay.txt; rm -f clay.jpg; grep -E "size|miss" clay.txt
$PY $K/four.py; $PY $K/holes.py $PHOTOS
$PY $K/before_after.py $B before_after.jpg
$PY checks/judge_lines.py $PHOTOS > checks/judge_lines.txt; git diff -U0 checks/judge_lines.txt
echo "without the shadow mask:"; $PY $K/w.py $PHOTOS | grep "+ horn, upper"
$PY $K/moved.py $B/before.npy
$PY checks/size.py | tr '|' '\n' | grep "^ 25 H"
