"""The files the caster gets for glbr0031, one per casting; every shape in them is judged alone.

    .venv/bin/python agent/pieces/glbr0031/castings.py data/proof/signed/glbr0031/castings

links.stl         14 links that hang in each other, curled tighter than worn so that 0.3 mm is between them; cast it twice.
                  (28 curled so would run into their own tail.)
clasp_box.stl     the long half of the clasp, clasp_tongue.stl the short one with its spring; safety.stl the folding strap
                  Hung in each other at the bench: a bought pin for the strap, wire bars in the clasp box and
                  in the first link of each run.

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

RUN_OF = 14                 # links in one casting
CURL = 2.0                  # degrees every joint of the links is turned tighter than worn: it opens the links to the pool's 0.3 mm
GROOVE = 0.67                # for the 0.65 mm wire
G_PER_MM3 = 0.01517


def curled(m, assembly) -> list:
    """(name, solid) of one run, every joint CURL tighter."""
    parts, about = dict(assembly.parts), {(a, b): p for a, b, p in assembly.joints}
    names = [f'link_{i + 1:02d}' for i in range(RUN_OF)]
    out, pose = [], np.eye(4)
    for before, name in zip([None, *names], names):
        if before:
            pose = pose @ np.vstack([rotation_about(about[(before, name)], (0, 1, 0), CURL), [0, 0, 0, 1]])[:4]
        solid = parts[name] if before else barless(m, parts[name], about[('clasp_tongue', name)])
        out.append((name, solid.transform(pose[:3])))
    return out


def barless(m, solid, at):
    """The part whose bar is a wire laid in after casting: a groove in its end face stands in the bar's place."""
    at, box = np.array(at), np.array(solid.bounding_box())
    along = np.array([at[2], 0.0, -at[0]]) / np.hypot(at[0], at[2])
    along *= np.sign(along @ (at - (box[:3] + box[3:]) / 2))                        # out of the part
    reach = m.EYE_HALF + m.SIDE_GAP + 0.30
    rod = m.m3d.Manifold.cylinder(2 * reach, GROOVE / 2, GROOVE / 2, 72, True).rotate([90, 0, 0]).translate(at.tolist())
    return m.one_body(solid - m.m3d.Manifold.batch_hull([rod, rod.translate((1.5 * along).tolist())]), 'part without its bar')


def smallest_gap(solids) -> float:
    def near(a, b):
        p, q = np.array(a.bounding_box()), np.array(b.bounding_box())
        apart = np.maximum(p[:3] - q[3:], q[:3] - p[3:]).max()
        return 1.0 if apart > 1.0 else a.min_gap(b, 1.0)
    return min(near(a, b) for i, (_, a) in enumerate(solids) for _, b in solids[i + 1:])


def main(out: str) -> int:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    m = live._load(HERE / 'build.py')
    piece = m.build(None)
    parts, about = dict(piece.assembly.parts), {(a, b): p for a, b, p in piece.assembly.joints}
    line = curled(m, piece.assembly)
    single = [('clasp_box', barless(m, parts['clasp_box'], about[('link_28', 'clasp_box')])), ('clasp_tongue', parts['clasp_tongue']),
              ('safety', parts['safety'])]
    record, wrong = {}, []
    for name, solids in (('links', line), *((n, [(n, s)]) for n, s in single)):
        metal = seats.manifold_to_trimesh(m.m3d.Manifold.compose([s for _, s in solids]))
        export.export_stl(export.clean_for_stl(metal)[0], out / f'{name}.stl')
        record[name] = {'bodies': len(solids), 'grams': round(metal.volume * G_PER_MM3, 2),
                        'smallest_gap_mm': round(smallest_gap(solids), 3) if len(solids) > 1 else None}
    for name in ('link_01', 'link_02', 'clasp_box', 'clasp_tongue', 'safety'):       # link_02 to link_28 are one shape
        mesh = export.clean_for_stl(seats.manifold_to_trimesh(dict([*line, *single])[name]))[0]
        report, thick = castability.analyse(mesh.triangles, kind='bracelet', karat=m.KARAT, scale=1.0)
        routes = machines.table(mesh, piece.order, thick)
        faults = checklist.casting_failures(report) + machines.no_route(routes)
        wrong += [f'{name}: {f}' for f in faults]
        record[name] = {**record.get(name, {}), 'faults': faults, 'checks': {k: v['verdict'] for k, v in report['checks'].items()},
                        'printers': yes(routes['printers']), 'casters': yes(routes['casters'])}
        print(name, json.dumps(record[name]), flush=True)
    gap = record['links']['smallest_gap_mm']
    wrong += [f'links: {gap} mm between two links: they are cast in each other and need 0.3'] if gap < 0.295 else []
    print(json.dumps(record['links']), *wrong, sep='\n')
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
