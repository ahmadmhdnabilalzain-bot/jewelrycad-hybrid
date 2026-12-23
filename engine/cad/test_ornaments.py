"""Run: uv run python engine/cad/test_ornaments.py  (offline, synthetic, a few minutes; CI runs it through
engine/test_cad_ornaments.py)

engine/cad/ornaments.py (FULL-CAD track E, #292): every builder makes one closed, valid OCC solid at the designers'
gauges, with known-answer volumes and spacings; under-floor requests are refused (or become a spec-sheet note).
"""
import os
import sys

# first, before any other import: run from engine/cad, engine/cad/types.py would shadow the stdlib `types`
sys.path[:] = [p for p in sys.path if os.path.abspath(p or ".") != os.path.dirname(os.path.abspath(__file__))]

import math  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # engine/: `cad` as a package (no stdlib shadowing)

import cadquery as cq  # noqa: E402

import cad.ornaments as O  # noqa: E402

G = O.GAUGE
LINE = np.stack([np.linspace(0, 8, 20), np.zeros(20), 0.5 * np.sin(np.linspace(0, 3, 20))], 1)
L_LINE = O.length(LINE)


def one_solid(p, what):
    s = p.shape
    assert s is not None and s.isValid(), f"{what}: a valid solid"
    assert len(s.Solids()) == 1, f"{what}: one piece ({len(s.Solids())})"
    assert s.Volume() > 0, f"{what}: positive volume"
    m = O.to_mesh(s, chord=0.01)
    assert m.is_watertight and abs(m.volume / s.Volume() - 1) < 0.01, f"{what}: its tessellation is closed and true"
    return s


def refused(fn, what):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError(f"{what}: an under-floor request must be refused")


# --- wires ----------------------------------------------------------------------------------------------------
w = O.wire(LINE, 0.6)
s = one_solid(w, "wire")
expect = math.pi * 0.3 ** 2 * L_LINE   # a tube with flat ends
print(f"wire: {s.Volume():.3f} mm³ (expected {expect:.3f})")
assert abs(s.Volume() / expect - 1) < 0.03
refused(lambda: O.wire(LINE, 0.2), "wire Ø0.2")

ring = np.stack([3 * np.cos(np.linspace(0, 2 * np.pi, 40, endpoint=False)),
                 3 * np.sin(np.linspace(0, 2 * np.pi, 40, endpoint=False)), np.zeros(40)], 1)
wc = O.wire(ring, 0.6, closed=True)
s = one_solid(wc, "closed wire")
assert abs(s.Volume() / (math.pi * 0.09 * 2 * math.pi * 3) - 1) < 0.02, "a closed wire is a torus"

pw = O.polywire([(0, 0, 0), (2, 2, 0), (4, 0, 0), (6, 2, 0)], 0.3)
one_solid(pw, "polywire (sharp corners)")

for k in (2, 3):
    r = O.rope(LINE, 0.6, strands=k, ends="cut")
    s = one_solid(r, f"rope {k}")
    m = r.meta
    area = O.rope_section(k, 0.6, m["fuse_mm"])[0]
    from shapely.geometry import Polygon
    a = Polygon(area).area
    print(f"rope {k} strands: {s.Volume():.3f} mm³, section {a:.3f} mm² × {L_LINE:.2f}, overall Ø{m['overall_d']}, "
          f"pitch {m['pitch_mm']}")
    assert abs(s.Volume() / (a * L_LINE) - 1) < 0.08, "rope volume = its section × its length"
    assert 3.0 <= m["pitch_mm"] / 0.6 <= 4.0 and m["in_designer_range"]
    assert m["overall_d"] > 0.6 * 1.5, "the strands sit side by side, fused"
# an open rope ends in collars by default: the square cut's 0.15 wedges (castability p1) are covered
rcap = O.rope(LINE, 0.6, strands=2)
s_ = one_solid(rcap, "capped rope")
assert rcap.meta["ends"] == "cap" and s_.Volume() > O.rope(LINE, 0.6, strands=2, ends="cut").shape.Volume() + 0.5, \
    "two collars added"
rc = O.rope(ring, 0.5, closed=True)
s = one_solid(rc, "closed rope")
assert isinstance(rc.meta["twists"], int) and rc.meta["twists"] >= 1, "a whole number of twists (it meets itself)"
assert abs(O.length(ring, True) / rc.meta["pitch_mm"] / rc.meta["twists"] - 1) < 0.01

t = O.twisted(LINE, 0.6)
s = one_solid(t, "twisted")
assert abs(s.Volume() / (0.36 * L_LINE) - 1) < 0.04, f"twisted square wire volume {s.Volume():.3f}"

wh = O.wheat(LINE)
one_solid(wh, "wheat")
assert wh.meta["grains"] >= 2 * int(L_LINE / (0.55 * 1.2))

# --- beads ----------------------------------------------------------------------------------------------------
mg = O.milgrain(ring, 0.5)
s = one_solid(mg, "milgrain")
L_ring = O.length(ring, True)
pitch = 0.5 - G["milgrain_overlap"]
assert mg.meta["beads"] == round(L_ring / pitch), "beads overlapping 0.05, a whole number round the edge"
assert abs(mg.meta["pitch_mm"] - pitch) < 0.02
small = O.milgrain(ring, 0.3)
assert small.shape is None and "hand milgrain" in small.meta["note"], "under 0.4: a note, never geometry"

gp = O.granule_pyramid(4)
one_solid(gp, "granule pyramid on its plate")
assert gp.meta["granules"] == 10
refused(lambda: O.granules([(0, 0, 0)], 0.3), "granule Ø0.3")

# --- filigree -------------------------------------------------------------------------------------------------
P, info = O.scroll_curve(1.6, G["infill"])
# turns apart: points a full turn along the curve keep ≥ wire + web between centrelines
r = np.linalg.norm(P[:, :2], axis=1)
phi = np.unwrap(np.arctan2(P[:, 1], P[:, 0]))
inner = np.interp(phi[0] + 2 * np.pi, phi, r) if phi[-1] > phi[0] + 2 * np.pi else None
if inner is not None:
    assert r[0] - inner >= G["infill"] + G["web"] - 1e-6, "scroll turns keep a 0.35 web"
one_solid(O.scroll(), "scroll")
fl = O.scroll(flat=True)
s = one_solid(fl, "flat filigree scroll")
assert abs(s.Volume() / (2 * G["infill"] ** 2 * O.length(O.scroll_curve(1.6, G["infill"])[0])) - 1) < 0.05
one_solid(O.s_scroll(), "S-scroll")
refused(lambda: O.scroll_curve(0.5, 0.28), "a scroll too tight for its webs")
fp = O.filigree_panel([(0, 0), (10, 0), (10, 7), (0, 7)])
one_solid(fp, "filigree panel")
# the graded fill (ORNAMENTS.md §2 "filigree fill is sparse": 4 equal scrolls in this panel): large scrolls and
# smaller ones in their gaps, every one held (none dropped), none under the smallest that keeps its webs
assert fp.meta["fill"] == "graded" and fp.meta["scrolls"] >= 10 and fp.meta["scrolls_dropped"] == 0, fp.meta
assert len(fp.meta["sizes_used"]) >= 2 and min(fp.meta["sizes_used"]) >= 1.2 * (G["infill"] + G["web"]), fp.meta
hexp = O.filigree_panel([(0, 0), (10, 0), (10, 7), (0, 7)], fill="hex")
assert fp.meta["scrolls"] >= 2 * hexp.meta["scrolls"], (fp.meta["scrolls"], hexp.meta["scrolls"])
print(f"filigree panel: {fp.meta['scrolls']} scrolls (hex packing {hexp.meta['scrolls']}) Ø{fp.meta['infill_d']} in a "
      f"Ø{fp.meta['frame_d']} frame, radii {fp.meta['sizes_used']}")
oval = [(6 + 6 * math.cos(a), 4 + 4 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 48, endpoint=False)]
fo = O.filigree_panel(oval)
s = one_solid(fo, "oval filigree panel")
frame_v = O.frame_wire(np.c_[np.array(oval), np.zeros(48)], G["outline"]).shape.Volume()
assert s.Volume() > frame_v, "a smooth closed frame survives the fuse with its scrolls (a periodic sweep did not)"

# --- blades ---------------------------------------------------------------------------------------------------
lf = O.leaf()
s = one_solid(lf, "leaf")
assert float(O.blade_outline(np.array([0.98]), 3.0)[0]) >= G["tip"], "the tip is blunted to 0.3"
refused(lambda: O.leaf(thickness=0.4), "a 0.4 blade")
fw = O.flower(5)
one_solid(fw, "flower")
fw2 = O.flower(6, layers=2)
s2 = one_solid(fw2, "two-layer flower")
# the inner ring sits inside and above the outer one (its tips stop short of the outer ring's: no crowding)
m1, m2 = O.to_mesh(fw.shape, chord=0.02), O.to_mesh(s2, chord=0.02)
r1, r2 = (np.hypot(q.vertices[:, 0], q.vertices[:, 1]).max() for q in (m1, m2))
assert abs(r2 - r1) < 0.1, "the outer ring is the one-layer flower's (the inner ring stops inside it)"
assert m2.bounds[1, 2] > m1.bounds[1, 2] + 0.3, "the inner ring stands above the outer"
assert 1 - O.FLOWER_INNER <= 0.72

# --- lattice --------------------------------------------------------------------------------------------------
lp = O.lattice_panel([(0, 0), (10, 0), (10, 7), (0, 7)], "diamond", 2.0)
one_solid(lp, "lattice panel")
assert lp.meta["wires"] >= 4
refused(lambda: O.lattice_panel([(0, 0), (10, 0), (10, 7), (0, 7)], cell=0.6), "lattice openings < 0.5")

# --- engraving ------------------------------------------------------------------------------------------------
blk = cq.Solid.makeBox(10, 6, 2)
curve = np.stack([np.linspace(1, 9, 20), 3 + np.sin(np.linspace(0, 6, 20)), np.full(20, 2.0)], 1)
# FF-12: an open run of beads is one solid at any length (1.0, 1.5, 2.0 mm gave 3, 4, 5 loose beads) ...
for length in (0.5, 1.0, 1.5, 2.0, 3.3, 5.0):
    one_solid(O.milgrain([(0.0, 0.0, 0.0), (length, 0.0, 0.0)], 0.5, closed=False), f"open milgrain {length}")
eg = O.engrave(blk, [curve], width=0.3, depth=0.25)
s = one_solid(eg, "engraved block")
removed = blk.Volume() - s.Volume()
expect = 0.5 * 0.3 * 0.25 * O.length(curve)
print(f"engrave: removed {removed:.3f} mm³ (V groove 0.30 × 0.25: {expect:.3f})")
assert abs(removed / expect - 1) < 0.15
deep = O.engrave(blk, [curve], width=0.3, depth=0.9)
assert "depth 0.9" in deep.meta["note"], deep.meta  # ... and a graver size it cannot cut is said, not swallowed
assert not eg.meta.get("note"), eg.meta
assert deep.meta["depth"] <= 0.3, "never deeper than wide (aspect ≤ 1)"

# --- tessellation and textures ----------------------------------------------------------------------------------
band = (cq.Workplane("XY").circle(10.46).circle(8.66).extrude(4).translate((0, 0, -2))
        .rotate((0, 0, 0), (1, 0, 0), 90).val())
m = O.to_mesh(band, chord=0.01)
assert m.is_watertight and abs(m.volume / band.Volume() - 1) < 0.01
import importlib.util  # noqa: E402
assert importlib.util.find_spec("texture") is not None, "engine/texture.py (PR #233) is on main"
tx, rep = O.textured_mesh(m, [{"kind": "hammered", "region": "outer"}], ring=True, bore_r=8.66, max_faces=900_000)
import texture as TX  # noqa: E402
assert TX.solid_ok(tx) and rep["depth_mm"]["max"] > 0.1
# the texture is a surface layer: the bore stays exact and the band keeps its volume within the hammer's depth
bore_r = np.hypot(tx.vertices[:, 0], tx.vertices[:, 2]).min()
assert abs(bore_r - 8.66) < 0.01, bore_r
assert abs(tx.volume / m.volume - 1) < 0.08, (tx.volume, m.volume)
print(f"textured band: hammered {rep['depth_mm']}, bore r {bore_r:.3f}")

# --- butterfly: plate-walled wings (H3) ------------------------------------------------------------------------
import seats  # noqa: E402
bp, bst, loops = O.butterfly(stone_d=1.0)
bm = seats.manifold_to_trimesh(bp.shape)
assert bm.is_watertight and len(bm.split(only_watertight=False)) == 1, "four wings and the body are one piece"
assert bp.meta["wall_t"] >= 0.8 and abs(bp.meta["pave_wall_t"] - (1.0 + 2 * 0.40)) < 1e-9, bp.meta
assert {s_["wing"] for s_ in bst} == {"+fore", "+hind"} and len(bst) >= 16, len(bst)
for k in ("+fore", "+hind"):   # even pavé: one pitch along each wing, never under 1.05 × the stone
    Q = np.array([s_["position"] for s_ in bst if s_["wing"] == k])
    g = np.linalg.norm(np.diff(Q, axis=0), axis=1)
    assert g.min() >= 1.05 - 1e-6 and g.std() / g.mean() < 0.05, (k, g)
ext = bm.bounds
assert bp.meta["wall_h"] >= 2 * bp.meta["wall_t"] and ext[1, 2] - ext[0, 2] >= bp.meta["wall_h"], \
    "the wings are walls standing on edge, not a flat wire"
Pb = np.array([s_["position"] for s_ in bst])
by0, by1 = -0.45 * bp.meta["half_span"], 0.48 * bp.meta["half_span"]
gap = np.hypot(Pb[:, 0], np.maximum(0, np.abs(Pb[:, 1] - (by0 + by1) / 2) - (by1 - by0) / 2))
assert gap.min() >= O.BUTTERFLY["body_w"] / 2 * 1.15 + 0.5, "no stone cuts into the body (H3's 100 % crop)"
refused(lambda: O.butterfly(wall_t=0.6), "a 0.6 'wall'")
# bent round the finger: the stones' tables face outward (radial), the foot follows the radius
bb, bst2, _ = O.butterfly(stone_d=1.0, bend_r=9.26)
for s_ in bst2:
    q, n = np.asarray(s_["position"]), np.asarray(s_["direction"])
    assert abs(n @ (q * [1, 0, 1]) / np.linalg.norm(q * [1, 0, 1]) - 1) < 1e-6
# in a ring: the intent's butterfly opens the band; the plan seats every stone on one cast body with the bore exact
import design_spec as D  # noqa: E402
from cad import intent as I, plan as PL  # noqa: E402
sb = D.from_dict({"piece": {"category": "ring", "type": "ring.fashion.motif"}, "motifs": ["custom:butterfly"],
                  "shank": {"style": "shank.plain", "width_class": "thin"}, "head": {"style": "head.none_openwork"},
                  "openwork": True, "symmetry": "none",
                  "stones": [{"role": "accent", "shape": "round", "count": 22, "arrangement": "outline",
                              "setting": "pave", "size_rel": 0.06}]})
it = I.design_intent(sb, None, id_mm=17.32)
assert it.element("motif").template == "ornament.butterfly"
assert it.element("shank").params.get("head_open_deg") == O.butterfly_open_deg(17.32)
asm, rep = PL.build(it)
mo = next(p_ for p_ in asm.parts if p_.name == "motif")
seats_part = next(p_ for p_ in asm.parts if p_.name == "motif_seats")
def _centre(r):  # CadQuery workplane or shape, or a manifold3d bead (seats.bead_tess, #380)
    if hasattr(r, "val"):
        return r.val().Center().toTuple()
    if hasattr(r, "Center"):
        return r.Center().toTuple()
    lo_hi = np.asarray(r.bounding_box()).reshape(2, 3)
    return tuple(lo_hi.mean(axis=0))
B = np.array([_centre(r) for r in mo.retainers + seats_part.retainers])
S = np.array([s_.position for s_ in asm.stones()])
held = [(np.linalg.norm(B - q, axis=1) < 0.5 + seats.bead_diameter(1.0) + 0.25).sum() for q in S]
assert min(held) >= 3, f"every pavé stone held by three or more beads (the end stones had one side bare): {held}"
dB = np.linalg.norm(B[:, None] - B[None], axis=2) + np.eye(len(B)) * 9
assert dB.min() > PL.BEAD_SHARE_MM, f"no crowded beads (where the two runs meet): {dB.min():.2f}"
ring = PL.to_mesh(asm)
assert ring.is_watertight and len(ring.split(only_watertight=False)) == 1, "band, risers, wings and beads: one body"
assert abs(2 * np.hypot(ring.vertices[:, 0], ring.vertices[:, 2]).min() - 17.32) < 0.01
top = ring.vertices[np.abs(ring.vertices[:, 0]) < 0.5]
assert not ((top[:, 2] > 8.66) & (top[:, 2] < 8.66 + 0.5)).any(), "no band crosses under the butterfly (a bypass)"
assert len(asm.stones()) == len([s_ for s_ in asm.stones() if s_.setting == "pave"]) >= 16
print(f"butterfly: {len(bst)} pavé on two wings, ring {len(ring.faces)} faces, {ring.volume:.0f} mm³")
print("ornaments: all checks passed")
