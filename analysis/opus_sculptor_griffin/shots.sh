#!/usr/bin/env bash
# shots.sh <clay.npz> <out.jpg>: the places mended on 1 January beside the photos
cd "$(dirname "$0")"; ../../.venv/bin/python seen.py $1 $2 R:1400,1600,2500,2380:1 F:1780,1240,2400,1760:1.6 L:1380,720,2480,1420:.9 F:1000,540,3060,1240:.5
