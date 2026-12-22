"""Is this machine ready for the agent? Every need is tried, not assumed.

    python -m jeweller.machine          (from engine/)          exit 0 only when everything a job needs works
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

MIN_CORES, MIN_GB, MIN_DISK_GB = 4, 15, 10


def _hardware() -> str:
    cores = len(os.sched_getaffinity(0))
    gb = os.sysconf('SC_PAGE_SIZE') * os.sysconf('SC_PHYS_PAGES') / 2**30
    disk = shutil.disk_usage(Path(__file__).anchor).free / 2**30
    said = f'{cores} cores, {gb:.0f} GB memory, {disk:.0f} GB free'
    if cores < MIN_CORES or gb < MIN_GB or disk < MIN_DISK_GB:
        raise RuntimeError(f'{said}; a job needs {MIN_CORES}, {MIN_GB} and {MIN_DISK_GB}')
    return said


def _knowledge() -> str:
    from bench import know
    found = know.ask('how thin may a prong be')
    if not found:
        raise RuntimeError('the knowledge does not answer')
    return f'answers, for example from {found[0].where}'


def _sandbox() -> str:
    from .workshop import Workshop
    with tempfile.TemporaryDirectory() as d:
        shop = Workshop(Path(d) / 'bench')
        shop.use('write', {'path': 'a.py', 'text': "import cadquery, manifold3d\nfrom bench import checklist\nprint('ready')"})
        said = shop.use('run', {'script': 'a.py'})[0]['text']
    if not said.startswith('finished') or 'ready' not in said:
        raise RuntimeError(f'the sandbox does not run a script: {said[-400:]}')
    return 'runs the engine, without network and keys'


def _pictures() -> str:
    import trimesh

    from bench import camera, look
    with tempfile.TemporaryDirectory() as d:
        ball = trimesh.creation.icosphere(subdivisions=3, radius=5)
        look.render(ball, [], camera.facing((64, 64), .2, (32, 32)), d, views=('photo',), size=64, samples=1)
    return 'Blender draws'


def _forms() -> str:
    if not os.environ.get('TRIPO_API_KEY'):
        raise RuntimeError('TRIPO_API_KEY is not set: no rough forms for sculpted parts')
    import preprocess
    preprocess.model_path('birefnet')                                  # fetched once, so no job waits for it
    return 'key present (not tried: a try costs money), background remover on disk'


def _model() -> str:
    from .model import Model
    name = Model(client=object()).name
    if not os.environ.get('ANTHROPIC_API_KEY'):
        raise RuntimeError('ANTHROPIC_API_KEY is not set')
    return f'{name}, key present (not tried: a try costs money)'


NEEDS = {'hardware': _hardware, 'knowledge': _knowledge, 'sandbox': _sandbox, 'pictures': _pictures, 'forms': _forms, 'model': _model}


def main() -> int:
    missing = 0
    for name, need in NEEDS.items():
        try:
            print(f'ok      {name}: {need()}', flush=True)
        except Exception as e:  # noqa: BLE001 - the point is to say what is missing, all of it
            missing += 1
            print(f'MISSING {name}: {e}', flush=True)
    print('ready' if not missing else f'NOT ready: {missing} missing')
    return 1 if missing else 0


if __name__ == '__main__':
    sys.exit(main())
