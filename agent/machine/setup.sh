#!/usr/bin/env bash
# Everything the jeweller agent needs on a fresh Debian or Ubuntu machine, once. Safe to run again.
# Usage, as root, from anywhere: bash agent/machine/setup.sh        (~4 GB on disk)
# Afterwards nothing of a job depends on anyone: a photo and an order in, files out.
set -euo pipefail
root="$(cd "$(dirname "$0")/../.." && pwd)"

# bubblewrap: the sandbox of the agent's own code. The rest: what OpenCascade and Blender load, and fonts for engraving.
apt-get update -q
apt-get install -y -q --no-install-recommends bubblewrap util-linux curl ca-certificates git fontconfig \
    libgl1 libegl1 libglu1-mesa libx11-6 libxi6 libxxf86vm1 libxfixes3 libxrender1 libxkbcommon0 libsm6 libice6 libgomp1
command -v uv >/dev/null || curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR=/usr/local/bin sh

cd "$root"
uv sync --frozen --python 3.13
[ -x render/.venv/bin/python ] || bash render/setup.sh
cd engine && ../.venv/bin/python -m jeweller.machine
