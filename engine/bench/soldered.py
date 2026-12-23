"""Wire, twisted wire and grain lines laid ON a curved skin and cast with it: filigree and borders on a tube or bombé.

    skin = skin.tube(bore_r=30, section_r=4)                       # bench.skin; a line traced on clay works too
    edge = lay(skin.line([(-10, 2.6), (10, 2.6)]), 0.8, 'twist', run_out_mm=1.5)
    beads = lay(skin.line([(-10, 1.7), (10, 1.7)]), 0.6, 'grain')
    curl = lay(skin.line([(-3, -1), (-1, .5), (0, -.3)]), 0.4)     # 'plain' is the default
    metal = join(skin.section(-12, 12), [edge, beads, curl])       # one body, or an error that says what is loose

`wire_mm` is the thickness: the round wire, the twisted pair over all, or one grain. `sink` is the share of it that lies
under the skin, so the line stands (1 - sink) x wire_mm high and casts as one with the body. The wire and the twist are
`lattice.wire` and `lattice.rope`, their 12-sided strands rounded to facets under 0.1 mm, the grain spacing is
`lattice.milgrain`. `cad.ornaments.rope` is not used: it lofts an exact CadQuery solid for a Part and does not take
the skin's normals, while a line on a skin is united here as a mesh. A `Line` of either kind (skin or clay) will do.
"""
from __future__ import annotations

import math

import manifold3d as m3d
import numpy as np
from scipy.spatial import cKDTree

import lattice

from .clay import Line

KINDS = ('plain', 'twist', 'grain')
TWIST_STRAND = 0.55                   # lattice.rope: each strand's share of the rope's thickness
FLOOR_MM = {'plain': 0.25,            # CHECKLIST Metal: filigree (it is carried by the body all along)
            'twist': 0.46,            # its strands are then at that floor
            'grain': 0.4}             # cad.ornaments: a smaller bead is not modelled but struck by hand after casting
# Under the lower bound a line only kisses the skin and leaves a crevice that holds polishing paste (a twist touches it
# only every half turn, so it needs more); over the upper one more than half is gone and it reads as a flat welt.
SINK = {'plain': (0.2, 0.6), 'twist': (0.3, 0.6), 'grain': (0.2, 0.6)}
GRAIN_OVERLAP_MM = 0.05               # beads that only touch are a crack after casting (cad.ornaments does the same)
SHARP_DEG = 50                        # over a 12-gon's 30 degrees between faces
FACET_MM = 0.09                       # facet of wire and bead: under the printer's 0.1 mm detail edge
STEP_MM = 0.1                         # spacing of the plain wire's points: the line's 0.04 mm only costs time
TOUCH_SHARE = 0.05                    # of a line's volume in the body: less, and it floats over most of its length
BURIED_SHARE = 0.9
PINHOLE_MM3 = 0.005                   # a hollow or crumb under this (a 0.2 mm ball) is where surfaces nearly met: dropped


def _walk(points: np.ndarray) -> np.ndarray:
    return np.r_[0, np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))]


def _resample(points: np.ndarray, at: np.ndarray, to: np.ndarray) -> np.ndarray:
    return np.stack([np.interp(to, at, points[:, k]) for k in range(3)], 1)


def lay(line: Line, wire_mm: float, kind: str = 'plain', sink: float = 0.35, run_out_mm: float = 0.0) -> m3d.Manifold:
    """The line as metal. run_out_mm: an open wire's or twist's ends dive under the skin over this length, so they end
    in the body and not as a stub that catches."""
    if kind not in KINDS:
        raise ValueError(f'kind {kind!r}: one of {KINDS}')
    if wire_mm < FLOOR_MM[kind] - 1e-9:
        raise ValueError(f'{kind} of {wire_mm} mm is under its casting floor of {FLOOR_MM[kind]} mm')
    lo, hi = SINK[kind]
    if not lo <= sink <= hi:
        raise ValueError(f'sink {sink}: a {kind} line takes {lo} to {hi}. Less and it floats on the skin, more and it '
                         'vanishes into it')
    points, normals = np.array(line.points, float), np.array(line.normals, float)
    closed = line.closed
    if closed and np.linalg.norm(points[0] - points[-1]) > 1e-6:
        points, normals = np.vstack([points, points[:1]]), np.vstack([normals, normals[:1]])
    length = float(_walk(points)[-1])
    if length < 2 * wire_mm:
        raise ValueError(f'the line is {length:.2f} mm long, too short for a {wire_mm} mm {kind}: give it at least twice '
                         'its thickness')
    if run_out_mm:
        if closed or kind == 'grain':
            raise ValueError('run_out_mm is for the open ends of a wire or a twist: a closed line and a grain line '
                             'have none')
        if not 0 < run_out_mm <= length / 2:
            raise ValueError(f'run_out_mm {run_out_mm}: between 0 and half the line ({length / 2:.2f} mm)')

    height = np.full(len(points), (0.5 - sink) * wire_mm)        # of the line's middle over the skin
    if run_out_mm:
        s = _walk(points)
        dive = np.clip(1 - np.minimum(s, length - s) / run_out_mm, 0, 1) ** 2
        height -= dive * (height + 0.5 * wire_mm)                # at the very end its top is level with the skin
    middle = points + normals * height[:, None]

    if kind == 'grain':
        return _grain(middle, normals, wire_mm, height[0])
    if kind == 'plain':
        return _plain(middle, wire_mm)
    return _twist(middle, normals, wire_mm, closed)


def _plain(middle: np.ndarray, d: float) -> m3d.Manifold:
    """lattice's wire is 12-sided: flats of a quarter of the thickness, which show as facets. Its faces are divided to
    FACET_MM and every point set at the true radius from the line."""
    s = _walk(middle)
    wire = lattice.wire(_resample(middle, s, np.linspace(0, s[-1], math.ceil(s[-1] / STEP_MM) + 1)), d)
    dense = _resample(middle, s, np.linspace(0, s[-1], math.ceil(s[-1] / 0.01) + 1))
    tree = cKDTree(dense)

    def onto_round(v: np.ndarray) -> np.ndarray:
        _, k = tree.query(v)
        out = v - dense[k]
        return dense[k] + out * (d / 2 / np.linalg.norm(out, axis=1))[:, None]

    return wire.refine_to_length(FACET_MM).warp_batch(onto_round)


def _grain(middle: np.ndarray, normals: np.ndarray, d: float, height: float) -> m3d.Manifold:
    length = float(_walk(middle)[-1])
    pitch = length / math.ceil(length / (d - GRAIN_OVERLAP_MM))        # even from end to end, a closed line too
    bead = m3d.Manifold.sphere(d / 2, max(16, 4 * math.ceil(math.pi * d / FACET_MM / 4)))
    beads = [bead.translate(c.tolist()) for c in lattice.milgrain(middle, d, pitch)]
    gap = height - math.sqrt(d * d - pitch * pitch) / 2        # under the neck between two beads, over the skin
    if gap > -0.02:                                            # a tunnel there holds paste: solder fills it
        beads.append(lattice.wire(_resample(middle - normals * height, _walk(middle),
                                            np.arange(pitch / 2, length - pitch / 4, STEP_MM)), 2 * (gap + 0.03)))
    return m3d.Manifold.batch_boolean(beads, m3d.OpType.Add)


def _twist(middle: np.ndarray, normals: np.ndarray, d: float, closed: bool) -> m3d.Manifold:
    turn = 3 * d
    if closed:
        length = _walk(middle)[-1]
        turn = length / max(1, round(length / turn))     # whole turns, so the strands meet themselves
        past = int(np.searchsorted(_walk(middle), 0.3)) + 1
        middle = np.vstack([middle, middle[1:past]])     # lattice.rope stops up to 0.1 mm short of the end
        normals = np.vstack([normals, normals[1:past]])
    rope = lattice.rope(middle, normals, d, twist=turn)
    # where the two strands lie side by side, the groove between them is over the skin and would be sealed in as a
    # hollow: solder fills it, hidden under the pair
    rope = rope.smooth_out(SHARP_DEG, 0).refine_to_length(FACET_MM)    # its 12-sided strands rounded, the groove kept
    return rope + lattice.wire(middle - normals * 0.1 * d, 0.34 * d)


def join(body: m3d.Manifold, wires: list[m3d.Manifold]) -> m3d.Manifold:
    """The body with the laid lines on it, as one casting. Raises ValueError when a line floats, lies buried or the
    whole is not one body. A line that only partly leaves the body (runs off a section's cut end) is still one body and
    passes: end lines inside the section, and look."""
    for i, w in enumerate(wires):
        share = (w ^ body).volume() / w.volume()
        if share < TOUCH_SHARE:
            raise ValueError(f'line {i} at {_middle(w)} floats: {share:.0%} of it is in the body, so it would not join. '
                             'Was its line made on this skin, and does the section reach that far?')
        if share > BURIED_SHARE:
            raise ValueError(f'line {i} at {_middle(w)} vanishes: {share:.0%} of it is inside the body')
    out = m3d.Manifold.batch_boolean([body, *wires], m3d.OpType.Add)
    parts = out.decompose()
    solids = sorted((p for p in parts if p.volume() > PINHOLE_MM3), key=lambda p: -p.volume())    # less is mesh dust
    if len(solids) != 1:
        loose = ', '.join(f'{p.volume():.3f} mm3 at {_middle(p)}' for p in solids[1:4])
        raise ValueError(f'not one body: {len(solids) - 1} loose pieces ({loose}). Is the body itself one piece, and every '
                         'line on it?')
    worst = min(parts, key=lambda p: p.volume())
    if -worst.volume() > PINHOLE_MM3:
        raise ValueError(f'a sealed hollow of {-worst.volume():.3f} mm3 at {_middle(worst)}: lines cross or lie so close '
                         'that investment is trapped. Move them together or apart, or sink them deeper')
    return out if len(parts) == 1 else solids[0]             # without the crumbs and pinholes


def _middle(m: m3d.Manifold) -> list[float]:
    box = m.bounding_box()
    return [round((box[k] + box[k + 3]) / 2, 2) for k in range(3)]
