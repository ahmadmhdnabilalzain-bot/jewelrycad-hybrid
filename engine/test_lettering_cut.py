"""Run: uv run python test_lettering_cut.py (from engine/). The cut-out name plate. Arabic, flat checks on nine names (no
solid): true dots held from behind, no false joins, the hidden structure, level rings, saw and file; three of them
built and read back. Latin plates built: seated, nothing added that reads as a stroke."""
import functools
import math
import tempfile
import types
from dataclasses import replace
from pathlib import Path

import manifold3d as m3d
import numpy as np
from scipy import ndimage as ndi

import lettering as L
import surface_detail as SD
from test_lettering import SARA, check, from_stl, refused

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
ENDS = ("سلطان", "أنس", "لمى")    # ends that are low or deep: low first teeth, a final sin, a final alef maqsura


@functools.cache
def built(name):
    """What name_plate holds its checks on, without the solid: the word, its style and its finished strokes."""
    style = L._style("cut_out", "naskh", 8.0, None)
    return types.SimpleNamespace(text=name, style=style, strokes=L._with_bails(L.set_strokes(name, style)))


def plates():
    """Every name of NAMES and THREE_DOTS cut out in naskh, with its strokes."""
    return [(name, built(name).strokes) for name in NAMES + THREE_DOTS]


def dots_of(mask):
    """The dots of a mask one by one: a round wider than a crumb leaves the diamonds."""
    lab, n = ndi.label(ndi.binary_opening(mask, SD._disk(int(0.34 / L.PITCH))))
    return [lab == k for k in range(1, n + 1)]


def dots_held(s):
    """Every dot of the front is reached from behind by metal that runs on into a letter or the bar."""
    body, _ = ndi.label(s.back | s.bodies | (s.marks & s.back), np.ones((3, 3)))
    main = 1 + int(np.argmax(ndi.sum(s.bodies, body, range(1, body.max() + 1))))
    return all((dot & s.back).sum() * L.PITCH ** 2 > 0.1 and (body[dot] == main).any() for dot in dots_of(s.marks))


def test_dots_are_true_dots(tmp=None):
    """Each joined piece shows as many dots as its letters have, each whole, at least the floor across, with air round
    it in front and held from behind."""
    for name, s in plates():
        for text, piece in s.pieces:
            want = sum(DOTS.get(c, 0) for c in text)
            found = dots_of(piece & s.marks)
            assert len(found) == want, (name, text, "dots", len(found), want)
            for dot in found:
                assert 2 * ndi.distance_transform_edt(dot).max() * L.PITCH >= 0.6, (name, text, "a dot under the floor")
                away = ndi.distance_transform_edt(~dot) * L.PITCH
                assert away[s.bodies].min() >= L.NECK - 0.2, (name, text, "a dot on a stroke", float(away[s.bodies].min()))
                rest = s.marks & ~ndi.binary_dilation(dot, iterations=2)
                assert not rest.any() or away[rest].min() >= L.GAUGES["cut_out"].eye - L.PITCH, (name, text, "dots touch")
        assert dots_held(s), (name, "a dot hangs on nothing")
    s = dict(plates())["زينب"]          # planted: a dot with its neck filed off
    cut = replace(s, back=s.back & ~ndi.binary_dilation(dots_of(s.marks)[0], SD._disk(20)))
    assert not dots_held(cut), "a loose dot was not seen"


def test_hamza_is_whole_and_large():
    """On alif, waw and ya the hamza is one mark that reads at arm's length, held from behind; no crumbs beside it."""
    for name in ("أنس", "رؤى", "وئام"):
        s = built(name).strokes
        lab, _ = ndi.label(s.marks, np.ones((3, 3)))
        boxes = ndi.find_objects(lab)
        big = [k for k, (rows, _) in enumerate(boxes, 1) if (rows.stop - rows.start) * L.PITCH >= 3.0]
        dots = sum(DOTS.get(c, 0) for c in name)
        assert len(big) == 1 and len(boxes) == 1 + dots, (name, "marks", len(boxes), "large", len(big), "dots", dots)
        assert (s.back & (lab == big[0])).any(), (name, "the hamza is not held")
        assert not back_faults(s) and not ring_faults(s), (name, back_faults(s), ring_faults(s))


def dot_faults(s):
    """A letter's dots stand together, and what holds a dot touches no letter but its own piece's."""
    faults = []
    front = s.letters | s.joints
    runs, _ = ndi.label(s.back & ~front, np.ones((3, 3)))
    for text, piece in s.pieces:
        found = dots_of(piece & s.marks)
        for dot in found:
            away = ndi.distance_transform_edt(~dot) * L.PITCH
            near = [away[o].min() for o in found if o is not dot]
            if sum(DOTS.get(c, 0) for c in text) == len(found) > 1 and len(text) == 1 and min(near) > 0.55:
                faults.append(f"dots of {text} apart")
            for k in set(np.unique(runs[ndi.binary_dilation(dot, iterations=3)])) - {0}:
                touched = ndi.binary_dilation(runs == k, iterations=3) & s.bodies
                if (touched & ~piece).any():
                    faults.append(f"a dot of {text} hangs on another letter")
    return faults


def bar_faults(s):
    """Behind a gap: only narrow bars, and every one runs from metal to metal, no end stands out beside a letter."""
    front = s.letters | s.joints
    open_run = s.back & ~front
    runs, n = ndi.label(open_run, np.ones((3, 3)))
    faults = []
    for k in range(1, n + 1):
        run = runs == k
        if run.sum() * L.PITCH ** 2 < 0.05:
            continue
        _, ends = ndi.label(ndi.binary_dilation(run, iterations=3) & front, np.ones((3, 3)))
        if ends < 2:
            faults.append("an end stands out")
    rings = ndi.binary_dilation(s.joints, iterations=round(2.5 / L.PITCH))
    wide = 2 * ndi.distance_transform_edt(open_run & ~rings).max() * L.PITCH
    if wide > 1.1:       # one bar 0.65, or two that meet
        faults.append(f"a bar {wide:.2f} wide")
    return faults


def test_dots_and_bars_as_a_goldsmith_hangs_them():
    for name, s in [*plates(), *[(n, built(n).strokes) for n in ("ثريا", "ريم", "أروى")]]:
        assert not dot_faults(s) and not bar_faults(s), (name, dot_faults(s), bar_faults(s))
    s = built("محمد").strokes      # planted: a stub sticking out past the word
    row, col = np.argwhere(s.back)[np.argmax(np.argwhere(s.back)[:, 0])]
    stub = s.back.copy()
    stub[row:row + 60, col - 12:col + 12] = True
    assert "an end stands out" in bar_faults(replace(s, back=stub)), "a bar end in the air was not seen"


def test_hamza_hollow_is_clear():
    for name in ("أروى", "أنس"):
        s = built(name).strokes
        lab, _ = ndi.label(s.marks, np.ones((3, 3)))
        rows, cols = max(ndi.find_objects(lab), key=lambda b: b[0].stop - b[0].start)
        inner = slice(rows.start + 24, rows.stop - 8), slice(cols.start + 8, cols.stop - 8)
        assert not (s.back & ~s.marks)[inner].any(), (name, "a neck shows inside the hamza")


def test_no_false_joins(tmp=None):
    """In front, a letter that does not join on its left stays apart from the next one."""
    for name, s in plates():
        lab, _ = ndi.label(s.letters | s.joints, np.ones((3, 3)))
        for k, (text, piece) in enumerate(s.pieces):
            for other, mask in s.pieces[k + 1:]:
                assert not set(lab[piece]) - {0} & set(lab[mask]), (name, "joined", text, other)
                gap = ndi.distance_transform_edt(~piece)[mask].min() * L.PITCH
                assert gap >= L.GAUGES["cut_out"].eye, (name, "no gap", text, other, float(gap))


def back_faults(s):
    """What is wrong with the metal behind: seen in an open eye, thinner than a neck, outside the writing's height, or
    a long open run that would bend."""
    eyes = ndi.binary_fill_holes(s.bodies) & ~s.bodies
    faults = []
    if (s.back & eyes).sum() * L.PITCH ** 2 > 0.02:
        faults.append("seen in an eye")
    firm = ndi.binary_opening(s.back, SD._disk(int(0.5 * L.NECK_W / L.PITCH) - 2))
    if (s.back & ~ndi.binary_dilation(firm, SD._disk(4))).sum() * L.PITCH ** 2 > 0.05:
        faults.append("thinner than a neck")
    rows, front = np.flatnonzero(s.back.any(1)), np.flatnonzero((s.letters | s.joints).any(1))
    if rows[0] < front[0] or rows[-1] > front[-1]:
        faults.append("lower or higher than the letters")
    open_run, _ = ndi.label(s.back & ~(s.letters | s.joints))
    if any(math.hypot(a.stop - a.start, b.stop - b.start) * L.PITCH > L.BAR_REACH + 0.6
           for a, b in ndi.find_objects(open_run)):
        faults.append("a long open run")
    return faults


def test_back_is_hidden_and_firm():
    for name, s in plates():
        assert not back_faults(s), (name, back_faults(s))
    s = dict(plates())["محمد"]           # planted: a bar drawn straight across the letters and their eyes
    eyes = ndi.binary_fill_holes(s.bodies) & ~s.bodies
    across = s.back.copy()
    row = int(np.argwhere(eyes)[:, 0].mean())
    across[row - 20:row + 20, np.flatnonzero(s.bodies.any(0))] = True
    assert "seen in an eye" in back_faults(replace(s, back=across)), "a bar across an eye was not seen"


def ring_faults(s):
    """Two rings, level, above the middle of the metal, clear of the writing and held from behind."""
    (ul, vl), (ur, vr) = s.bails
    U, V = s.grid.centres()
    faults = []
    if abs(vl - vr) > 0.05:
        faults.append("not level")
    if min(vl, vr) < V[s.letters | s.joints | s.back].mean() + 0.3:
        faults.append("not above the middle")
    ink, clear = U[s.letters], L.EYE_HOLE_R + L.EYE_WALL + 0.5 - L.PITCH     # outside the word, clear by 0.5
    if ul > ink.min() - clear or ur < ink.max() + clear:
        faults.append("not outside the word")
    for u, v in s.bails:
        r = np.hypot(U - u, V - v)
        if r[s.letters].min() < L.EYE_HOLE_R + L.EYE_WALL:
            faults.append("on a letter or dot")
        if not (s.back & (r < L.EYE_HOLE_R + L.EYE_WALL) & s.joints).any():
            faults.append("not held")
    return faults


def test_rings_level():
    for name, s in [*plates(), *[(n, built(n).strokes) for n in ENDS]]:
        assert not ring_faults(s), (name, ring_faults(s))
    s = dict(plates())["زينب"]
    (ul, vl), right = s.bails
    assert "not level" in ring_faults(replace(s, bails=[(ul, vl - 0.5), right])), "a crooked pair was not seen"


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
    for name in ("Sara", "José", "Zoë", "Fatima", "1989"):
        p = L.name_plate(name)
        assert not added_strokes(from_stl(p.solid, tmp), p), name
        assert_seated(p)
    p = L.name_plate("Sara")
    u0, (u1, v1) = p.strokes.grid.lo[0], p.strokes.grid.lo + np.array(p.strokes.grid.shape[::-1]) * L.PITCH
    bridge = m3d.Manifold.cube((8, p.top, 0.8), True).rotate((0, 45, 0)).translate(((u0 + u1) / 2, -p.top / 2, v1 - 1))
    assert added_strokes(from_stl(p.solid + bridge, tmp), p), "a slanted bridge was not seen"


def test_solids(tmp):
    """Three names built, written to STL, read from the front as their own word and not as its neighbour; what holds
    them lies the set-back behind the front face."""
    for name in SOLIDS:
        p = L.name_plate(name, font="naskh")
        mesh, _ = check(p, (NOT_IT[name],), tmp)
        grid, w = L._surface(mesh, p.chart, 0.04)
        hidden = L._on(grid, p.strokes.grid, ndi.binary_erosion(p.strokes.back & ~(p.strokes.letters | p.strokes.joints),
                                                              SD._disk(6)))
        assert hidden.any() and w[hidden].max() <= p.top - L.SETBACK + 0.05, (name, "not set back", float(w[hidden].max()))
        assert abs(p.top - (L.BACK + L.SETBACK)) < 1e-9 and mesh.center_mass[2] < p.strokes.bails[0][1], name
        print(f"solid {name}: ok")
    refused("an Arabic plate too thin for two layers", lambda: L.name_plate(SARA, thickness=1.0), "1.00", "2.00", "1.10")


def test_outlines():
    for name, s in plates():
        if name in NAMES:
            assert_sawn(built(name))


if __name__ == "__main__":
    test_dots_are_true_dots()
    test_hamza_is_whole_and_large()
    test_hamza_hollow_is_clear()
    test_dots_and_bars_as_a_goldsmith_hangs_them()
    test_no_false_joins()
    test_back_is_hidden_and_firm()
    test_rings_level()
    test_outlines()
    with tempfile.TemporaryDirectory() as d:
        test_solids(Path(d))
        test_added_strokes(Path(d))
    print("test_lettering_cut: OK")
