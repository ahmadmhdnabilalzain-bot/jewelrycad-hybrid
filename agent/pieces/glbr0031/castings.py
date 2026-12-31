"""The files the caster gets for glbr0031, one per casting; every shape in them is judged alone.

    .venv/bin/python agent/pieces/glbr0031/castings.py data/proof/signed/glbr0031/castings

line.stl    28 links and both clasp halves. They hang in each other and cannot be cast apart; the clasp stands open, so
            that no two parts lie closer than in the joints themselves.
strap.stl   the folding strap of the clasp, hung in its hinge at the bench with a bought pin.

It writes castings.json beside this file: weight and smallest gap of each file, what castability and the casting routes say of each shape.
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / 'engine'))

import castability  # noqa: E402
import export  # noqa: E402
import seats  # noqa: E402
from bench import checklist, live, machines  # noqa: E402
from joints.base import rotation_about  # noqa: E402

OPEN_MM = 14.0              # between the clasp halves on the print: the tongue is 11.4 mm long
G_PER_MM3 = 0.01517


def laid_open(m, assembly) -> list:
    """(name, solid) of the line with every joint turned a little straighter, so that the clasp stands OPEN_MM apart."""
    parts = dict(assembly.parts)
    order = [f'link_{i + 1:02d}' for i in range(m.LINKS)]
    chain = ['clasp_tongue', *order, 'clasp_box']
    about = {(a, b): p for a, b, p in assembly.joints}
    turn = np.degrees(OPEN_MM / m.JOINT) / (len(chain) - 1)
    out, pose = [], np.eye(4)
    for before, name in zip([None, *chain], chain):
        if before:
            at = about.get((before, name)) or about[(name, before)]
            pose = pose @ np.vstack([rotation_about(at, (0, 1, 0), -turn), [0, 0, 0, 1]])[:4]
        out.append((name, parts[name].transform(pose[:3])))
    return out


def smallest_gap(solids) -> float:
    near = lambda a, b: a.min_gap(b, 1.0)
    return min(near(a, b) for i, (_, a) in enumerate(solids) for _, b in solids[i + 1:])


def main(out: str) -> int:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    m = live._load(HERE / 'build.py')
    piece = m.build(None)
    line = laid_open(m, piece.assembly)
    safety = [('safety', dict(piece.assembly.parts)['safety'])]
    record, wrong = {}, []
    for name, solids in (('line', line), ('strap', safety)):
        metal = seats.manifold_to_trimesh(m.m3d.Manifold.compose([s for _, s in solids]))
        export.export_stl(export.clean_for_stl(metal)[0], out / f'{name}.stl')
        record[name] = {'bodies': len(solids), 'grams': round(metal.volume * G_PER_MM3, 2),
                        'smallest_gap_mm': round(smallest_gap(solids), 3) if len(solids) > 1 else None}
    for name in ('link_01', 'clasp_box', 'clasp_tongue', 'safety'):                  # the 28 links are one shape
        mesh = export.clean_for_stl(seats.manifold_to_trimesh(dict([*line, *safety])[name]))[0]
        report, thick = castability.analyse(mesh.triangles, kind='bracelet', karat=m.KARAT, scale=1.0)
        routes = machines.table(mesh, piece.order, thick)
        faults = checklist.casting_failures(report) + machines.no_route(routes)
        wrong += [f'{name}: {f}' for f in faults]
        record[name] = {'faults': faults, 'checks': {k: v['verdict'] for k, v in report['checks'].items()},
                        'printers': yes(routes['printers']), 'casters': yes(routes['casters'])}
        print(name, json.dumps(record[name]), flush=True)
    print(json.dumps({k: record[k] for k in ('line', 'strap')}), *wrong, sep='\n')
    (HERE / 'castings.json').write_text(json.dumps(record, indent=1) + '\n', encoding='utf-8')
    return 1 if wrong else 0


def yes(answers: dict) -> dict:
    """{'yes': [who], 'unsure': [who], 'no': [who]}"""
    said = {}
    for who, a in answers.items():
        said.setdefault(a['answer'], []).append(who)
    return said


if __name__ == '__main__':
    raise SystemExit(main(*sys.argv[1:]))
