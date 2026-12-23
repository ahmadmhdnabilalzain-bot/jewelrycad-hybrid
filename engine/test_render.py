"""Run: uv run python engine/test_render.py (offline: scene config, posing, gem facets, camera and light math).
The real Cycles render at the end runs only when Blender (bpy wheel or binary) is available; otherwise skipped."""
import json
import math
import os
import sys
import tempfile
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).parent))
import render as R
from export import CUTS, Stone

# --- synthetic pieces in the export convention -------------------------------------------------------
# US 7 band (ID 17.32), finger axis Y, a bar on top (+Z) with 3 round stones
r_in = 17.32 / 2
band = trimesh.creation.annulus(r_min=r_in, r_max=r_in + 1.7, height=2.8, sections=128)
band.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
bar = trimesh.creation.box([9.0, 2.8, 1.2])
bar.apply_translation([0, 0, r_in + 1.5])
ring = trimesh.util.concatenate([band, bar])
stones = [Stone("round", (1.5,), (x, 0, r_in + 2.1 + 0.03), (0, 0, 1), "bead") for x in (-1.9, 0, 1.9)]
stones.append(Stone("oval", (3.0, 2.0), (0, 0, r_in + 3.0), (0, 0, 1), "prong", (1, 0, 0), "ruby"))

# kind detection
assert R.piece_kind(ring) == "ring", R.piece_kind(ring)
bangle = trimesh.creation.annulus(r_min=30, r_max=33, height=6, sections=128)  # flat in XY, 66 mm
assert R.piece_kind(bangle) == "bracelet"
pend = trimesh.creation.box([9, 25, 3])  # lies flat, long axis Y (bail towards +Y)
assert R.piece_kind(pend) == "pendant"

# --- pose: rings keep the export convention, rest on the floor, centred ---------------------------------
M = R.pose_matrix(ring, "ring")
assert np.allclose(M[:3, :3], np.eye(3)), M
posed = ring.copy().apply_transform(M)
assert abs(posed.bounds[0, 2]) < 1e-9 and np.allclose(posed.bounds.mean(0)[:2], 0, atol=1e-9)
# the same ring in a random pose (an AI mesh) is brought back: finger axis → Y, head → +Z
rot = trimesh.transformations.random_rotation_matrix(np.random.default_rng(3).random(3))
tilted = ring.copy().apply_transform(rot)
back = tilted.copy().apply_transform(R.pose_matrix(tilted, "ring"))
ext = back.extents
assert ext[1] < 0.5 * ext[0] and ext[1] < 0.5 * ext[2], ext  # finger axis along Y (thin)
assert back.vertices[:, 2].max() - back.bounds[0, 2] > 21, back.bounds  # bar on top: tallest along +Z
Rt = R.pose_matrix(tilted, "ring")[:3, :3] @ rot[:3, :3]  # file → render, through the random pose
assert Rt[2, 2] > math.cos(math.radians(12)), Rt  # head (+Z) within 12° (the judge's 5° head bins, smoothed)
assert abs(Rt[1, 1]) > math.cos(math.radians(12)), Rt  # finger axis back on Y
# bracelet stays flat; pendant stands up with its face to the camera and the +Y end on top
Mb = R.pose_matrix(bangle, "bracelet")
assert np.isclose(abs(Mb[2, 2]), 1)
Mp = R.pose_matrix(pend, "pendant")
p = pend.copy().apply_transform(Mp)
assert np.allclose(sorted(p.extents), sorted(pend.extents)) and np.argmax(p.extents) == 2 and np.argmin(p.extents) == 1
assert np.allclose(Mp[:3, :3] @ [0, 1, 0], [0, 0, 1]), "file +Y (bail) → up"
assert np.allclose(Mp[:3, :3] @ [0, 0, 1], [0, -1, 0]), "file +Z (face) → camera"
for m in (M, Mb, Mp):
    assert np.isclose(np.linalg.det(m[:3, :3]), 1), "never mirror the piece"

# --- karat-aware gold (ledger #38/#40/#42) ------------------------------------------------------------
for c in ("yellow", "rose", "white"):
    for k in R.GOLD_KARATS:
        key = R.metal_key(c, k)
        assert key == f"gold_{k}_{c}" and R.metal_family(key) == f"gold_{c}", (key, R.metal_family(key))
        assert R.metal_key(f"gold_{c}", int(k[:-1])) == key and R.METALS[key]["label"].startswith(k)
assert np.allclose(R.METALS["gold_18k_yellow"]["color"], R.METALS["gold_yellow"]["color"], atol=1e-3)
assert np.allclose(R.METALS["gold_18k_rose"]["color"], R.METALS["gold_rose"]["color"], atol=1e-3)
y22, y14 = (np.array(R.METALS[f"gold_{k}_yellow"]["color"]) for k in ("22k", "14k"))
assert y22[2] / y22[0] < R.METALS["gold_yellow"]["color"][2] / R.METALS["gold_yellow"]["color"][0] < y14[2] / y14[0], \
    "higher karat = warmer yellow (less blue)"
r14 = np.array(R.METALS["gold_14k_rose"]["color"])
assert r14[1] / r14[0] < R.METALS["gold_rose"]["color"][1] / R.METALS["gold_rose"]["color"][0], "14k rose redder than 18k"
assert R.METALS["gold_22k_white"]["color"] == R.METALS["gold_white"]["color"], "white gold renders as the rhodium plate"
assert R.metal_key("gold_18k_white_pd") == "gold_18k_white" and R.metal_key("gold_14k_white_ni") == "gold_14k_white"
assert R.judge_ranges("gold_22k_yellow") == R.judge_ranges("gold_yellow")
assert R.judge_ranges("gold_21k_white")[1] == ["saturation floor"]
for k in [k for k in R.METALS if k.startswith("gold_")]:
    assert all(0 < v <= 1 for v in R.METALS[k]["color"] + R.METALS[k]["tint"]), k
# colour depth (#162, exit round 5): every yellow karat inherits deepen_sat; neutral metals never deepen
for k in [k for k in R.METALS if k == "gold_yellow" or R.METALS[k].get("family") == "gold_yellow"]:
    assert 0.4 <= R.METALS[k]["deepen_sat"] <= 0.6, k
for k in R.NEUTRAL_METALS:
    assert "deepen_sat" not in R.METALS[k], k
_y = R.METALS["gold_yellow"]["color"]
_rng = np.random.default_rng(162)


def _piece(bounces: float, n: int = 96) -> np.ndarray:
    """A synthetic metal view: a white studio seen through `bounces` reflections of yellow gold, with a spread of
    brightness (highlights to shadows), on a transparent background."""
    img = np.zeros((n, n, 4))
    lum = _rng.uniform(0.15, 1.6, (n // 2, n // 2, 1))
    img[n // 4: 3 * n // 4, n // 4: 3 * n // 4, :3] = lum * np.array(_y) ** bounces
    img[n // 4: 3 * n // 4, n // 4: 3 * n // 4, 3] = 1.0
    return img


def _sat(img, t=0.0, mask=None):
    d = R.deepen(img, _y, t, mask)
    m = d[..., 3] > 0.5
    return R.midtone_saturation(R.develop(d[m][None], R.meter(d, -0.6))[0, :, :3])


smooth, textured = _piece(1.0), _piece(2.6)
assert _sat(smooth) < 0.4 and _sat(textured) > 0.48, (_sat(smooth), _sat(textured))  # olive flank vs rich texture
t = R.deepen_meter(smooth, _y, 0.48, -0.6)
assert 0.5 < t < R.DEEPEN_MAX and abs(_sat(smooth, t) - 0.48) < 0.02, t  # metered to the target
assert R.deepen_meter(textured, _y, 0.48, -0.6) == 0.0  # already deep: unchanged
assert R.deepen(textured, _y, 0.0) is textured
hue = lambda c: np.degrees(np.arctan2(np.sqrt(3) * (c[1] - c[2]), 2 * c[0] - c[1] - c[2]))  # noqa: E731
_d = R.deepen(smooth, _y, t)[48, 48, :3]
assert hue(_d) < hue(smooth[48, 48, :3]), "extra bounces move yellow towards orange gold, not lemon"
_m = np.zeros(smooth.shape[:2], bool)
_m[:, :48] = True  # metal on the left, a stone on the right keeps its colour
_dm = R.deepen(smooth, _y, t, _m)
assert np.allclose(_dm[:, 48:], smooth[:, 48:]) and not np.allclose(_dm[:, :48], smooth[:, :48])
assert R.deepen_meter(np.zeros((64, 64, 4)), _y, 0.48) == 0.0  # empty view


# highlight priority (#261): a view whose judged blown share (on white, at the judge's 1024 px) is over METER_CLIP
# is developed darker until it is not, never to a judged luma under METER_FLOOR; an ordinary view is left as metered
def _view(lum_px):
    img = np.zeros((96, 96, 4))
    img[24:72, 24:72, :3] = lum_px.reshape(48, 48, 1)
    img[24:72, 24:72, 3] = 1.0
    return img


_plain = _view(_rng.uniform(0.2, 0.9, 48 * 48))
_e0 = R.meter(_plain)
assert R.highlight_priority(_plain, _e0, _e0 - 2) == _e0  # nothing blown: unchanged
_warm = _view(np.exp(_rng.uniform(np.log(0.3), np.log(4.0), 48 * 48)))  # a continuous spread of highlights
_e0 = R.meter(_warm)
_c0, _l0 = R.judged(_warm, _e0)
_e = R.highlight_priority(_warm, _e0, _e0 - 2)
_c, _l = R.judged(_warm, _e)
assert _c0 > R.J.RENDER_RANGES["clip_high"][1], _c0  # blown at the mean-luma exposure...
assert _e < _e0 and _c <= R.METER_CLIP and R.METER_FLOOR <= _l < _l0, (_e, _c, _l)  # ...in both bands after
_hot = _view(np.where(_rng.uniform(size=48 * 48) < 0.12, 8.0, _rng.uniform(0.4, 1.2, 48 * 48)))
_e0 = R.meter(_hot)
_e = R.highlight_priority(_hot, _e0, _e0 - 2)
_c, _l = R.judged(_hot, _e)  # 12 % of 8.0-bright specular stays blown at any sane exposure: the floor is the limit
assert _e < _e0 and _l >= R.METER_FLOOR and R.judged(_hot, _e - R.METER_STEP)[1] < R.METER_FLOOR, (_e, _c, _l)
# highlight protection: at the view's exposure a bright highlight keeps its colour, a mid-tone is deepened
_px = np.zeros((1, 2, 4))
_px[0, :, 3] = 1.0
_px[0, 0, :3] = 2.0 * np.array(_y)  # highlight (display luma well over DEEPEN_KNEE at exposure 0)
_px[0, 1, :3] = 0.3 * np.array(_y)  # mid-tone
_k = R.deepen(_px, _y, 1.0, exposure=0.0)
assert np.allclose(_k[0, 0], _px[0, 0]) and not np.allclose(_k[0, 1], _px[0, 1])
assert np.allclose(R.deepen(_px, _y, 1.0)[0, 0, :3], _px[0, 0, :3] * np.array(_y) / max(_y))  # no exposure: all
# output sharpening (#162, exit round 7): crisper internal edges, hue kept, silhouette and background untouched
_e = np.zeros((40, 2048, 4))
_e[..., 3] = 1.0
_e[:, :1024, :3] = np.array([0.55, 0.45, 0.25])  # dark reflection | bright highlight: a hard internal edge
_e[:, 1024:, :3] = np.array([0.95, 0.85, 0.60])
_e[:, 1900:, 3] = np.linspace(0.98, 0.0, 148)  # soft silhouette fading into the background
_s = R.sharpen(_e, 0.6)
assert R.sharpen(_e, 0.0) is _e
_g = lambda im: np.abs(np.diff(im[20, 1000:1050, :3] @ R.LUMA)).sum()  # noqa: E731  contrast across the edge
assert _g(_s) > 1.2 * _g(_e), (_g(_s), _g(_e))
assert np.allclose(_s[:, 200:800], _e[:, 200:800]) and np.allclose(_s[:, 1300:1800], _e[:, 1300:1800]), "flat areas"
assert np.allclose(_s[..., 3], _e[..., 3]) and np.allclose(_s[:, 1900:], _e[:, 1900:]), "alpha and silhouette kept"
_dd = (_s - _e)[20, 1022, :3]
assert np.allclose(_dd, _dd[0]) and _dd[0] < 0, "one equal RGB offset: the hue is kept"
_lo, _hi = np.array([0.03, 0.03, 0.03, 1.0]), np.array([0.97, 0.97, 0.97, 1.0])
_c = np.zeros((40, 2048, 4))
_c[:, :1024], _c[:, 1024:] = _lo, _hi
_cs = R.sharpen(_c, 0.8)
assert _cs[..., :3].min() >= 0.03 - 1e-9 and _cs[..., :3].max() <= 0.97 + 1e-9, "no new crushed or blown pixels"
# metered per view: a crisp (textured) view gets none, a soft one just enough to reach the target
_soft = np.ones((1024, 1024, 4))  # sharpen works at frame scale (sigma 0.75 px here)
_yy, _xx = np.mgrid[:1024, :1024]
_soft[..., :3] = (0.55 + 0.25 * np.tanh(np.sin(2 * np.pi * _xx / 64) * 6))[..., None] * np.array([1, 0.85, 0.5])
_crisp = _soft.copy()
_crisp[..., :3] = np.where(((_xx // 32 + _yy // 32) % 2)[..., None] == 1, 0.85, 0.35) * np.array([1, 0.85, 0.5])
for _im in (_soft, _crisp):  # a piece on a transparent background
    _im[np.maximum(abs(_yy - 512), abs(_xx - 512)) > 360] = 0.0
_on_white = lambda x: R.J.render_quality_metrics(x[..., :3] * x[..., 3:] + 1 - x[..., 3:])["sharpness"]  # noqa: E731
assert _on_white(_crisp) > R.SHARPEN_TARGET and R.sharpen_meter(_crisp, 0.6) == 0.0
_k = R.sharpen_meter(_soft, 0.6, target=1.02 * _on_white(_soft))
assert 0 < _k < 0.6 and _on_white(R.sharpen(_soft, _k)) >= 1.02 * _on_white(_soft) - 1e-6, _k
assert R.sharpen_meter(_soft, 0.0) == 0.0
for k in [k for k in R.METALS if k == "gold_yellow" or R.METALS[k].get("family") == "gold_yellow"]:
    assert 0 < R.METALS[k].get("sharpen", 0) <= 0.8, k
for k in R.NEUTRAL_METALS - {"gold_white"}:
    assert not R.METALS[k].get("sharpen") and not R.METALS[k].get("lift"), k
# white gold (#241): metered sharpening and a shadow toe on every karat; the toe lifts only the piece's blacks
for k in [k for k in R.METALS if k == "gold_white" or R.METALS[k].get("family") == "gold_white"]:
    assert 0 < R.METALS[k]["sharpen"] <= 0.8 and R.METALS[k]["lift"] == (0.03, 0.08), k
_lp = np.ones((1, 4, 4))
_lp[0, :, :3] = [[0.0, 0.0, 0.0], [0.02, 0.02, 0.02], [0.3, 0.3, 0.3], [0.01, 0.01, 0.01]]
_lp[0, 3, 3] = 0.5  # soft silhouette / shadow: untouched
_l = R.lift(_lp, (0.03, 0.08))
assert R.lift(_lp, None) is _lp
assert np.allclose(_l[0, 0, :3], 0.03) and np.allclose(_l[0, 1, :3], 0.03 + 0.02 * 0.05 / 0.08)
assert np.allclose(_l[0, 2], _lp[0, 2]) and np.allclose(_l[0, 3], _lp[0, 3])
assert (_l[0, :3, :3] @ R.LUMA >= 0.02).all()  # no opaque pixel left in the judge's clip_low zone
# hue of coloured gold (#162, exit rounds 7-9): greener mid-tones pulled to the alloy's hue, luma kept; highlights,
# pixels already warm enough, stones and neutral metals untouched
assert abs(R.alloy_hue((0.97, 0.81, 0.45)) - 41.54) < 0.01
for k in [k for k in R.METALS if k == "gold_yellow" or R.METALS[k].get("family") == "gold_yellow"]:
    assert 41 <= R.METALS[k]["keep_hue"] <= 44, k  # near the karats' own F0 hues, short of rose
for k in R.NEUTRAL_METALS | {"gold_rose"}:
    assert not R.METALS[k].get("keep_hue"), k
_hp = np.ones((1, 5, 4))
_hp[0, 0, :3] = (0.70, 0.6125, 0.35)  # olive mid-tone (value under HUE_RAMP[0]): hue 45 deg
_hp[0, 1, :3] = (1.0, 0.97, 0.82)  # highlight core: value at HUE_RAMP[1]
_hp[0, 2, :3] = (0.80, 0.60, 0.40)  # already warm: hue 30 deg
_hp[0, 3, :3] = (0.80, 0.70, 0.40)  # olive, but a stone (outside the metal mask)
_hp[0, 4] = (0.80, 0.70, 0.40, 0.0)  # background
_hm = np.array([[True, True, True, False, True]])
_hk = R.keep_hue(_hp, 42.0, _hm)
assert R.keep_hue(_hp, None) is _hp
_c0 = _hk[0, 0, :3]
assert abs(R.alloy_hue(_c0) - 42.0) < 0.05 and abs(_c0 @ R.LUMA - _hp[0, 0, :3] @ R.LUMA) < 1e-9, _c0
assert np.allclose(_hk[0, 1:], _hp[0, 1:]), "highlight, warm pixel, stone and background unchanged"


# --- web contract names and the design gate (render_job's output) --------------------------------------
with tempfile.TemporaryDirectory() as d:
    d = Path(d)
    from PIL import Image
    names = ["front", "hero", "side", "top", "back"]
    for n in names:
        Image.new("RGBA", (8, 8), (200, 150, 90, 255)).save(d / f"{n}.png")
    views = [{"view": n, "png": f"{n}.png", "verdict": "catalogue" if n != "back" else "reject"} for n in names]
    rep = {"views": views, "gate": R.design_verdict(views)}
    files = R.job_renders(rep, d)
    assert [f.name for f in files] == [f"render_0{i}.png" for i in range(1, 5)], files  # rejected view not offered
    saved = json.loads((d / "render_report.json").read_text())
    assert saved["renders"][0] == "render_01.png" and saved["views"][1]["file"] == "render_01.png", "hero first"
    rep = {"views": [dict(v, verdict="reject") for v in views], "gate": {"verdict": "reject", "approval_views": []}}
    assert len(R.job_renders(rep, d)) == 5, "a failed gate offers every view, so verify sees the failures"

# render_job's gate: a hero-class view and >= 6 catalogue views; the first passing hero-class view opens the page
def _v(name, ok):
    return {"view": name, "png": f"{name}.png", "verdict": "catalogue" if ok else "reject"}
ring8 = list(R.VIEWS["ring"])
g = R.job_gate([_v(n, n not in ("hero", "side")) for n in ring8], "ring")
assert g["verdict"] == "catalogue" and g["hero"] == "low_hero" and g["approval_views"][0] == "low_hero", g
assert len(g["approval_views"]) == 6 and "hero" not in g["approval_views"]
g = R.job_gate([_v(n, n in ("hero", "front", "top", "low_hero", "profile")) for n in ring8], "ring")
assert g["verdict"] == "reject" and g["hero"] == "hero", "5 catalogue views are not enough"
alts = [_v(n, True) for n in R.ALT_VIEWS["ring"]]
g = R.job_gate([_v(n, n in ("hero", "front", "top", "low_hero", "profile")) for n in ring8] + alts, "ring")
assert g["verdict"] == "catalogue" and len(g["approval_views"]) == R.JOB_MAX_VIEWS, g
assert R.job_gate([_v(n, n not in R.HERO_VIEWS["ring"]) for n in ring8], "ring")["hero"] is None
for kind in R.ALT_VIEWS:
    assert not set(R.ALT_VIEWS[kind]) & set(R.VIEWS[kind]) and set(R.HERO_VIEWS[kind]) <= set(R.VIEWS[kind]), kind

# --- gem facet meshes --------------------------------------------------------------------------------
# (their facets: test_render_gems.py)
# placed: the table normal and girdle centre come out where the Stone says
s = Stone("round", (2.0,), (1, 2, 3), (0, 1, 1))
g = R.stone_render_mesh(s)
d = np.array([0, 1, 1]) / math.sqrt(2)
h = (g.vertices - [1, 2, 3]) @ d
assert np.isclose(h.max(), 2.0 * (CUTS["round"][2] / 2 + CUTS["round"][1]), atol=1e-6)

# --- stone placement recovered from a gem solid (seats.stone_solids / 3DM) ----------------------------
from export import gem_mesh  # noqa: E402
for st in (Stone("round", (1.3,), (4, -2, 9), (0.2, 0.3, 1.0)), Stone("round", (2.4,), (0, 0, 0), (0, 0, -1))):
    rec = R.stone_from_solid(gem_mesh(st, n=96))
    dd = np.asarray(st.direction, float) / np.linalg.norm(st.direction)
    assert np.dot(rec.direction, dd) > 0.999, (rec.direction, dd)
    assert np.linalg.norm(np.subtract(rec.position, st.position)) < 0.02 * st.dims[0], (rec.position, st.position)
    assert np.isclose(rec.dims[0], st.dims[0], rtol=0.01), rec.dims
ov = Stone("oval", (6.0, 4.0), (0, 0, 0), (0, 0, 1), x_axis=(1, 0, 0), material="sapphire")
rec = R.stone_from_solid(gem_mesh(ov, n=96), shape="oval", material="sapphire")
assert np.allclose(sorted(rec.dims), [4.0, 6.0], rtol=0.02) and rec.material == "sapphire", rec

# --- cameras ------------------------------------------------------------------------------------------
for az, el in [(0, 0), (35, 22), (90, 5), (-120, 40), (0, 90)]:
    Rm = R.look_rotation(az, el)
    assert np.allclose(Rm.T @ Rm, np.eye(3), atol=1e-12) and np.isclose(np.linalg.det(Rm), 1)
    assert np.allclose(Rm[:, 2], R.view_dir(az, el)), "camera looks down its -Z at the target"
    if el < 80:
        assert Rm[2, 1] > 0 and abs(Rm[2, 0]) < 1e-12, "image up is world up, horizon level"
# front camera sits at -Y; azimuth +90 at +X; top looks straight down with the far side (+Y) up
assert np.allclose(R.view_dir(0, 0), [0, -1, 0]) and np.allclose(R.view_dir(90, 0), [1, 0, 0])
assert np.allclose(R.look_rotation(0, 90)[:, 1], [0, 1, 0], atol=1e-9)

pts = posed.vertices
for name, (az, el) in R.VIEWS["ring"].items():
    c = R.frame_camera(pts, name, az, el)
    uv = R.project(pts, c.location, c.rotation, c.lens_mm, c.sensor_mm) - c.shift
    w, hgt = np.ptp(uv[:, 0]), np.ptp(uv[:, 1])
    # framing meets the judge's fill / centring / no-crop criteria by construction
    assert (np.isclose(w * hgt, R.FRAMING["area"], rtol=1e-3) or np.isclose(max(w, hgt), R.FRAMING["max_side"], rtol=1e-3)), (name, w, hgt)
    assert w * hgt <= R.FRAMING["area"] * 1.001 and max(w, hgt) <= R.FRAMING["max_side"] * 1.001
    assert np.allclose([(uv[:, 0].min() + uv[:, 0].max()) / 2, (uv[:, 1].min() + uv[:, 1].max()) / 2], 0, atol=1e-9)
    assert np.abs(uv).max() < 0.5, "nothing outside the frame"
    # lights: same distance-relative placement in every view, all pointing at the target
    for L, spec in zip(R.rig_for(c), R.LIGHT_RIG):
        loc, Lr = np.array(L["location"]), np.array(L["rotation"])
        to_target = c.target - loc
        assert np.dot(-Lr[:, 2], to_target / np.linalg.norm(to_target)) > 0.9999, "area light faces the piece"
        assert np.isclose(np.linalg.det(Lr), 1)
        if spec.get("card"):
            assert L["card"] and L["power"] == 0
            assert L["level"] == spec.get("level", R.CARD_LEVEL) and all(0 <= f <= 1 for f in L["soft"])
        else:
            assert np.isclose(L["power"], spec["power"] * R.LIGHT_POWER * np.dot(to_target, to_target))
    # world rotation maps this camera's view direction onto the reference view's
    W = np.array(R.world_rotation(c.rotation))
    assert np.allclose(W @ R.view_dir(az, el), R.view_dir(*R.WORLD_REF_VIEW), atol=1e-9)
    assert np.allclose(W @ c.rotation[:, 0], R.look_rotation(*R.WORLD_REF_VIEW)[:, 0], atol=1e-9)
# a fixed distance keeps the piece the same size through a turntable
c1 = R.frame_camera(pts, "t", 0, 20, distance=200.0, center=False)
assert np.isclose(np.linalg.norm(c1.location - c1.target), 200.0) and c1.shift == (0.0, 0.0)

# --- materials ----------------------------------------------------------------------------------------
# yellow gold (#162): as saturated as the 18k alloy's F0 (the paler cream read khaki on smooth polished forms), but
# with more green than it, so deep texture does not compound towards pink over several bounces
yr, yg, yb = R.METALS["gold_yellow"]["color"]
f0 = R.alloy_f0(*R.GOLD_ALLOYS["yellow"]["18k"])
assert yb / yr <= f0[2] / f0[0] + 0.03 and yb / yr < 0.57 / 0.94, "not the pale cream"
assert f0[1] / f0[0] < yg / yr < 0.81 / 0.94, "between the alloy's green/red and the cream's"
cards = {L["name"]: L for L in R.LIGHT_RIG if L.get("card")}
assert cards["card_camera"]["level"] > 10 * R.CARD_LEVEL, "faces turned to the camera mirror a bright card"
assert cards["card_low"]["level"] > R.CARD_LEVEL, "flat faces mirroring the low card are dark gold, not black"
assert {k for k in R.METALS if "family" not in R.METALS[k]} == {"gold_yellow", "gold_rose", "gold_white", "platinum",
                                                                 "silver_925"}
for k in ("gold_14k_yellow", "gold_18k_yellow", "platinum_950", "silver_925", "rose", "white"):
    assert R.metal_key(k) in R.METALS
try:
    R.metal_key("bronze")
    raise AssertionError("unknown metal must fail")
except ValueError:
    pass
assert R.gem_key("Ruby") == "ruby"
# judge ranges: only the saturation bound rose gold cannot calibrate is dropped, and only for that metal
full = R.J.RENDER_RANGES
assert R.judge_ranges("gold_rose") == (full, [])
r, ex = R.judge_ranges("silver_925")
assert r["saturation"] == (0.0, full["saturation"][1]) and ex == ["saturation floor"]
r, ex = R.judge_ranges("gold_14k_yellow")
assert r["saturation"] == (full["saturation"][0], 1.0) and ex == ["saturation ceiling"]
assert all(r[k] == full[k] for k in full if k != "saturation")

# --- design gate: hero must pass, and 75 % of the views ------------------------------------------------
V = lambda *vs: [{"view": f"v{i}", "verdict": v} for i, v in enumerate(vs)]
assert R.design_verdict(V(*["catalogue"] * 6, "reject", "reject"))["verdict"] == "catalogue"
assert R.design_verdict(V(*["catalogue"] * 5, "reject", "reject", "reject"))["verdict"] == "reject"
assert R.design_verdict(V("reject", *["catalogue"] * 7))["verdict"] == "reject", "hero must pass"
assert R.design_verdict(V("catalogue", "reject"))["approval_views"] == ["v0"]
assert R.design_verdict([])["verdict"] == "reject"

# --- render_job's per-view verdict: a render_judge REJECT is never offered; with vision only CATALOGUE is ----
_rv = lambda v: R.RJ.RenderVerdict(v, [], {})
assert R.view_verdict("catalogue", _rv(R.RJ.REJECT), False) == "reject"
assert R.view_verdict("catalogue", _rv(R.RJ.ACCEPTABLE), False) == "catalogue", "no vision: the metrics decide"
assert R.view_verdict("reject", _rv(R.RJ.ACCEPTABLE), False) == "reject"
assert R.view_verdict("catalogue", _rv(R.RJ.ACCEPTABLE), True) == "reject"
assert R.view_verdict("catalogue", _rv(R.RJ.CATALOGUE), True) == "catalogue"
assert R.vision_provider("") is None
rec = R.RJ.RecordedRenderProvider({"judgments": {}})
assert R.vision_provider(rec) is rec

def objs_nk(cfg):
    return all(o["material"].get("nk") for o in cfg["objects"] if o["material"]["type"] == "metal")


# physically based gold (#194): the karat alloys' complex IOR gives the measured reflectance order
f0 = {k: R.conductor_f0(*R.METALS[f"gold_{k}_yellow"]["nk"]) for k in ("14k", "18k", "22k")}
assert f0["22k"][2] < f0["18k"][2] < f0["14k"][2], "22k deeper, 14k paler (blue reflectance)"
assert 0.9 < f0["18k"][0] < 1.0 and 0.7 < f0["18k"][1] < 0.85
assert np.allclose(R.conductor_f0(*R.METALS["gold_18k_white"]["nk"]), 0.77, atol=0.02), "rhodium plated"
# AgX: monotone, never clips to pure white below a very bright highlight, black stays black
_ramp = np.c_[np.geomspace(1e-4, 64, 200)][:, [0, 0, 0]]
_ag = R.agx(_ramp)
assert np.all(np.diff(_ag[:, 1]) >= -1e-9) and _ag[0].max() < 0.05 and _ag[-1].min() > 0.9
assert R.agx(np.array([[0.18, 0.18, 0.18]]))[0, 1] < R.agx(np.array([[2.0, 2.0, 2.0]]))[0, 1] < 1.0

# --- the full scene config ---------------------------------------------------------------------------
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    job = R.RenderJob(ring, stones, "gold_14k_yellow", preset="final", turntable=6, name="synthetic", studio="catalogue")
    cfg = R.build_scene(job, tmp / "work", tmp / "out")
    json.dumps(cfg)  # serialisable
    assert cfg["kind"] == "ring" and cfg["metal"] == "gold_14k_yellow"
    names = [c["name"] for c in cfg["cameras"]]
    assert names[:8] == list(R.VIEWS["ring"]) and 6 <= len(R.VIEWS["ring"]) <= 8
    assert sum(n.startswith("turn_") for n in names) == 6
    tt = [c for c in cfg["cameras"] if c["name"].startswith("turn_")]
    assert len({round(c["distance"], 6) for c in tt}) == 1, "turntable keeps one distance"
    assert cfg["render"]["size"] >= 3000 and R.PRESETS["preview"]["size"] < cfg["render"]["size"]  # #194: 4000 px
    _g = cfg["world"]["gradient"]  # dark below and at the horizon (contrasty bands), a soft overhead box above
    assert cfg["studio"] == "catalogue" and _g["below"] < _g["horizon"] < 0.2 and _g["above"] <= 0.5, "a dark studio"
    assert objs_nk(cfg), "physically based gold: measured complex IOR"
    for c in cfg["cameras"][:8]:
        w, h = c["resolution"]
        assert max(w, h) == cfg["render"]["size"] and R.ASPECT_RANGE[0] - 0.01 <= w / h <= R.ASPECT_RANGE[1] + 0.01, \
        c["resolution"]
        assert c["dof"]["fstop"] > 0 and c["dof"]["focus"] > 0
    objs = {o["name"]: o for o in cfg["objects"]}
    assert set(objs) == {"metal", "gem_diamond", "gem_ruby"}
    assert objs["metal"]["material"]["type"] == "metal" and objs["gem_ruby"]["material"]["density"] > 0
    d = np.load(objs["gem_diamond"]["mesh"])
    assert len(d["F"]) == 3 * len(R.cut_mesh("round", 1.5).faces)
    m = np.load(objs["metal"]["mesh"])
    assert abs(m["V"][:, 2].min()) < 1e-4, "metal rests on the floor"
    assert d["V"][:, 2].min() > 0, "stones sit above the floor"
    assert cfg["floor"] is not None
    assert all(Path(c["out"]).suffix == ".png" for c in cfg["cameras"])

    # the legacy high-key studio (#162) is still built on request
    leg = R.build_scene(R.RenderJob(ring, stones, "gold_14k_yellow", preset="final_2k", studio="legacy"),
                        tmp / "work2", tmp / "out2")
    assert leg["studio"] == "legacy" and leg["world"]["strength"] > 0 and leg["render"]["size"] == 2048
    assert "nk" not in leg["objects"][0]["material"]

    # the #296 matrix studio (the default): measured gold, the painted tent, a real sweep, square 4000 px frames
    mx = R.build_scene(R.RenderJob(ring, stones, "gold_18k_yellow", preset="final", name="mx", studio="matrix"),
                       tmp / "work3", tmp / "out3")
    json.dumps(mx)
    assert mx["studio"] == "matrix" and mx["floor"] is None and mx["cyc"]["width"] > 0
    assert Path(mx["world"]["envmap"]).exists() and mx["world"]["diffuse_strength"] < 1
    met = next(o for o in mx["objects"] if o["material"]["type"] == "metal")["material"]
    assert met["f0"] == R.LIB.gold("18k", "yellow")["f0"] and "edge_tint" in met and met["finish"]
    for c in mx["cameras"]:
        assert c["resolution"] == (4000, 4000) and np.asarray(c["cyc_matrix"]).shape == (4, 4)
        assert any(l.get("illuminate_only") for l in c["lights"]), "lamps light the sweep only"
    # the piece fills ~MATRIX_FILL of the square frame on its larger side
    hm = R.piece_mask(mx, mx["cameras"][0], (200, 200))
    ys, xs = np.nonzero(hm)
    assert abs(max(np.ptp(xs), np.ptp(ys)) / 200 - R.MATRIX_FILL) < 0.05

    # gem / metal silhouettes for render_judge's containment pre-check (#162)
    hero = cfg["cameras"][0]
    w, h = hero["resolution"]
    sz = (round(256 * h / max(w, h)), round(256 * w / max(w, h)))
    gm, mm = R.object_masks(cfg, hero, sz)
    assert gm.shape == mm.shape == sz and gm.any() and mm.any()
    assert R.RJ.gem_containment(gm, mm) >= R.RJ.MIN_GEM_CONTAINED, "seated stones sit on the metal"
    ys, xs = np.nonzero(mm)
    fill = (np.ptp(xs) + 1) * (np.ptp(ys) + 1) / (sz[0] * sz[1])
    assert fill > R.RJ.CATALOGUE_MIN_FILL, fill  # #194: the piece fills the frame (FILL on its tighter side)
    assert abs((xs.mean() + 0.5) / sz[1] - 0.5) < 0.15 and abs((ys.mean() + 0.5) / sz[0] - 0.5) < 0.15, "centred"
    fg = R.silhouette_mask(d["V"] + 13 * np.asarray(hero["rotation"])[:, 0], d["F"], hero, sz)  # 13 mm right: off the piece
    assert R.RJ.gem_containment(fg, mm) < 0.5, "a gem moved off the piece floats"
    assert R.object_masks({"objects": [o for o in cfg["objects"] if o["name"] == "metal"]}, hero, 64) == (None, None)

    # export package / manifest input
    man = tmp / "x_manifest.json"
    man.write_text(json.dumps({"stone_placements": [{"name": "round 1.50 mm", "shape": "round", "size_mm": [1.5, 1.5],
                                                     "position": [0, 0, 10], "direction": [0, 0, 1], "setting": "bead"}]}))
    st = R.stones_from_manifest(man)
    assert len(st) == 1 and st[0].dims == (1.5, 1.5) and st[0].material == "diamond"

    # 3DM round trip through export.export_3dm: metal + stones come back with their placements
    try:
        import rhino3dm  # noqa: F401
        from export import export_3dm
        p3 = tmp / "x.3dm"
        export_3dm(ring, stones, [], {"design": "t", "metal": "gold_14k_yellow"}, p3)
        mesh3, st3 = R.load_3dm(p3)
        assert len(mesh3.faces) == len(ring.faces) and len(st3) == len(stones)
        for a, b in zip(stones, st3):
            assert a.shape == b.shape and np.allclose(a.dims, b.dims, rtol=0.01), (a, b)
            assert np.linalg.norm(np.subtract(a.position, b.position)) < 0.05, (a.position, b.position)
            assert np.dot(a.direction, b.direction) > 0.999
        assert st3[-1].material == "ruby"
    except ImportError:
        print("rhino3dm missing: 3DM round trip skipped")

    # --- real render, only with Blender ------------------------------------------------------------------
    if R.find_blender() is None:
        assert not os.environ.get("REQUIRE_BLENDER"), "CI installs Blender for this test, and it was not found"
        print("Blender not available: real render skipped (run render/setup.sh to enable)")
    else:
        R.PRESETS["smoke"] = {**R.PRESETS["preview"], "size": 256, "samples": 8}
        job = R.RenderJob(ring, stones, "gold_rose", preset="smoke", views=["hero", "top"], name="smoke",
                          studio="catalogue")
        rep = R.render(job, tmp / "smoke")
        for v in rep["views"]:
            im = __import__("PIL.Image", fromlist=["Image"]).open(tmp / "smoke" / v["png"])
            assert max(im.size) == 256 and im.mode == "RGBA", (im.size, im.mode)
            a = np.asarray(im)[..., 3]
            assert a.max() == 255 and a.min() < 255, "piece opaque, background transparent"
        print("smoke render:", [(v["view"], v["seconds"], v["verdict"]) for v in rep["views"]])
        # the matrix studio: an opaque catalogue image on the light sweep, exposed for the sweep
        job = R.RenderJob(ring, stones, "gold_18k_yellow", preset="smoke", views=["hero"], name="smoke_mx",
                          studio="matrix")
        rep = R.render(job, tmp / "smoke_mx")
        im = np.asarray(__import__("PIL.Image", fromlist=["Image"]).open(tmp / "smoke_mx" / rep["views"][0]["png"]))
        assert im.shape == (256, 256, 3), im.shape
        assert abs(np.median(im[:20, :20].mean(-1)) / 255 - R.LIB.BACKGROUND_DISPLAY) < 0.05, "sweep exposed white"
        assert "look" in rep["views"][0]
        # RJ-01: the sweep is rendered on its own, small; a picture larger than that would otherwise sample it in full
        R.PRESETS["smoke_big"] = {**R.PRESETS["smoke"], "size": 512}
        big = R.render(R.RenderJob(ring, stones, "gold_18k_yellow", preset="smoke_big", views=["hero"], name="smoke_big",
                                   studio="matrix"), tmp / "smoke_big")["views"][0]
        assert big["sweep_px"] == 384, big.get("sweep_px")
        # the hero's paper is drawn finer: its faint mirror of the piece is seen full size
        assert R.PRESETS["final"]["sweep_px"] == 768 and "sweep_px" not in R.PRESETS["catalogue"]
        # every customer picture at the sample count that fits the time (RJ-01): 3000 px or more, 16 samples
        assert [R.PRESETS[n]["samples"] for n in ("final", "catalogue")] == [16, 16]
        R.PRESETS["smoke_hero"] = {**R.PRESETS["smoke"], "size": 512, "sweep_px": 256}
        fine = R.render(R.RenderJob(ring, stones, "gold_18k_yellow", preset="smoke_hero", views=["hero"],
                                    name="smoke_hero", studio="matrix"), tmp / "smoke_hero")["views"][0]
        assert fine["sweep_px"] == 256, fine.get("sweep_px")
        # a flat polished side face square to the lens mirrors the front card: graded, so it does not read as paint
        band = trimesh.creation.annulus(r_min=9.4, r_max=10.4, height=5.0, sections=256)
        band.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
        flat = R.render(R.RenderJob(band, [], "gold_18k_yellow", kind="ring", preset="smoke_big", views=["front"],
                                    name="smoke_flat", studio="matrix", conventional=True), tmp / "smoke_flat")
        contrast = flat["views"][0]["look"]["metal_contrast"]
        assert contrast >= R.RJ.MATRIX_LIMITS["metal_contrast"][0] + 0.02, contrast
        a = np.asarray(__import__("PIL.Image", fromlist=["Image"]).open(tmp / "smoke_big" / big["png"]), float).mean(-1)
        assert a.shape == (512, 512) and a[380:].min() < a[:20, :20].mean() - 4, "the piece still stands on a shadow"
        print("matrix smoke render:", rep["views"][0]["seconds"], rep["views"][0]["look"])
        files = R.render_job(ring, stones, tmp / "job", metal="yellow", karat=22, preset="smoke", name="smoke",
                             views=["hero", "top"])
        jr = json.loads((tmp / "job" / "render_report.json").read_text())
        ws = json.loads((tmp / "job" / "with_stones" / "render_report.json").read_text())
        mo = json.loads((tmp / "job" / "metal_only" / "render_report.json").read_text())
        assert ws["metal"] == "gold_22k_yellow" and files and files[0].name == "render_01.png", ws
        assert set(jr["options"]) == {"with_stones", "metal_only"} and ws["stones"] == len(stones)
        assert [v["view"] for v in mo["views"]] == [v["view"] for v in ws["views"]][:len(mo["views"])]
        assert (tmp / "job" / "metal_only" / "render_01.png").exists()
        print("render_job:", [f.parent.name + "/" + f.name for f in files], jr["verdict"], jr["seats"]["seats_found"])

print("test_render: OK")


# --- the #296 render library: measured gold, gems, the tent, the catalogue development -------------------
L = R.LIB
g = {k: np.array(L.gold(k, "yellow")["f0"]) for k in ("14k", "18k", "21k", "22k")}
assert g["18k"][1] / g["18k"][0] < 0.78, "measured 18k: not the old lemon-olive mix (G/R 0.83)"
assert g["22k"][2] / g["22k"][0] < g["18k"][2] / g["18k"][0] < g["14k"][2] / g["14k"][0], "22k deeper, 14k paler"
rose, white = np.array(L.gold("18k", "rose")["f0"]), np.array(L.gold("18k", "white")["f0"])
assert rose[1] / rose[0] < g["18k"][1] / g["18k"][0], "rose is redder than yellow"
assert np.ptp(white) < 0.04, "rhodium plated white gold is neutral"
for k in ("18k", "22k"):
    lab = L.linear_srgb_to_lab(g[k])
    assert np.allclose(lab, L.GOLD_LAB[(k, "yellow")], atol=0.5), (k, lab)
for name in L.GEMS:
    if "body" in L.GEMS[name]:
        continue  # opaque: seen by its own body colour, nothing is refracted
    nC, nD, nF = L.gem(name)["ior"]
    assert 1.4 < nC < nD < nF < 2.8, name  # normal dispersion: the index rises towards blue
d = L.gem("diamond")["ior"]
assert abs(L.gem("diamond")["n"] - 2.417) < 1e-9 and 0.02 < d[2] - d[0] < 0.035
assert L.gem("CZ")["key"] == "cubic_zirconia" and L.gem("lab grown")["key"] == "lab_diamond"
assert R.gem_key("morganite") == "morganite"
# RENDER-09: a stone without a material is an error, never a diamond; every stone the customer can order has its own
try:
    R.gem_key("unobtainium")
    raise AssertionError("an unknown stone rendered as a diamond")
except ValueError as e:
    assert "unobtainium" in str(e)
env = L.tent_envmap("tent", 256)
assert env.shape == (128, 256, 3) and env.min() < 0.1 * L.SWEEP_WHITE and env.max() > 3 * L.SWEEP_WHITE, \
    "a tent of black flags and bright softboxes"
# agx_gold: monotone, neutral stays neutral, gold keeps a catalogue saturation instead of AgX's khaki
_r = R.agx_gold(_ramp)
assert np.all(np.diff(_r[:, 1]) >= -1e-9) and _r[0].max() < 0.05 and _r[-1].min() > 0.9
assert np.ptp(R.agx_gold(np.array([[0.4, 0.4, 0.4]]))) < 1e-9
_gd = R.agx_gold(g["18k"][None] * 1.0)[0]
_sat = 1 - _gd.min() / _gd.max()
assert 0.45 < _sat < 0.7 and _gd[0] > _gd[1] > _gd[2], _gd
assert 1 - R.agx(g["18k"][None])[0].min() / R.agx(g["18k"][None])[0].max() < 0.4, "plain AgX greys gold (the bug)"
# the look metrics and the Matrix bar on a synthetic catalogue frame
_img = np.full((400, 400, 3), 0.945)
yy, xx = np.mgrid[0:400, 0:400]
_disc = (yy - 200) ** 2 + (xx - 200) ** 2 < 150 ** 2
_shade = (0.15 + 0.85 * (xx - 50) / 300)[..., None] * np.array([0.98, 0.78, 0.40])
_img[_disc] = np.clip(_shade, 0, 1)[_disc]
_lm = R.RJ.look_metrics((_img * 255).astype(np.uint8), mask=_disc)
assert 0.7 < _lm["fill_side"] < 0.8 and abs(_lm["bg_level"] - 0.945) < 0.01 and 35 < _lm["metal_hue"] < 45
assert R.RJ.matrix_check(_lm, "yellow").passed, R.RJ.matrix_check(_lm, "yellow").failures
_grey = np.where(_disc[..., None], _img.mean(-1, keepdims=True), _img)
_lg = R.RJ.look_metrics((_grey * 255).astype(np.uint8), mask=_disc)
assert not R.RJ.matrix_check(_lg, "yellow").passed, "grey 'gold' fails the bar"
_base = {"fill_side": 0.76, "bg_level": 0.94, "metal_hue": 37.0, "metal_sat": 0.5, "metal_contrast": 0.7,
         "dark_share": 0.12, "bright_share": 0.25, "noise": 0.0}
assert not R.RJ.matrix_check({**_base, "metal_sat": 0.25}, "yellow").passed, "the old H1 khaki (sat 0.25) blocks"
_bright = R.RJ.matrix_check({**_base, "bright_share": 0.47}, "yellow")
assert _bright.passed and _bright.values["advisories"], "an uncalibrated bound is an advisory, not a reject (#340)"
assert not R.RJ.matrix_check({**_base, "bg_level": 0.6}, "yellow").passed, "a grey background blocks"
print("render library: OK")
