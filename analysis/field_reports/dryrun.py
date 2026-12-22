"""Dry run of the factory field-report loop (issue #133) on 3 synthetic reports; writes results.json here.

1. porosity on a solid sculpted figure: three solid lobes (head, body, tail) joined by thin necks, as a pendant;
2. a broken prong: a 4-claw ring with one Ø0.38 claw;
3. size wrong: a ring delivered 0.03 mm over its ordered ID (inside the ±0.05 gate).

usage: uv run python analysis/field_reports/dryrun.py
"""
import json
import sys
import tempfile
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'engine'))
import field_report as FR  # noqa: E402
import shank  # noqa: E402


def tm(man):
    mg = man.to_mesh()
    return trimesh.Trimesh(mg.vert_properties[:, :3], mg.tri_verts)


def ring(thin=0.9, r_in=8.6, wall=1.8, h=3.0):
    band = (m3d.Manifold.cylinder(h, r_in + wall, r_in + wall, 128) -
            m3d.Manifold.cylinder(h + 2, r_in, r_in, 128).translate((0, 0, -1))).translate((0, 0, -h / 2))
    out = band.rotate((90, 0, 0)) + m3d.Manifold.cylinder(1.6, 2.6, 2.6, 64).translate((0, 0, r_in + wall - 0.3))
    for k in range(4):
        a = np.pi / 4 + k * np.pi / 2
        d = thin if k == 0 else 0.9
        out = out + m3d.Manifold.cylinder(2.2, d / 2, d / 2, 24).translate(
            (2.3 * np.cos(a), 2.3 * np.sin(a), r_in + wall + 1.0))
    return tm(out)


def figure():
    """A solid sculpted figure (no hollowing): head Ø7, body 10 × 7 × 6, tail Ø4, each a separate thick mass,
    joined by Ø1.2 necks, plus a Ø1.0 bail loop."""
    lobe = lambda r, c, s=(1, 1, 1): m3d.Manifold.sphere(r, 64).scale(s).translate(c)  # noqa: E731
    neck = lambda a, b: m3d.Manifold.cylinder(np.linalg.norm(np.subtract(b, a)), 0.6, 0.6, 24)  # noqa: E731
    parts = [lobe(3.5, (0, 0, 0)), lobe(1.0, (0, 0, 0), (5, 3.5, 3)).translate((0, -9.5, 0)), lobe(2.0, (0, -18, 0))]
    for y0, y1 in ((-3.0, -6.6), (-12.4, -16.4)):
        parts.append(neck((0, y0, 0), (0, y1, 0)).rotate((90, 0, 0)).translate((0, y0, 0)))
    bail = (m3d.Manifold.cylinder(1.0, 2.0, 2.0, 48) - m3d.Manifold.cylinder(1.2, 1.0, 1.0, 48).translate((0, 0, -0.1)))
    parts.append(bail.rotate((0, 90, 0)).translate((-0.5, 4.8, 0)))
    out = parts[0]
    for p in parts[1:]:
        out = out + p
    return tm(out)


def job(tmp, mesh, name, target=None):
    d = Path(tmp) / name
    d.mkdir()
    mesh.export(d / 'design_metal.stl')
    order = {'karat': 18} | ({'target_id_mm': target} if target is not None else {})
    (d / 'job_report.json').write_text(json.dumps({'status': 'delivered', 'order': order,
                                                   'output': {'files': {'stl': 'design_metal.stl'}}}))
    return d


def main():
    reports = FR.proven_reports()
    out = {}
    with tempfile.TemporaryDirectory() as tmp:
        suite = Path(tmp) / 'suite'
        fig = figure()
        thin, fine = ring(0.38), ring(0.9)
        cases = [
            ('porosity', {'report_id': 'dryrun-porosity', 'category': 'porosity', 'karat': '22k', 'piece': 'pendant',
                          'text': 'gas holes in the body of the figure'}, job(tmp, fig, 'porosity')),
            ('broken_prong', {'report_id': 'dryrun-prong', 'category': 'broken_prong', 'karat': '18k', 'part': 'prong',
                              'text': 'one claw snapped while setting'}, job(tmp, thin, 'prong', float(shank.measure_id(thin)))),
            ('size_wrong', {'report_id': 'dryrun-size', 'category': 'size_wrong', 'karat': '21k',
                            'text': 'came out half a size small'}, job(tmp, fine, 'size', float(shank.measure_id(fine)) - 0.03)),
        ]
        for name, rep, d in cases:
            res = FR.run(FR.validate(rep), d, suite=suite, reports=reports)
            out[name] = {k: res[k] for k in ('category_label', 'kind', 'castability', 'checks_for_category', 'measured',
                                             'caught', 'candidate', 'expect', 'regression_item', 'seconds')}
            out[name]['verify'] = {k: {'status': v['status'], 'reason': v['reason']} for k, v in res['verify'].items()}
            out[name]['comment'] = FR.comment_md(res)
            print(out[name]['comment'])
    (HERE / 'results.json').write_text(json.dumps(out, indent=1, default=FR._plain))


if __name__ == '__main__':
    main()
