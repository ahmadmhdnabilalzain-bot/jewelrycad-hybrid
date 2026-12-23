"""Self-check for engine/lettering.py and engine/text_shape.py: a name reads back from the finished STL (SURFACE-14).

1. Shaping: Arabic comes out joined and right to left, the same picture as the joined letter forms (Unicode
   presentation forms) typed by hand from left to right and drawn by PIL without any shaping; the letters unjoined, or
   in the wrong order, are a different picture. Mixed text keeps each part's direction. An unknown character raises.
2. Every piece (cut-out plate, raised and engraved on a plate and on a ring) is written as STL and loaded again: one
   closed body, strokes at the floor or wider, and the word reads back; other words do not.
3. Spoilt pieces are refused: a letter cut off, a dot cut off, Arabic unjoined, Arabic reversed.
4. The bail eyes are open and at one height above the centre of mass; every limit raises with its number.
5. The photo path (surface_detail.TextLayout → build_detail → read_text) sets and reads the same texts.
6. Six names read back in every Arabic script, at one alif height; a seal is the mirror image. A cut-out plate adds
   no stroke the font does not have; where it would have to, it is refused.
"""
import functools
import math
import sys
import tempfile
import time
from dataclasses import replace
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as ndi

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lettering as L  # noqa: E402
import surface_detail as SD  # noqa: E402
import text_shape as TS  # noqa: E402

SARA, NOUR = "سارة", "نور"
# the joined forms from left to right: teh marbuta, reh isolated, alef final, seen initial / reh, waw final, noon initial
FORMS = {SARA: "\ufe93\ufead\ufe8e\ufeb3", NOUR: "\ufead\ufeee\ufee7"}
ALONE = {SARA: "\ufe93\ufead\ufe8d\ufeb1", NOUR: "\ufead\ufeed\ufee5"}
WORDS = ("Sara", "sara", SARA, NOUR, "é", "1989")
# what each could be mistaken for: a letter missing, another letter, other capitals, no accent or dots
OTHERS = {"Sara": ("Sra", "Sora", "sara", "Sarah"), "sara": ("sar", "sora", "Sara"),
          SARA: ("سار", "ساره", "سازة", "شارة"), NOUR: ("نو", "بور", "نوز"), "é": ("e", "è", "É"),
          "1989": ("198", "1988", "1939")}


def refused(what, fn, *numbers):
    try:
        fn()
    except TS.LetteringError as e:
        assert all(str(n) in str(e) for n in numbers), (numbers, str(e))
        print("refused:", e)
        return
    raise AssertionError(f"{what} must raise")


# --- 1. shaping -----------------------------------------------------------------------------------------------

def drawn(chars):
    """The characters side by side as PIL draws them with no shaping: ink cropped to its box."""
    font = ImageFont.truetype(str(TS.FONT_DIR / "NotoNaskhArabic.ttf"), 200, layout_engine=ImageFont.Layout.BASIC)
    font.set_variation_by_axes([700])
    im = Image.new("L", (1400, 600), 0)
    ImageDraw.Draw(im).text((100, 100), chars, font=font, fill=255)
    return im.crop(im.getbbox())


def ours(text):
    cs = TS.shape(text).outline
    x0, y0, x1, y1 = cs.bounds()
    grid = SD.Grid([x0, y0], [x1, y1], (y1 - y0) / 200)
    return Image.fromarray(SD._raster([np.asarray(r) for r in cs.to_polygons()], grid)[::-1].astype(np.uint8) * 255)


def overlap(a, b):
    size = (400, 200)
    x, y = (np.asarray(im.resize(size)) > 127 for im in (a, b))
    return (x & y).sum() / (x | y).sum() * min(a.width / a.height, b.width / b.height) \
        / max(a.width / a.height, b.width / b.height)


def test_shaping():
    for word, forms in FORMS.items():
        good, apart, wrong_way = (overlap(ours(word), drawn(c)) for c in (forms, ALONE[word], forms[::-1]))
        print(f"{word}: overlap with the joined forms {good:.2f}, unjoined {apart:.2f}, reversed {wrong_way:.2f}")
        assert good > 0.9 and apart < 0.6 and wrong_way < 0.6
    mixed = [u for u, _ in TS.units(f"Sara {SARA} 12")]
    assert mixed == ["S", "a", "r", "a", " ", "1", "2", " ", "ة", "ر", "سا"], mixed
    assert [p.text for p in TS.shape(f"Sara {SARA}").pieces] == ["S", "a", "r", "a", "ة", "ر", "سا"]
    assert TS.shape("e\u0301").text == "é" and len(TS.shape("é").pieces) == 1
    refused("a character no font has", lambda: TS.shape("Sara 漢", "script"), "Pacifico-Regular.ttf", "漢", "U+6F22")
    refused("a photo word the engraving font lacks", lambda: SD.glyph("漢"), "DejaVu", "漢")
    refused("an empty text", lambda: TS.shape("  "))


# --- 2-4. finished pieces -------------------------------------------------------------------------------------

def from_stl(solid, tmp):
    f = tmp / "piece.stl"
    SD.seats.manifold_to_trimesh(solid).export(f)
    return trimesh.load(f)


def check(p, others, tmp):
    mesh = from_stl(p.solid, tmp)
    assert mesh.is_watertight and mesh.is_winding_consistent and mesh.body_count == 1, (p.text, mesh.body_count)
    rb = L.read_back(mesh, p)
    assert rb["ok"], rb
    assert rb["stroke_mm"]["p5"] >= p.style.stroke - 0.05, rb["stroke_mm"]      # measured on 0.04 cells
    for other in others:
        assert not L.read_back(mesh, p, other)["ok"], f"{p.text} was read as {other}"
    return mesh, rb


def test_pieces(tmp):
    makers = {"cut out": L.name_plate}
    for mode in ("raised", "engraved"):
        makers[f"{mode} plate"] = lambda t, mode=mode: L.lettered_plate(t, mode)
        makers[f"{mode} ring"] = lambda t, mode=mode: L.lettered_band(t, mode, id_mm=17.3)
    for kind, make in makers.items():
        for word in WORDS:
            t0 = time.monotonic()
            p = make(word)
            seconds = time.monotonic() - t0
            _, rb = check(p, OTHERS[word], tmp)
            print(f"{kind} {word}: {seconds:.1f} s, {p.report['size_mm']} mm, strokes {rb['stroke_mm']}, overlap "
                  f"{rb['whole']['iou']}, pieces {[q['iou'] for q in rb['pieces']]}")
    for word in (f"Sara {SARA}", "Zoë 1989"):
        check(L.name_plate(word), ("Sara", "Zoe 1989"), tmp)


def test_spoilt(tmp):
    """The finished solid itself is changed, then read as the word it should be."""
    def without(p, k, marks=False):
        """The piece with its k-th joined part (or that part's dots) cut off."""
        i, j = np.nonzero(p.strokes.pieces[k][1] & (~p.strokes.bodies if marks else True))
        (u0, v0), (u1, v1) = (p.strokes.grid.lo + np.array([c(j), c(i)]) * L.PITCH for c in (np.min, np.max))
        box = m3d.Manifold.cube((u1 - u0 + 0.1, 9, v1 - v0 + 0.1)).translate((u0 - 0.05, -9 + 0.5, v0 - 0.05))
        if p.style.mode == "raised":        # only what stands above the plate
            box = box.translate((0, -p.top - 0.5, 0))
        return p.solid - box
    raised, nour = L.lettered_plate("Sara", "raised"), L.lettered_plate(NOUR, "raised")
    plate = L.name_plate(SARA)
    cases = {"Sara, its r cut off": (raised, without(raised, 2)), "nour, its dot cut off": (nour, without(nour, 1, True)),
             "cut-out sara, its dots cut off": (plate, without(plate, 0, True)),
             "sara unjoined": (plate, L.name_plate("\u200c".join(SARA)).solid),
             "sara reversed": (plate, L.name_plate(SARA[::-1]).solid)}
    for what, (p, solid) in cases.items():
        rb = L.read_back(from_stl(solid, tmp), p)
        print(f"{what}: {rb['whole']}")
        assert not rb["ok"], what


def test_bails(tmp):
    for p in (L.name_plate("José"), L.name_plate(NOUR), L.lettered_plate("Mia", "engraved")):
        mesh = from_stl(p.solid, tmp)
        grid, w = L._surface(mesh, p.chart, 0.04)
        U, V = grid.centres()
        (ul, vl), (ur, vr) = p.report["bails"]
        for u, v in ((ul, vl), (ur, vr)):
            r = np.hypot(U - u, V - v)
            assert not np.isfinite(w[r < 0.85]).any(), (p.text, "the eye is not open")
            assert np.isfinite(w[(r > 0.95) & (r < 1.45)]).mean() > 0.999, (p.text, "the eye's wall has a gap")
        assert vl == vr and vl >= mesh.center_mass[2] - 0.05 and ul < U[np.isfinite(w)].mean() < ur, p.report


def test_limits():
    refused("letters too small", lambda: L.lettered_plate("Sara", "engraved", height=1.5), "1.50", "0.40")
    refused("a plate too thin to engrave", lambda: L.lettered_plate("Sara", "engraved", thickness=1.0), "0.90", "1.30")
    refused("a word too long for the ring", lambda: L.lettered_band("Alexandria Maria", "raised", id_mm=15, height=4.0),
            "long", "15.0")
    refused("letters taller than the ring", lambda: L.lettered_band("Sara", "raised", id_mm=17, height=6.0), "tall")
    refused("strokes under the floor", lambda: L.name_plate("Sara", stroke=0.3), "0.30", "0.60")
    refused("an unknown way", lambda: L.lettered_plate("Sara", "painted"), "painted")


# --- 5. the photo path ----------------------------------------------------------------------------------------

def test_face_text():
    slab = SD.seats.manifold_to_trimesh(m3d.Manifold.cube([16, 3, 12]).translate([-8, -1.5, -6]))
    face = SD.fit_face(slab, up=(0, 1, 0))
    grid = SD.Grid(face.lo, face.hi, 0.025)
    for word in (*WORDS, f"Sara {SARA}"):
        for mode in ("relief", "intaglio"):
            def built(text):
                lay = SD.TextLayout(text, "line", 0, 0, 0, 0, 2.2, stroke=SD.letter_stroke(2.2, text))
                setting, _ = SD.build_detail(slab, face, [{"kind": "lettering", "layout": lay, "mode": mode}],
                                             flatten_face=False)
                return lay, SD.measure(SD.apply(slab, [setting]), face, grid, 0.3, mode=mode)[1]
            lay, seen = built(word)
            got = SD.read_text(seen, grid, lay)
            assert got["ok"], (mode, got)
            if word in OTHERS:
                _, wrong = built(OTHERS[word][1])
                assert not SD.read_text(wrong, grid, lay)["ok"], (mode, word, OTHERS[word][1])
        print(f"photo path {word}: reads {got['read']}, {got['glyph_iou']}")


# --- 6. scripts and seals ------------------------------------------------------------------------------------

# six names: dots above and below, letters that never join on their left (ز ر و د ا), one of six letters
NAMES = ("محمد", "زينب", "خديجة", "يوسف", "زكرياء", "فاطمة")
NOT_IT = {"محمد": "محمر", "زينب": "زينت", "خديجة": "حديجة", "يوسف": "يوسق", "زكرياء": "زكريا", "فاطمة": "فاطمه"}
SCRIPTS = ("naskh", "kufic", "ruqah", "nastaliq")
PLATE = {"naskh": 4.0, "kufic": 4.0, "ruqah": 4.0, "nastaliq": 4.5}      # raised and engraved letter height
CUT_OUT = ("naskh",)                                                      # the scripts offered as a cut-out plate


def alif(script):
    y0, y1 = np.array(TS.shape("ا", script).outline.bounds())[[1, 3]]
    return y1 - y0


def test_scripts(tmp):
    for script in SCRIPTS:
        assert abs(alif(script) - alif("naskh")) < 0.02, (script, alif(script))       # one height for every script
        if script != "naskh":
            assert TS.shape(NAMES[0], script).outline.bounds() != TS.shape(NAMES[0]).outline.bounds(), script
        for name in NAMES:
            for mode in ("raised", "engraved"):
                check(L.lettered_plate(name, mode, font=script, height=PLATE[script]), (NOT_IT[name],), tmp)
            if script in CUT_OUT:
                p = L.name_plate(name, font=script)
                mesh, _ = check(p, (NOT_IT[name],), tmp)
                assert not added_strokes(mesh, p), (script, name, added_strokes(mesh, p))
                assert_seated(p)
                assert_sawn(p)
            else:
                refused(f"{script} {name} cut out", lambda name=name, script=script: L.name_plate(name, font=script),
                        script)
            print(f"{script} {name}: ok")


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
def plates():
    """Every name of NAMES and THREE_DOTS cut out in naskh, with its strokes."""
    return [(name, L.name_plate(name, font="naskh").strokes) for name in NAMES + THREE_DOTS]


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


def added_strokes(mesh, p):
    """The patches of the finished outline that the font's letters do not have and that run slanted or long: what is
    added may only be upright (narrow) or level (low). Bail eyes are fittings, not strokes. → [(wide, high)] in mm"""
    grid, w = L._surface(mesh, p.chart, 0.04)
    font = ndi.binary_dilation(L._on(grid, p.strokes.grid, p.strokes.letters), SD._disk(3))
    U, V = grid.centres()
    for u, v in p.strokes.bails:
        font |= np.hypot(U - u, V - v) <= L.EYE_HOLE_R + L.EYE_WALL + 2 * L.EYE_WALL
    lab, _ = ndi.label(np.isfinite(w) & ~font)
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


def test_least_height():
    refused("small nastaliq raised", lambda: L.lettered_plate(NAMES[0], "raised", font="nastaliq"), "4.00", "4.5")


def test_seal(tmp):
    """A seal is cut mirrored: the file reads the word only as a mirror image."""
    for script in ("naskh", "ruqah"):
        p = L.lettered_plate(NAMES[0], "engraved", font=script, height=PLATE[script], mirror=True)
        mesh, _ = check(p, (NOT_IT[NAMES[0]],), tmp)
        assert not L.read_back(mesh, replace(p, style=replace(p.style, mirror=False)))["ok"], "not mirrored"
        flipped = mesh.copy()
        flipped.apply_transform(np.diag([-1, 1, 1, 1]))
        assert L.read_back(flipped, replace(p, style=replace(p.style, mirror=False)))["ok"], "not its mirror image"
        print(f"seal in {script}: mirrored, reads back")


if __name__ == "__main__":
    test_shaping()
    with tempfile.TemporaryDirectory() as d:
        test_pieces(Path(d))
        test_spoilt(Path(d))
        test_bails(Path(d))
        test_scripts(Path(d))
        test_added_strokes(Path(d))
        test_seal(Path(d))
    test_dots_are_separate_bodies()
    test_no_false_joins()
    test_rings_stand_off()
    test_limits()
    test_least_height()
    test_face_text()
    print("test_lettering: OK")
