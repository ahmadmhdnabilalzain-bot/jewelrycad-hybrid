"""The whole kada with the new heads: hollowed, clasped, hinged and signed off by the piece's own build, no limit changed.

    .venv/bin/python analysis/opus_sculptor/finished.py out/          # about 17 minutes, 7 GB; writes out/standard/, out/lightweight/
                                                                      # and the two sign-offs
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import manifold3d as m3d
import numpy as np
import trimesh
from scipy.spatial import cKDTree
from shapely import STRtree
from shapely.affinity import translate

import whole
from bench import clay, locks, versions

old = whole.old


def head_walls(metal: trimesh.Trimesh, head: trimesh.Trimesh) -> list[tuple[float, float, float, float]]:
    """(share of the head's axis, least, 1st percentile, median) mm from the left head's inner skin to its chased skin. The
    first and last tenth are the cuts for the hoop and the clasp: there the cut faces are counted too, not walls.
    A wall under .45 mm is taken for the skin itself and NOT seen: look at the neck and the ends with a section as well."""
    lo, hi = head.bounds
    at = metal.triangles_center
    at = at[((at > lo - .1) & (at < hi + .1)).all(1)]
    far, _ = cKDTree(head.triangles_center).query(at, workers=-1)
    inner, wall = at[far > .45], far[far > .45]
    share = cKDTree(old._axis_at(np.linspace(0, 1, 400))[0]).query(inner)[1] / 400
    tenths = [(t / 10, wall[(share >= t / 10) & (share < t / 10 + .1)]) for t in range(10)]
    return [(t, w.min(), np.percentile(w, 1), np.median(w)) for t, w in tenths if len(w)]


LIGHT_HEAD = .76               # mm: the lighter head's wall; at .70 it read .48 under the trench beside the eye
HEAD_LEFT = .85                # mm: the standard heads' least wall; it was .75. Both grow inwards: the outside does not move
BAR = .48                      # mm between two openings of the hoop on its skin; the narrowest were .35 and read .52 to .58 as a wall


def with_bars(lattice):
    """The hoop's openings with only the ones that crowd a neighbour sawn a little smaller; the pattern stays."""
    def wider(s0, s1, solid):
        cells = lattice(s0, s1, solid)
        turn = 2 * np.pi * old.TUBE_R
        there = [translate(form, x, y) for x, y, form in cells]
        every = there + [translate(p, 0, side * turn) for side in (-1, 1) for p in there]
        tree, out, changed = STRtree(every), [], 0
        for i, (x, y, form) in enumerate(cells):
            near = min((there[i].distance(every[j]) for j in tree.query(there[i].buffer(BAR)) if j != i), default=BAR)
            if near < BAR:
                form, changed = form.buffer(-(BAR - near) / 2, quad_segs=old.ARC), changed + 1
            if form.geom_type != 'Polygon' or form.is_empty:
                raise ValueError(f'the opening at {x:.1f}, {y:.1f} mm of the hoop falls apart when its bars are widened')
            out.append((x, y, form))
        print(f'hoop: {changed} of {len(cells)} openings sawn smaller', flush=True)
        return out
    return wider


def with_full_root(clasp_knuckles):
    """The left knuckle's root made higher where it stands in the hollow, until it is one with the wall over it: its corner
    left a wedge of .1 mm there, too narrow for the investment and for a printer."""
    def fuller():
        left, *others = clasp_knuckles()
        x, y = old.on_plane(old.CLASP_AT)
        clear = old.CLASP_R + old.APART_CLASP + .05                    # the other head's knuckles turn inside this
        block = m3d.Manifold.cube([3.1 - clear, 2.4, 2 * ROOT_UP]).translate([x - 3.1, y - .6, -ROOT_UP])
        return left + block, *others
    return fuller


ROOT_UP = 2.7                  # mm over the middle plane: the hollow's roof lies at 2.55 there, the skin over 2.8


def main(out: str) -> int:
    head = whole.head(old.STEP)
    skin, report = locks.finish(head)                                  # refuses a skin with saw teeth
    print('locks.finish', report, flush=True)
    plain_finish = clay.finish
    old.head_clay = lambda: head                                       # everything else of the piece stays as it was signed
    # the piece's build finishes its head itself: it gets the mended skin for this head, and the plain finish for its hollow
    old.clay = SimpleNamespace(**vars(clay) | {'finish': lambda form, *more, **named: (skin, report) if form is head else plain_finish(form, *more, **named)})
    old.SKIN_LEFT = HEAD_LEFT
    old.lattice = with_bars(old.lattice)
    old.clasp_knuckles = with_full_root(old.clasp_knuckles)
    old.STANDARD = old.Walls(old.SKIN, HEAD_LEFT, old.WALL)
    light = old.Walls(LIGHT_HEAD, LIGHT_HEAD, old.LIGHT.hoop)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    pieces = {name: old.build(Path('view 1'), walls) for name, walls in (('standard', old.STANDARD), ('lightweight', light))}
    for name, piece in pieces.items():
        piece.metal.export(out / f'{name}.stl')
        print(name, 'watertight', piece.metal.is_watertight, piece.metal.extents.round(2), 'mm', flush=True)
        for row in head_walls(piece.metal, skin):
            print('head wall at share %.1f: least %.2f, 1st percentile %.2f, median %.2f mm' % row, flush=True)
    made = versions.two_versions(pieces['standard'], out, lighter=pieces['lightweight'])
    (out / 'sign_off.json').write_text(json.dumps(made, indent=1, default=str))
    for name in ('standard', 'lightweight'):
        if rep := made[name]:
            print(name, 'castable', rep['castable'], '| grams', rep['grams'], '| failing', rep['failing'], '| notes', rep['notes'])
    print('no lightweight version:' if made['lightweight_reason'] else '', made['lightweight_reason'])
    return 0 if made['standard']['castable'] else 1


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1]))
