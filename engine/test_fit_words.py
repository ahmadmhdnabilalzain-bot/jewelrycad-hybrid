"""Self-check for surface_detail.fit_words: one cap height for the words on one face (offline, synthetic,
known answer; issue #76, coordinator item 2).

The flat signet table of test_surface_detail.py carries a two-line inscription, WINTER over FELL, both set at
cap 1.10 mm. Its "photo" is drawn independently of the engine (PIL's TrueType rasteriser, blur, noise and a
lighting gradient). FELL is FAINT, the way a word comes back after image-to-3D melts it: thinner strokes and
half the contrast (Stark's FELL fitted at 0.66 against ≈ 1.0 on the real piece). The engine must:

1. fit both words at one shared cap height within 0.12 mm of 1.10, whatever the faint word's free fit says;
2. engrave both; one watertight body;
3. read both words back glyph by glyph off the built mesh (the OCR round trip);
4. with two equally strong words, the shared cap stays at the true size (it never drags a good fit).
"""

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy import ndimage as ndi

sys.path.insert(0, str(Path(__file__).resolve().parent))
import judge as J  # noqa: E402
import surface_detail as SD  # noqa: E402
from test_surface_detail import S_PX, slab  # noqa: E402

CAP = 1.10
INK = 55  # a crisp cut word, as test_surface_detail draws it


def photo(mesh, lines, cap=CAP, seed=0):
    """Top view (column = S·x + 500, row = S·z + 500). lines: (text, z of the line centre in mm, ink grey,
    faint). A faint word is drawn with strokes thinned by a 5 px min filter as well as its own ink level."""
    from matplotlib.font_manager import FontProperties, findfont
    W = 1000
    pts, _ = J.sample_surface(mesh, 300_000, 0)
    col, row = S_PX * pts[:, 0] + W / 2, S_PX * pts[:, 2] + W / 2
    mask = np.zeros((W, W), bool)
    mask[np.clip(row.astype(int), 0, W - 1), np.clip(col.astype(int), 0, W - 1)] = True
    mask = ndi.binary_fill_holes(ndi.binary_closing(mask, iterations=3))
    yy, xx = np.mgrid[0:W, 0:W]
    metal = 150 + 40 * (xx / W) - 25 * (yy / W)  # lighting gradient
    img = Image.fromarray(np.where(mask, metal, 255).astype(np.uint8)).convert("L")
    path = findfont(FontProperties(family="DejaVu Serif", weight="bold"))
    b = ImageFont.truetype(path, 100).getbbox("H", anchor="ls")
    font = ImageFont.truetype(path, int(round(cap * S_PX * 100 / (b[3] - b[1]))))
    for text, zc, ink, faint in lines:
        lay = Image.new("L", (W, W), 0)
        ImageDraw.Draw(lay).text((W / 2, W / 2 + S_PX * (zc + cap / 2)), text, font=font, fill=255, anchor="ms")
        if faint:
            lay = lay.filter(ImageFilter.MinFilter(5))
        img.paste(Image.new("L", (W, W), ink), (0, 0), lay)
    img = img.filter(ImageFilter.GaussianBlur(1.2))
    g = np.asarray(img, float) / 255 + np.random.default_rng(seed).normal(0, 0.02, (W, W))
    return np.clip(g, 0, 1), mask


def setup(mesh, gray, pmask):
    pts, _ = J.sample_surface(mesh, 120_000, 1)
    face = SD.fit_face(mesh, up=(0, 1, 0))
    pose = SD.register(pts, pmask, facing=face.n)
    assert pose.iou >= 0.9, pose.iou
    grid = SD.Grid(face.lo, face.hi, 0.025)
    hm = SD.heightmap(mesh, face, grid)
    tex, valid, _ = SD.rectify(gray, pose, face, grid, hm, mesh_pts=pts)
    st = SD.strokes(SD.highpass(tex, valid, 0.6 / grid.pitch), valid, "dark", thr=1.0, pitch=grid.pitch)
    return face, grid, st


def split_lines(face, grid, st, lines):
    """Each line's strokes: the side of the strokes' minor axis its 3D z falls on (the reader's word box)."""
    U, V = grid.centres()
    P = np.stack([U[st], V[st]], 1)
    c = P.mean(0)
    minor = np.linalg.eigh(np.cov((P - c).T))[1][:, 0]
    side = (U - c[0]) * minor[0] + (V - c[1]) * minor[1] > 0
    words = []
    for text, zc, *_ in lines:
        for m in (st & side, st & ~side):
            z = face.to3d(U[m].mean(), V[m].mean())[2]
            if (z < 0) == (zc < 0):
                words.append({"text": text, "target": m, "kind": "line"})
    assert [w["text"] for w in words] == [t for t, *_ in lines], [w["text"] for w in words]
    return words


def round_trip(mesh, face, grid, lays):
    """Engrave the layouts, measure the built mesh and read every word back off it."""
    setting, rep = SD.build_detail(mesh, face, [{"kind": "lettering", "layout": la, "mode": "intaglio"} for la in lays])
    out = SD.apply(mesh, [setting])
    assert out.is_watertight and out.body_count == 1, (out.is_watertight, out.body_count)
    m, smask, _ = SD.measure(out, face, grid, 0.3)
    return [SD.read_text(smask, grid, la) for la in lays], m


def main():
    mesh = slab()
    lines = [("WINTER", -1.6, INK, False), ("FELL", 1.6, 110, True)]
    gray, pmask = photo(mesh, lines)
    face, grid, st = setup(mesh, gray, pmask)
    words = split_lines(face, grid, st, lines)
    free, rep0 = SD.fit_words(words, grid, shared=False)
    lays, rep = SD.fit_words(words, grid)
    print("free", rep0)
    print("shared", rep)
    assert rep0["shared_height"] is None
    assert len({la.height for la in lays}) == 1, [la.height for la in lays]
    assert abs(rep["shared_height"] - CAP) <= 0.12, rep
    assert abs(free[0].height - CAP) <= 0.12, rep0  # the strong word was already right on its own
    reads, m = round_trip(mesh, face, grid, lays)
    print("read back", reads, m["stroke"])
    assert all(r["ok"] for r in reads), reads

    # two strong words: the shared cap is the true size
    lines2 = [("WINTER", -1.6, INK, False), ("FELL", 1.6, INK, False)]
    gray2, pmask2 = photo(mesh, lines2, seed=1)
    face2, grid2, st2 = setup(mesh, gray2, pmask2)
    lays2, rep2 = SD.fit_words(split_lines(face2, grid2, st2, lines2), grid2)
    print("both strong", rep2)
    assert abs(rep2["shared_height"] - CAP) <= 0.12 and all(abs(h - CAP) <= 0.12 for h in rep2["free_heights"]), rep2
    print("ok")


if __name__ == "__main__":
    main()
