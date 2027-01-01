#!/bin/sh
# look.sh <work>: the trial clay and its near views beside the photos (left, right, front eyes)
set -e; cd "$(dirname "$0")"; P=../../.venv/bin/python; $P sculpt.py $1 try | grep -v skin; $P seen.py $1/try.npz $1/see_L.jpg L:1180,980,2640,2440:.9 & $P seen.py $1/try.npz $1/see_R.jpg R:1340,1120,2760,2380:.9 & $P seen.py $1/try.npz $1/see_F.jpg F:1460,960,2720,1660:1. & wait
