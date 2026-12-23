#!/usr/bin/env bash
# First setup of the agent's own Runpod disk, mounted at /workspace, on a fresh ubuntu:24.04 machine, as root.
# BRANCH: what to check out. Runpod refuses namespaces, so bubblewrap cannot work there (tried 2026-12-23). Landlock does
# (ABI 4, same day: files, other programs' environment and TCP refused, the job folder open; UDP is not covered by it).
# Until jeweller/workshop.py has walls of that kind, the agent does not run on Runpod and the check below says so.
# Python, uv's cache, the engine and Blender live on the disk, so the next machine has them at once.
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive UV_CACHE_DIR=/workspace/uv/cache UV_PYTHON_INSTALL_DIR=/workspace/uv/python
apt-get update -q >/dev/null
apt-get install -y -q --no-install-recommends ca-certificates git curl >/dev/null
echo "STAGE engine $(date -u +%T)"
cd /workspace
[ -d jewelrycad-hybrid ] || git clone -q --depth 1 --branch "$BRANCH" https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid
# The last check of setup.sh also asks for the Tripo and Claude keys, which this setup must not hold: it reports them missing.
bash jewelrycad-hybrid/agent/machine/setup.sh || echo "setup.sh ended with $?"
echo "STAGE done $(date -u +%T)"
du -sh /workspace
