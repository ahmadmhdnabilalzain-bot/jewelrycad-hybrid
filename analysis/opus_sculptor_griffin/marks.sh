#!/usr/bin/env bash
# marks.sh <field.npz> <out.jpg>: the places with hand marks beside the photos
cd "$(dirname "$0")"; ../../.venv/bin/python seen.py $1 $2 L:1380,720,2560,1420:1 R:1540,680,2760,1420:1 F:1080,780,1680,1240:1.4 L:2180,1480,2680,2260:1 R:1400,1600,2100,2380:1
