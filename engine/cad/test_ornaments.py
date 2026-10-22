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

import numpy as np  # noqa: E402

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
    r = O.rope(LINE, 0.6, strands=k)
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
assert fp.meta["scrolls"] >= 1
print(f"filigree panel: {fp.meta['scrolls']} scrolls Ø{fp.meta['infill_d']} in a Ø{fp.meta['frame_d']} frame")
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
one_solid(fw2, "two-layer flower")

# --- lattice --------------------------------------------------------------------------------------------------
lp = O.lattice_panel([(0, 0), (10, 0), (10, 7), (0, 7)], "diamond", 2.0)
one_solid(lp, "lattice panel")
assert lp.meta["wires"] >= 4
refused(lambda: O.lattice_panel([(0, 0), (10, 0), (10, 7), (0, 7)], cell=0.6), "lattice openings < 0.5")

# --- engraving ------------------------------------------------------------------------------------------------
blk = cq.Solid.makeBox(10, 6, 2)
curve = np.stack([np.linspace(1, 9, 20), 3 + np.sin(np.linspace(0, 6, 20)), np.full(20, 2.0)], 1)
eg = O.engrave(blk, [curve], width=0.3, depth=0.25)
s = one_solid(eg, "engraved block")
removed = blk.Volume() - s.Volume()
expect = 0.5 * 0.3 * 0.25 * O.length(curve)
print(f"engrave: removed {removed:.3f} mm³ (V groove 0.30 × 0.25: {expect:.3f})")
assert abs(removed / expect - 1) < 0.15
deep = O.engrave(blk, [curve], width=0.3, depth=0.9)
assert deep.meta["depth"] <= 0.3, "never deeper than wide (aspect ≤ 1)"

# --- tessellation and textures ----------------------------------------------------------------------------------
band = (cq.Workplane("XY").circle(10.46).circle(8.66).extrude(4).translate((0, 0, -2))
        .rotate((0, 0, 0), (1, 0, 0), 90).val())
m = O.to_mesh(band, chord=0.01)
assert m.is_watertight and abs(m.volume / band.Volume() - 1) < 0.01
import importlib.util  # noqa: E402
if importlib.util.find_spec("texture") is not None:
    tx, rep = O.textured_mesh(m, [{"kind": "hammered", "region": "outer"}], ring=True, bore_r=8.66, max_faces=900_000)
    import texture as TX  # noqa: E402
    assert TX.solid_ok(tx) and rep["depth_mm"]["max"] > 0.1
    print(f"textured band: hammered {rep['depth_mm']}")
else:  # engine/texture.py lands with PR #233; this check runs from then on (the guard goes with that merge)
    print("textured_mesh: engine/texture.py is not on this base yet (PR #233); checked once it is")
print("ornaments: all checks passed")
