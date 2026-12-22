#!/usr/bin/env bash
# render.yml: the files of one design of analysis/render/gold_gate.py → $2. Training data and our own H1 ring only,
# never a holdout's designer file.    bash tools/render_design.sh mermaid data
set -euo pipefail
design="$1" data="$2" tmp=$(mktemp -d)
mkdir -p "$data"
if [ "$design" = H1 ]; then
  gh release download phase3-jobs-v3 -p H1_job.zip -D "$tmp"
  unzip -q "$tmp/H1_job.zip" 'H1_ring_*_mm.stl' H1_manifest.json -x '*light*' -d "$data/h1"
  exit 0
fi
gh release download training-data-v1 -p training_originals.zip -p training_designer_stl.zip -p training.sha256 -D "$tmp"
(cd "$tmp" && sha256sum -c training.sha256)
unzip -q "$tmp/training_originals.zip" -x '*.zip' -d "$data"
unzip -q "$tmp/training_designer_stl.zip" '*/20.stl' '*EE1.stl' '*EE2.stl' -d "$data/designer"
unzip -q "$tmp/training_originals.zip" goddess-of-the-sea.zip 3alola-earning1.zip -d "$tmp"
unzip -q "$tmp/3alola-earning1.zip" 3alola-earning1.stl -d "$data/earring"
if [ "$design" = mermaid ]; then
  unzip -q "$tmp/goddess-of-the-sea.zip" -d "$tmp/mermaid"
  sudo apt-get install -y -q unar > /dev/null
  unar -q -o "$data/mermaid" "$(find "$tmp/mermaid" -name '*.rar')"
fi
