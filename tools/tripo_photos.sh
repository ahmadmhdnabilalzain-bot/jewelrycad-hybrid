#!/usr/bin/env bash
# tripo.yml: the photos of a set → $2/{holdout,training,bench,fresh} (tools/gate_generate.py photos). Photos only:
# the holdouts' designer files are never downloaded.
#     tools/tripo_photos.sh benchmark|pairs|fresh gategen/src
set -euo pipefail
set_name="$1" src="$2" tmp=$(mktemp -d)
mkdir -p "$src"
touch "$src/manifest.csv"

training() {
  gh release download training-data-v1 -p training_originals.zip -p training.sha256 -D "$tmp/td"
  (cd "$tmp/td" && grep training_originals.zip training.sha256 | sha256sum -c -)
  unzip -q "$tmp/td/training_originals.zip" -d "$src/training"
  # nested archives, several of them without any photo; a design whose photo is missing is reported as blocked
  find "$src/training" -name '*.zip' -print0 | while IFS= read -r -d '' z; do unzip -qo "$z" -d "${z%.zip}" || echo "not extracted: $z"; done
}

case "$set_name" in
  benchmark)
    gh release download blind-holdout-v1 -p holdout_photos.zip -D "$tmp/hp"
    unzip -q "$tmp/hp/holdout_photos.zip" -d "$src/holdout"
    gh release download bench-complex-v1 -p bench_complex_v1.zip -p manifest.csv -D "$tmp/bc"
    unzip -q "$tmp/bc/bench_complex_v1.zip" -d "$src/bench"
    cp "$tmp/bc/manifest.csv" "$src/manifest.csv"
    training
    ;;
  pairs) training ;;
  fresh) gh release download "$RELEASE" -p '*.png' -p '*.jpg' -p '*.jpeg' -p '*.webp' -D "$src/fresh" ;;
  *) echo "unknown set $set_name"; exit 2 ;;
esac
