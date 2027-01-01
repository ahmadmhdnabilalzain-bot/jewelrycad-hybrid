#!/bin/sh
# look.sh <work>: the trial clay and its near views beside the photos (left, right, front eyes)
set -e; cd "$(dirname "$0")"; P=../../.venv/bin/python; $P sculpt.py $1 try | grep -v skin; $P seen.py $1/try.npz $1/see_L.jpg L:1180,980,2640,2440:.9 & $P seen.py $1/try.npz $1/see_R.jpg R:1340,1120,2760,2380:.9 & $P seen.py $1/try.npz $1/see_F.jpg F:1460,960,2720,1660:1. & $P seen.py $1/try.npz $1/see_C.jpg R:1500,600,2780,1320:.95 F:1000,540,3060,1240:.6 L:1380,620,2480,1420:1. & wait
