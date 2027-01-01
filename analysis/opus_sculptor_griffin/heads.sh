#!/usr/bin/env bash
# heads.sh <clay.npz> <out folder>: the whole head beside all four photos, and the worked places near
cd "$(dirname "$0")"; P=../../.venv/bin/python
$P seen.py $1 $2/clay_all_LR.jpg L:620,420,3400,2500:.5 R:0,420,3500,2500:.5 & $P seen.py $1 $2/clay_all_FB.jpg F:900,480,3250,2320:.55 B:540,500,2950,2420:.55 & wait
