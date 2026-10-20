"""Blender renders (engine/render.py render_job) of the seated meshes written by run.py, for the vision judge.

usage: uv run python analysis/complex_seats/render_seated.py <out dir> CB01 [CB02 ...] [--preset preview]
Reads <out>/<id>/<id>_seated.stl and gems.json; writes <out>/<id>/renders/ and adds them to job_report.json.
"""
import json
import sys
from pathlib import Path

import trimesh

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'engine'))
import export  # noqa: E402
import render as R  # noqa: E402

READINGS = json.loads((ROOT / 'analysis/bench_complex/readings.json').read_text())['readings']


def main(argv):
    out = Path(argv[0])
    preset = argv[argv.index('--preset') + 1] if '--preset' in argv else 'preview'
    for k in [a for a in argv[1:] if a.startswith('CB')]:
        job = out / k
        mesh = trimesh.load(job / f'{k}_seated.stl')
        gems = [export.Stone(g['shape'], tuple(g['size_mm']), tuple(g['position']), tuple(g['direction']), 'pave',
                             material='diamond') for g in json.loads((job / 'gems.json').read_text())]
        spec = READINGS[k]['design_spec']
        colour = (spec.get('metal') or {}).get('colour') or 'yellow'
        kind = 'ring' if spec['piece']['category'] == 'ring' else None
        files = R.render_job(mesh, gems, job / 'renders', metal=colour if colour in ('yellow', 'rose', 'white') else 'yellow',
                             karat='18k', preset=preset, name=k, kind=kind)
        rep = json.loads((job / 'job_report.json').read_text())
        rep['output']['renders'] = [str(Path(f).relative_to(job)) for f in files]
        (job / 'job_report.json').write_text(json.dumps(rep, indent=1))
        print(k, [Path(f).name for f in files], flush=True)


if __name__ == '__main__':
    main(sys.argv[1:])
