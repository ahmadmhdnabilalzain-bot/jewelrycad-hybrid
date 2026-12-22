"""Self-check for engine/surface_detail.py (offline, synthetic, known answer; issue #76 acceptance 1).

A flat signet table (16 × 12 mm, 3 mm plate) with a lug that makes its outline asymmetric. Its "photo" is a
top view drawn independently of the engine (PIL's own TrueType rasteriser, blur, noise and a lighting
gradient): SECRET DOORS on an arc round a star emblem, both dark (intaglio). The engine must:

1. register the mesh to the photo (silhouette IoU ≥ 0.9) and rectify the table;
2. find the emblem strokes and fit the text layout to the lettering strokes (Dice ≥ 0.4: a 0.30 monoline
   against a blurred bold outline font);
3. engrave both; the result is one watertight body that lost metal;
4. measured back off the built mesh: strokes ≥ 0.25 wide (< 3 % of the area thinner), 0.15–0.5 deep,
   metal webs under min(0.35, the letters' own web) < 5 % of the stroke area;
5. the lettering read back glyph by glyph from the built mesh equals the input text;
6. rules: aspect ≤ 1 profile, milgrain under 0.4 becomes a note, post_cast techniques get a note,
   texture layers stay inside the face.
"""

import math
import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import judge as J  # noqa: E402
import seats  # noqa: E402
import surface_detail as SD  # noqa: E402

TEXT = "SECRET DOORS"
S_PX = 40.0  # photo px per mm


def slab():
    body = m3d.Manifold.cube([16, 3, 12]).translate([-8, -1.5, -6])
    lug = m3d.Manifold.cylinder(3, 1.5, 1.5, 48).rotate([90, 0, 0]).translate([8.5, 1.5, 3.5])
    return seats.manifold_to_trimesh(body + lug)


def photo(mesh, ink=55, text=TEXT, step_mm=1.12):
    """Top view (camera on +y): column = S·x + 500, row = S·z + 500 (judge.view_rotation(0, 90)). `ink`: the grey of
    the strokes (55 = dark intaglio, 250 = polished raised letters); step_mm: from one letter's middle to the next."""
    W = 1000
    pts, _ = J.sample_surface(mesh, 300_000, 0)
    col, row = S_PX * pts[:, 0] + W / 2, S_PX * pts[:, 2] + W / 2
    mask = np.zeros((W, W), bool)
    mask[np.clip(row.astype(int), 0, W - 1), np.clip(col.astype(int), 0, W - 1)] = True
    from scipy import ndimage as ndi
    mask = ndi.binary_fill_holes(ndi.binary_closing(mask, iterations=3))
    yy, xx = np.mgrid[0:W, 0:W]
    metal = 150 + 40 * (xx / W) - 25 * (yy / W)  # lighting gradient
    img = Image.fromarray(np.where(mask, metal, 255).astype(np.uint8)).convert("L")
    d = ImageDraw.Draw(img)
    cx, cy = W / 2, W / 2
    # star emblem, 2.4 mm across, dark
    star = [(cx + S_PX * (1.2 if k % 2 == 0 else 0.5) * math.cos(math.pi / 2 + k * math.pi / 5),
             cy - S_PX * (1.2 if k % 2 == 0 else 0.5) * math.sin(math.pi / 2 + k * math.pi / 5)) for k in range(10)]
    d.polygon(star, fill=ink)
    # the lettering: PIL TrueType glyphs, each rotated onto an arc of radius 4.3 mm, caps 1.25 mm
    from matplotlib.font_manager import findfont, FontProperties
    font = ImageFont.truetype(findfont(FontProperties(family="DejaVu Serif", weight="bold")), int(1.75 * S_PX))
    r, step = 4.3 * S_PX, step_mm * S_PX
    a = math.pi / 2 + (len(text) - 1) / 2 * step / r
    for ch in text:
        if ch != " ":
            tile = Image.new("L", (160, 160), 0)
            ImageDraw.Draw(tile).text((80, 80), ch, font=font, fill=255, anchor="ms")
            tile = tile.rotate(math.degrees(a - math.pi / 2), resample=Image.BICUBIC)
            x, y = cx + r * math.cos(a), cy - r * math.sin(a)
            img.paste(Image.new("L", tile.size, ink), (int(x - 80), int(y - 80)), tile)
        a -= step / r
    img = img.filter(ImageFilter.GaussianBlur(1.2))
    g = np.asarray(img, float) / 255 + np.random.default_rng(0).normal(0, 0.02, (W, W))
    return np.clip(g, 0, 1), mask


def main():
    mesh = slab()
    gray, pmask = photo(mesh)
    pts, nrm = J.sample_surface(mesh, 120_000, 1)
    face = SD.fit_face(mesh, up=(0, 1, 0))
    pose = SD.register(pts, pmask, facing=face.n)
    print("pose", pose.to_json())
    assert pose.iou >= 0.9, pose.iou

    assert abs(face.n @ [0, 1, 0]) > 0.999 and face.residual_mm < 0.03, face.to_json()
    grid = SD.Grid(face.lo, face.hi, 0.025)
    hm = SD.heightmap(mesh, face, grid)
    tex, valid, ppm = SD.rectify(gray, pose, face, grid, hm, mesh_pts=pts)
    assert valid.mean() > 0.6 and 30 < ppm < 50, (valid.mean(), ppm)
    hp = SD.highpass(tex, valid, 0.6 / grid.pitch)
    st = SD.strokes(hp, valid, "dark", thr=1.0, pitch=grid.pitch)
    U, V = grid.centres()
    c = face.footprint_mask(grid)
    cu, cv = U[c].mean(), V[c].mean()
    rr = np.hypot(U - cu, V - cv)
    emblem = st & (rr < 2.5)
    letters = st & (rr >= 2.5)
    assert emblem.sum() * grid.pitch ** 2 > 1.0, emblem.sum()

    lay = SD.fit_text(TEXT, letters, grid, "arc", centre=(cu, cv))
    print("layout", lay.to_json())
    assert lay.score >= 0.4, lay.score
    assert abs(lay.r - 4.3) < 0.35 and abs(lay.height - 1.25) < 0.3, lay.to_json()

    motif = SD.mask_to_rings(SD.castable_mask(emblem, grid.pitch), grid)
    layers = [{"kind": "lettering", "layout": lay, "mode": "intaglio"},
              {"kind": "motif", "rings": motif, "mode": "intaglio"},
              {"kind": "milgrain", "bead_d": 0.3}]
    setting, rep = SD.build_detail(mesh, face, layers)
    print("build", rep)
    assert any("hand milgrain" in n for n in rep["notes"])
    out = SD.apply(mesh, [setting])
    assert out.is_watertight and out.body_count == 1, (out.is_watertight, out.body_count)
    assert out.volume < mesh.volume - 1.0, (out.volume, mesh.volume)

    m, smask, hm2 = SD.measure(out, face, grid, 0.4)
    print("measured", m)
    # measured on a 0.025 grid: one cell of resolution
    assert m["stroke"]["stroke_width_mm"]["p5"] >= 0.25 - grid.pitch and m["stroke"]["thin_fraction_below_0.25"] < 0.03, m
    assert 0.15 <= m["depth_mm"]["p10"] and m["depth_mm"]["max"] <= 0.5 + 0.02, m
    web = SD.letter_web(lay.height, lay.stroke)
    st2 = SD.stroke_stats(smask, grid.pitch, web_floor=min(0.35, web) - 0.03, inside=face.footprint_mask(grid))
    assert st2[f"web_area_below_{min(0.35, web) - 0.03}_mm2"] < 0.05 * m["stroke"]["area_mm2"], st2
    rd = SD.read_text(smask, grid, lay)
    print("read back", rd)
    assert rd["ok"], rd

    # rules
    lv = SD.profile_levels(0.45)
    assert all(z <= 2 * x + 0.45 / len(lv) + 1e-9 for x, z in lv[1:]) and abs(lv[-1][1] - 0.45) < 1e-9
    assert SD.RULES["intaglio_depth"] == 0.5 and SD.RULES["web_min"] == 0.35 and SD.RULES["stroke_min"] == 0.25
    _, rep2 = SD.build_detail(mesh, face, [{"kind": "motif", "rings": motif, "technique": "engraving.hand"}],
                              flatten_face=False)
    assert rep2["layers"][0]["depth_mm"] == SD.RULES["hand_depth"] and rep2["notes"], rep2
    tex_rings = SD.texture_strokes(face, "rigato", 0.6, 0.3, 30)
    fp = SD.cross_section(face.footprint)
    tx = SD.cross_section(tex_rings)
    assert tx.area() > 0.2 * fp.area() and (tx - fp.offset(0.01, m3d.JoinType.Round)).area() < 1e-3
    for pat in ("scale", "hammered", "fur", "bright_cut"):
        assert SD.texture_strokes(face, pat, 1.0, 0.35), pat
    print("ok")


if __name__ == "__main__":
    main()
