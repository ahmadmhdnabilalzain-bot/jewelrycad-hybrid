#!/usr/bin/env bash
# First setup of the agent's own Runpod disk, mounted at /workspace, on a fresh ubuntu:24.04 machine, as root.
# The sandbox is tried before anything is downloaded: without it the agent may not run there. BRANCH: what to check out.
# Python, uv's cache, the engine and Blender live on the disk, so the next machine has them at once.
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive UV_CACHE_DIR=/workspace/uv/cache UV_PYTHON_INSTALL_DIR=/workspace/uv/python
echo "STAGE sandbox $(date -u +%T)"
apt-get update -q >/dev/null
apt-get install -y -q --no-install-recommends bubblewrap ca-certificates git curl util-linux libcap2-bin >/dev/null
walls=(bwrap --unshare-all --new-session --die-with-parent --dev /dev --proc /proc --tmpfs /tmp
       --ro-bind /usr /usr --ro-bind-try /lib /lib --ro-bind-try /lib64 /lib64 --ro-bind-try /bin /bin)
if ! "${walls[@]}" -- true; then
    echo "SANDBOX REFUSED; what this machine allows:"
    grep -E 'Cap(Eff|Bnd)|Seccomp|NoNewPrivs' /proc/self/status || true
    cat /proc/sys/user/max_user_namespaces /proc/sys/kernel/apparmor_restrict_unprivileged_userns 2>&1 || true
    unshare --user true && echo "user namespace: yes" || echo "user namespace: no"
    unshare --mount true && echo "mount namespace: yes" || echo "mount namespace: no"
    exit 3
fi
echo "SANDBOX OK"

echo "STAGE engine $(date -u +%T)"
cd /workspace
[ -d jewelrycad-hybrid ] || git clone -q --depth 1 --branch "$BRANCH" https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid
# The last check of setup.sh also asks for the Tripo and Claude keys, which this setup must not hold: it reports them missing.
bash jewelrycad-hybrid/agent/machine/setup.sh || echo "setup.sh ended with $?"
echo "STAGE done $(date -u +%T)"
du -sh /workspace
