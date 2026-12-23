"""Words in the piece's own metal: set by HarfBuzz at castable strokes, and read back from the finished solid.

    word = Words('Sara', 'engraved', height=3.0, chart=Flat(9.8), at=(0, 0))     # or 'raised'; chart: the metal's face
    metal = lay(metal, word)                    # refuses letters that cannot be cast, or metal too thin to hold them
    problems(metal, (word,), ordered='Sara')    # [] when the word stands on the metal and is the one ordered

Any script the fonts hold, joined Arabic included: never trace letters by hand. height: of a capital H. at: (s, v) mm
of the word's middle on the chart; the word runs along +s and stands upright along +v. font: a script, 'naskh' (Arabic
and a bold serif), 'kufic', 'ruqah', 'nastaliq', or 'script' (joined Latin). mirror=True: a seal. Declare the word in the piece so the checker reads it back. A word is straight on its
chart: letters along an arc of a flat face are not set here.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import manifold3d as m3d
import numpy as np
import shapely
import trimesh
from skimage import measure

import lettering
import seats
import surface_detail as SD
import text_shape
from cad import relief

from .trace import Finger, Flat

SKIN = 0.05             # mm under the chart from where metal must be solid: the face is read a hair below itself
DRAFT_MM = 0.08         # an engraved wall leans out this far from the floor to the face
OVER = 0.02             # mm the cutting solid stands above the face
OUTLINE_MM = 0.008      # the traced outline of an engraved letter keeps this close to its mask
MISSING_MM3 = 0.02      # less than this of the metal under the letters may be absent (grid error)


@dataclass(frozen=True)
class Words:
    text: str
    mode: str                       # 'raised' | 'engraved'
    height: float
    chart: Flat | Finger
    at: tuple = (0.0, 0.0)
    font: str = 'naskh'
    mirror: bool = False            # a seal: it reads in the wax. Only when the order asks (Order.seal)


def _set(words: Words) -> lettering.LetteredPiece:
    """The word as lettering's piece on this chart, without a solid of its own."""
    if isinstance(words.chart, Flat):
        chart = relief.PlaneChart(origin=(0, 0, words.chart.z))
    elif isinstance(words.chart, Finger):
        chart = relief.BandChart(words.chart.r)
    else:
        raise ValueError(f'words "{words.text}": the chart must be trace.Flat or trace.Finger, the metal\'s own face')
    style = lettering._surface_style(words.mode, words.font, words.height, None)
    strokes = lettering.set_strokes(words.text, style)
    if words.mirror:
        strokes = lettering.mirrored(strokes)
    return lettering.LetteredPiece(None, strokes.text, style, lettering.moved(strokes, words.at), chart, 0.0,
                                   lettering.cut_depth(strokes, style), {}, tuple(words.at),
                                   words.mirror)


def lay(metal: trimesh.Trimesh, words: Words) -> trimesh.Trimesh:
    """The metal with the word raised from it or cut into it."""
    p = _set(words)
    d2 = lettering._distance(p.strokes.letters)

    def slab(w0, w1, edge=0.0):
        return lettering._slab(p.chart, p.strokes.grid, d2, w0, w1, edge)
    solid = seats.trimesh_to_manifold(metal)
    raised = words.mode == 'raised'
    deep = lettering.EMBED if raised else p.depth + SD.RULES['metal_under_min']
    missing = (slab(-deep, -SKIN) - solid).volume()
    if missing > MISSING_MM3:
        raise ValueError(f'words "{p.text}": {missing:.2f} mm3 of the metal is missing under the letters; the chart '
                         f'must be on the metal\'s face, with {deep:.2f} mm of metal under it')
    if raised:
        out = solid + slab(-lettering.EMBED, p.depth, 0.1)
    elif isinstance(words.chart, Flat):                 # a flat face: exact walls, as a graver leaves them
        out = solid - _prism(p.strokes.grid, d2, p.depth, words.chart.z)
    else:
        out = solid - slab(-p.depth, 0.5, 0.1)
    before, after = len(solid.decompose()), len(out.decompose())
    if after != before:
        raise ValueError(f'words "{p.text}": {after} bodies where there were {before}; a letter stands clear of the metal')
    return seats.manifold_to_trimesh(out)


def _prism(grid, distance: np.ndarray, depth: float, z: float) -> m3d.Manifold:
    """The letters' outline, traced to a fraction of a cell, cut `depth` into the face at z with sloped walls, as a
    graver leaves them. A voxel cut's facets read as a coarse surface at the sign-off; upright walls cannot be seen from
    the front."""
    loops = measure.find_contours(np.pad(distance, 1, constant_values=distance[0, 0]), 0.0)
    loops = [shapely.LineString(grid.lo + (c - 0.5) * lettering.PITCH).simplify(OUTLINE_MM) for c in loops]
    outline = m3d.CrossSection([np.asarray(c.coords)[:-1] for c in loops], m3d.FillRule.EvenOdd)
    flare = DRAFT_MM * np.array([[math.cos(t), math.sin(t)] for t in np.linspace(0, 2 * math.pi, 8, endpoint=False)])
    top = depth + OVER
    walls = []
    for loop in outline.to_polygons():                  # a convex wedge along each stretch of outline: it cannot fold
        for a, b in zip(loop, np.roll(loop, -1, 0)):
            foot, head = np.array([a, b]), np.vstack([a + flare, b + flare])
            walls.append(m3d.Manifold.hull_points(np.vstack([np.c_[foot, np.zeros(2)], np.c_[head, np.full(len(head), top)]])))
    cut = m3d.Manifold.batch_boolean([outline.extrude(top), *walls], m3d.OpType.Add)
    return cut.translate([0, 0, z - depth])


def read(metal: trimesh.Trimesh, words: Words) -> dict:
    """lettering.read_back of this word on the finished metal."""
    return lettering.read_back(metal, _set(words))


def problems(metal: trimesh.Trimesh, words: tuple, ordered: str | None = None, seal: bool = False) -> list[str]:
    """What stops the sign-off: a declared word that is not on the metal, or an ordered one that is not declared."""
    out = []
    for w in words:
        if w.mirror != seal:
            out.append(f'lettering: "{w.text}" is cut {"mirrored" if w.mirror else "not mirrored"}; the order '
                       f'{"asks" if seal else "does not ask"} for a seal')
        seen = read(metal, w)
        if not seen['ok']:
            out.append(f'lettering: "{seen["text"]}" does not read back from the finished metal '
                       f'(overlap {seen["whole"]["iou"]:.2f})')
    if ordered:
        want = text_shape.normal(ordered).strip()
        if want not in [text_shape.normal(w.text).strip() for w in words]:
            out.append(f'lettering: the order asks for "{want}"; the piece declares '
                       f'{[w.text for w in words] or "no word"}')
    return out


def remarks(words: tuple) -> list[str]:
    """The spec sheet's lines about the words."""
    return [f'"{w.text}" reads mirrored, for wax' for w in words if w.mirror]
