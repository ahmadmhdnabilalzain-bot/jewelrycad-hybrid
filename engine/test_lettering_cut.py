"""Run: uv run python test_lettering_cut.py (from engine/). The cut-out name plate. Flat outline checks on nine
Arabic names (no solid): dots, false joins, rings, rail, saw and file. Built solids, read back, for three of them and
for Latin names (nothing added that reads as a stroke)."""
import functools
import math
import tempfile
import types
from pathlib import Path

import manifold3d as m3d
import numpy as np
from scipy import ndimage as ndi

import lettering as L
import surface_detail as SD
from test_lettering import SARA, check, from_stl

NAMES = ("محمد", "زينب", "خديجة", "يوسف", "زكرياء", "فاطمة")
NOT_IT = {"محمد": "محمر", "زينب": "زينت", "خديجة": "حديجة", "يوسف": "يوسق", "زكرياء": "زكريا", "فاطمة": "فاطمه"}
SOLIDS = ("زينب", "خديجة", "زكرياء")     # dots below and above, a tail-less hamza, letters that never join on the left


def assert_seated(p):
    """Every dot and accent hangs on its own letter: each joined piece is one patch of metal, any added bar between
    letters runs level, and no eye sits on a letter."""
    for text, mask in p.strokes.pieces:
        assert ndi.label(mask, np.ones((3, 3)))[1] == 1, (p.text, text, "a dot stands apart")
    assert all(angle <= L.SLANT for length, angle in p.strokes.bars if length > L.TOUCH), (p.text, p.strokes.bars)
    letters = p.strokes.letters     # no spike: nothing reaches far past where a round of the stroke's width fits
    round_end = ndi.binary_opening(letters, SD._disk(int(0.5 * p.style.stroke / L.PITCH)))
    out = ndi.distance_transform_edt(~round_end)[letters & ~round_end] * L.PITCH
    assert not out.size or out.max() <= 0.5 * p.style.stroke + 2 * L.PITCH, (p.text, "a spike", float(out.max()))
    U, V = p.strokes.grid.centres()
    outer = L.EYE_HOLE_R + L.EYE_WALL
    for u, v in p.strokes.bails:     # a loop stands off the letters, never on a dot or an open eye
        r = np.hypot(U - u, V - v)
        assert r[p.strokes.letters].min() >= outer + L.NECK - 0.15, (p.text, "loop on a letter", r[p.strokes.letters].min())
        assert not p.strokes.marks.any() or r[p.strokes.marks].min() > outer, (p.text, "a loop touches a dot")
        eyes = ndi.binary_fill_holes(p.strokes.letters) & ~p.strokes.letters
        assert not eyes.any() or r[eyes].min() > outer, (p.text, "a loop covers an eye")


def assert_sawn(p):
    """A goldsmith's outline on the plate as built: no opening under the least, no inside corner a file cannot work."""
    metal = p.strokes.letters | p.strokes.joints
    lab, n = ndi.label(ndi.binary_fill_holes(metal) & ~metal)
    inside = ndi.distance_transform_edt(lab > 0)
    for k in range(1, n + 1):
        width = 2 * inside[lab == k].max() * L.PITCH
        assert width >= L.GAUGES["cut_out"].eye - L.PITCH, (p.text, "an opening", round(float(width), 2))
    for k, (_, piece) in enumerate(p.strokes.pieces):     # a dot is never welded to a neighbouring letter
        dots = piece & p.strokes.marks
        others = np.logical_or.reduce([m for j, (_, m) in enumerate(p.strokes.pieces) if j != k]
                                      or [np.zeros_like(piece)]) & ~piece
        if dots.any() and others.any():
            gap = ndi.distance_transform_edt(~dots)[others].min() * L.PITCH
            assert gap > 2 * L.NOTCH, (p.text, "a dot and the next letter", round(float(gap), 2))
    if p.text == "زكرياء":
        assert n == 2, (p.text, "only the two bail holes: the hamza's mouth and the letters stay open", int(n))
    r = round(L.NOTCH / L.PITCH) - 1
    left = ndi.binary_closing(np.pad(metal, r + 2), SD._disk(r))[r + 2:-r - 2, r + 2:-r - 2] & ~metal
    bits, n = ndi.label(left)
    worst = max(ndi.sum(left, bits, range(1, n + 1)), default=0) * L.PITCH ** 2
    assert worst <= 0.02, (p.text, "an inside corner under the radius", round(float(worst), 3))


DOTS = dict.fromkeys("بجخذزضظغفن", 1) | dict.fromkeys("تقية", 2) | dict.fromkeys("ثش", 3)    # dots a letter has


THREE_DOTS = ("شادي", "عثمان", "منتشا")


@functools.cache
def built(name):
    """What name_plate holds its checks on, without the solid: the word, its style and its finished strokes."""
    style = L._style("cut_out", "naskh", 8.0, None)
    return types.SimpleNamespace(text=name, style=style, strokes=L._with_bails(L.set_strokes(name, style)))


def plates():
    """Every name of NAMES and THREE_DOTS cut out in naskh, with its strokes."""
    return [(name, built(name).strokes) for name in NAMES + THREE_DOTS]


def test_dots_are_separate_bodies(tmp=None):
    """Each joined piece shows as many dots as its letters have, each whole, at least the floor across, with air round
    it and on its own short neck."""
    for name, s in plates():
        strokes = ndi.binary_opening(s.bodies, SD._disk(int(0.34 / L.PITCH)))     # without the rounded foot of a neck
        necks, n = ndi.label(s.marks & ~ndi.binary_opening(s.marks, SD._disk(int(0.34 / L.PITCH))), np.ones((3, 3)))
        for rows, cols in ndi.find_objects(necks):
            reach = math.hypot(rows.stop - rows.start, cols.stop - cols.start) * L.PITCH
            assert reach <= 3.2, (name, "a neck that runs across the writing", round(reach, 1))
        for text, piece in s.pieces:
            want = sum(DOTS.get(c, 0) for c in text)
            # a round wider than the neck leaves the diamonds
            lab, n = ndi.label(ndi.binary_opening(piece & s.marks, SD._disk(int(0.34 / L.PITCH))))
            assert n == want, (name, text, "dots", int(n), want)
            for k in range(1, n + 1):
                dot = lab == k
                assert 2 * ndi.distance_transform_edt(dot).max() * L.PITCH >= 0.6, (name, text, "a dot under the floor")
                assert (s.marks & ~dot & ndi.binary_dilation(dot, iterations=2)).any(), (name, text, "a dot has no neck")
                away = ndi.distance_transform_edt(~dot) * L.PITCH
                assert away[strokes].min() >= L.NECK - 0.2, (name, text, "a dot on a stroke", float(away[strokes].min()))
                rest = (lab > 0) & ~dot
                assert not rest.any() or away[rest].min() >= L.GAUGES["cut_out"].eye - L.PITCH, (name, text, "dots run together", float(away[rest].min()))


def test_no_false_joins(tmp=None):
    """A letter that does not join on its left stays apart from the next one: what holds the plate together runs under
    all the writing and nowhere else."""
    for name, s in plates():
        _, V = s.grid.centres()
        writing = V >= V[s.letters].min() - 0.1
        lab, _ = ndi.label((s.letters | s.joints) & writing, np.ones((3, 3)))
        for k, (text, piece) in enumerate(s.pieces):
            for other, mask in s.pieces[k + 1:]:
                assert not set(lab[piece & writing]) & set(lab[mask & writing]), (name, "joined", text, other)
                gap = ndi.distance_transform_edt(~piece)[mask].min() * L.PITCH
                assert gap >= L.GAUGES["cut_out"].eye, (name, "no gap", text, other, float(gap))


def test_rings_stand_off(tmp=None):
    for name, s in plates():
        U, V = s.grid.centres()
        for u, v in s.bails:
            away = np.hypot(U - u, V - v)[s.letters].min() - (L.EYE_HOLE_R + L.EYE_WALL)
            assert away >= L.NECK - 0.15, (name, "a ring on a letter", float(away))


def rail_of(s):
    """The long level runs of what holds the plate, clear of the two rings: the rail, not the short upright necks."""
    U, V = s.grid.centres()
    rings = np.logical_or.reduce([np.hypot(U - u, V - v) <= L.EYE_HOLE_R + L.EYE_WALL + L.NECK + L.JOINT for u, v in s.bails])
    return ndi.binary_opening(s.joints & ~rings, np.ones((1, round(3.0 / L.PITCH))))


def rail_air(s, rail):
    """The least distance (mm) from the rail to a dot or a letter's ink."""
    return float(ndi.distance_transform_edt(~rail)[s.letters].min()) * L.PITCH


def test_rail_keeps_off_dots_and_tails():
    """A rail that swallows a dot or a tail changes the letter."""
    railed = 0
    for name, s in plates():
        rail = rail_of(s)
        if rail.any():
            railed += 1
            assert rail_air(s, rail) >= L.NECK - 0.2, (name, "the rail touches the writing", rail_air(s, rail))
    assert railed >= 5, ("names that need a rail", railed)
    s = dict(plates())["زينب"]                  # planted: the rail run through the dot under the ba
    rows = np.flatnonzero(rail_of(s).any(1))
    dot_row = int(np.flatnonzero(s.marks.any(1))[0]) + round(0.3 / L.PITCH)
    planted = np.roll(rail_of(s), dot_row - int(rows.mean()), axis=0)
    planted |= planted.any(1)[:, None]
    assert rail_air(s, planted) < L.NECK - 0.2, "a rail through a dot was not seen"


def added_strokes(mesh, p):
    """The patches of the finished outline that the font's letters do not have and that run slanted or long: what is
    added may only be upright (narrow) or level (low). Bail eyes are fittings, not strokes. → [(wide, high)] in mm"""
    grid, w = L._surface(mesh, p.chart, 0.04)
    font = ndi.binary_dilation(L._on(grid, p.strokes.grid, p.strokes.letters), SD._disk(3))
    U, V = grid.centres()
    for u, v in p.strokes.bails:
        font |= np.hypot(U - u, V - v) <= L.EYE_HOLE_R + L.EYE_WALL + 2 * L.EYE_WALL
    added = np.isfinite(w) & ~font
    level = ndi.binary_opening(added, np.ones((1, round(3.0 / 0.04))))      # a rail: a long run no taller than a bar
    thick = ndi.binary_opening(level, np.ones((int(2.2 * L.JOINT / 0.04) + 1, 1)))
    lab, _ = ndi.label(added & ~(level & ~thick))
    sizes = [((s[1].stop - s[1].start) * 0.04, (s[0].stop - s[0].start) * 0.04) for s in ndi.find_objects(lab)]
    return [(round(a, 1), round(b, 1)) for a, b in sizes if min(a, b) > 2.2 * L.JOINT]


def test_added_strokes(tmp):
    """Latin name plates too add nothing that reads as a stroke, and a slanted bridge is seen."""
    for name in ("Sara", "José", "Zoë", "Fatima", "1989", f"Sara {SARA}"):
        p = L.name_plate(name)
        assert not added_strokes(from_stl(p.solid, tmp), p), name
        assert_seated(p)
    z = L.name_plate("زكرياء").strokes
    assert not z.bars, ("no bar between letters that do not join", z.bars)
    p = L.name_plate("Sara")
    u0, (u1, v1) = p.strokes.grid.lo[0], p.strokes.grid.lo + np.array(p.strokes.grid.shape[::-1]) * L.PITCH
    bridge = m3d.Manifold.cube((8, p.top, 0.8), True).rotate((0, 45, 0)).translate(((u0 + u1) / 2, -p.top / 2, v1 - 1))
    assert added_strokes(from_stl(p.solid + bridge, tmp), p), "a slanted bridge was not seen"


def test_solids(tmp):
    """Three names built, written to STL, read back as their own word and not as its neighbour."""
    for name in SOLIDS:
        p = L.name_plate(name, font="naskh")
        mesh, _ = check(p, (NOT_IT[name],), tmp)
        assert not added_strokes(mesh, p), (name, added_strokes(mesh, p))
        print(f"solid {name}: ok")


def test_outlines():
    for name, s in plates():
        if name in NAMES:
            p = built(name)
            assert_seated(p)
            assert_sawn(p)


if __name__ == "__main__":
    test_dots_are_separate_bodies()
    test_no_false_joins()
    test_rings_stand_off()
    test_rail_keeps_off_dots_and_tails()
    test_outlines()
    with tempfile.TemporaryDirectory() as d:
        test_solids(Path(d))
        test_added_strokes(Path(d))
    print("test_lettering_cut: OK")
