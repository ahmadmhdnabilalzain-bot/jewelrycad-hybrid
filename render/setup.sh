#!/usr/bin/env bash
# Install headless Blender (the bpy wheel) into render/.venv; engine/render.py finds it there.
# Usage: bash render/setup.sh        (needs uv; ~1 GB on disk)
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
uv venv --quiet --allow-existing --python 3.13 "$here/.venv"      # a second run keeps the venv and installs into it
VIRTUAL_ENV="$here/.venv" uv pip install --quiet -r "$here/requirements.txt"
"$here/.venv/bin/python" -c "import bpy; print('bpy', bpy.app.version_string)"
