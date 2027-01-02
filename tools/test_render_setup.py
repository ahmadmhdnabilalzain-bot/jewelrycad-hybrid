"""render/setup.sh runs again on a machine that already has render/.venv (RJ-11). The real `uv venv` makes the venv;
only the download of bpy is replaced, by a `bpy` module written into it.

    python tools/test_render_setup.py
"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

RENDER = Path(__file__).resolve().parents[1] / 'render'
FAKE_UV = """#!/usr/bin/env bash
set -euo pipefail
if [ "$1" = pip ]; then
    site="$("$VIRTUAL_ENV/bin/python" -c 'import sysconfig; print(sysconfig.get_path("purelib"))')"
    printf 'class app:\\n    version_string = "stub"\\n' > "$site/bpy.py"
else
    exec "{uv}" "$@"
fi
"""


def test_setup_runs_twice():
    uv = shutil.which('uv')
    assert uv, 'uv is not on PATH'
    with tempfile.TemporaryDirectory() as tmp:
        here = Path(tmp) / 'render'
        here.mkdir()
        for name in ('setup.sh', 'requirements.txt'):
            shutil.copyfile(RENDER / name, here / name)
        fake = Path(tmp) / 'bin' / 'uv'
        fake.parent.mkdir()
        fake.write_text(FAKE_UV.replace('{uv}', uv))
        fake.chmod(0o755)
        env = os.environ | {'PATH': f'{fake.parent}{os.pathsep}{os.environ["PATH"]}'}
        for attempt in (1, 2):
            run = subprocess.run(['bash', str(here / 'setup.sh')], env=env, capture_output=True, text=True, check=False)
            assert run.returncode == 0 and 'bpy stub' in run.stdout, f'run {attempt}: {run.returncode} {run.stderr}'


if __name__ == '__main__':
    test_setup_runs_twice()
    print('test_setup_runs_twice ok')
