#!/usr/bin/env bash
cd /home/user/jewelrycad-hybrid
lane="$1"; ids="$2"
exec .venv/bin/python tools/launch_gate_local.py run --only "$ids" --run sb2 \
  --bundle "analysis/launch_gate/local/sb2/lane-${lane}.json" --resume \
  --cad --cad-only --no-render --cad-judge none --max-seconds 2700 --kill-after 3600
