"""Self-check for engine/cad/bracelets.py (track K: bracelet bodies, surfaces, hinge and clasp, intent → plan).
Offline, plain asserts, synthetic only (the designer comparisons live in analysis/track_k).
Run: cd engine/cad && uv run python -P test_bracelets.py"""
import os
import sys

# first, before any other import: run from engine/cad, engine/cad/types.py would shadow the stdlib `types`
sys.path[:] = [p for p in sys.path if os.path.abspath(p or ".") != os.path.dirname(os.path.abspath(__file__))]
import math
import time
from pathlib import Path

import numpy as np
import trimesh

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent)]
from cad import bracelets as K  # noqa: E402
import design_spec as DS  # noqa: E402
import seats  # noqa: E402

COARSE = 0.15  # the crown grid (production 0.06): the checks below do not need the strands' full resolution


def one_body(m, name):
    bodies = m.decompose()
    assert m.status().name == "NoError" and not m.is_empty(), f"{name}: not a solid"
    assert len([b for b in bodies if b.volume() > 0]) == 1, f"{name}: {len(bodies)} bodies"
    tm = seats.manifold_to_trimesh(m)
    tm = trimesh.Trimesh(tm.vertices, tm.faces, process=True)  # welded as an STL reader welds it: no touching seams
    assert tm.is_watertight, f"{name}: not watertight"
    return tm


def test_curves():
    inner = (60.3, 50.8)
    c = K.oval_curve(inner, 3.45)
    per = K.ellipse_perimeter(inner[0] / 2, inner[1] / 2)
    assert abs(c.L - K.neutral_length(per, 6.9)) < 0.05, (c.L, K.neutral_length(per, 6.9))
    assert abs(c.turning(np.array([c.L]))[0] - 2 * math.pi) < 1e-3
    # the strip frame is right-handed after bending: T × B = N (outward)
    P, T, B, N = c.frame(10.0)
    assert np.allclose(np.cross(T, B), N, atol=1e-3)
    assert N @ (P - [0, 0, 0]) > 0, "the crown faces outward"
    # sizes step by a quarter inch of wrist, keeping the designer's aspect
    s, m, l = (K.wrist_oval(z) for z in "SML")
    assert s[0] < m[0] < l[0] and m == (60.3, 50.8) and abs(s[0] / s[1] - m[0] / m[1]) < 0.01


def test_flat_band():
    f = K.Flat(24.0)
    for surface in ("braid", "rope", "plain"):
        b = K.finish(K.solid(K.band_body(f, K.BandSpec(surface=surface), 0.0, 24.0, COARSE)))
        tm = one_body(b, surface)
        ext = tm.extents
        # (+0.15: a weld bead may sit on an end face)
        assert abs(ext[0] - 24.0) < 0.15 and ext[1] <= K.GAUGE["band_w"] + 0.15 and ext[2] <= K.GAUGE["depth"] + 0.15, \
            (surface, ext)
    # the braid: fused strands at the designer's gauge, crossing at the braid angle
    U, S = np.meshgrid(np.linspace(0, 10, 400), np.linspace(0, 10, 400), indexing="ij")
    hc, tau = K.braid_field(U, S, K.GAUGE)
    assert abs(2 * tau.max() - K.GAUGE["strand"]) < 1e-3 and 2 * tau.min() >= K.GAUGE["web"] - 1e-6
    assert 0 <= hc.min() and hc.max() <= K.GAUGE["pillow"] + 1e-6


def test_hinged_bangle():
    t0 = time.time()
    b = K.bangle("M", surface="braid", step=COARSE)
    assert [n for n, _ in b.parts] == ["bangle_top", "bangle_bottom"]
    for n, m in b.parts:
        one_body(m, n)
    for n, m in b.sacrificial:
        assert len(m.decompose()) == 1, n
    # the inner opening: the band's inner face on the oval (rails at the wrist face; runners excluded)
    top = seats.manifold_to_trimesh(b.part("bangle_top"))
    sec = top.section(plane_origin=[0, 0, 0], plane_normal=[0, 1, 0])
    pts = np.asarray(sec.vertices)
    pts = pts[np.abs(pts[:, 0]) < 3]
    assert abs(pts[:, 2].min() - 25.4) < 0.15, pts[:, 2].min()          # the minor semi-axis at the top
    ck = b.checks()
    assert ck["pass"], ck
    assert ck["closed_gap"] >= 0.1 and ck["pin_play_1.0"] >= 0.1 and ck["pin_play_0.8"] >= 0.1
    assert 0.8 <= K.GAUGE["pin"] <= 1.0
    g = b.volume() * 15.5e-3
    assert 18 < g < 30, g                                                   # EE net ≈ 23.6 g
    print(f"hinged bangle: {g:.1f} g net, {b.volume(True) * 15.5e-3:.1f} g with runners, checks {ck} "
          f"({time.time() - t0:.0f} s)")


def test_rigid_pave_and_cuff():
    b = K.bangle("S", kind="rigid", surface="pave", step=COARSE)
    one_body(b.part("bangle"), "rigid pavé")
    assert len(b.stones) > 100 and all(s.setting == "pave" for s in b.stones)
    c = K.bangle("L", kind="cuff", surface="plain", step=COARSE)
    tm = one_body(c.part("cuff"), "cuff")
    assert tm.bounds[0, 2] > -K.wrist_oval("L")[1] / 2 - K.GAUGE["depth"] + 1.0, "the cuff is open at the bottom"


def test_strips_and_links():
    s = K.flat_strip(80.0, surface="curb", ends="box")
    tm = one_body(s.part("strip"), "curb strip")
    assert abs(tm.extents[0] - 80.0) < 0.05 and abs(tm.extents[1] - 17.52) < 0.05, tm.extents
    assert all(b.volume() > 0 for b in s.part("strip").decompose()), "a sealed cavity in the hollow links"
    s = K.flat_strip(None, "M", surface="braid", ends="lobster", step=COARSE)
    one_body(s.part("strip"), "braid strip")
    # the bend allowance: the flat band is exactly as long as the rigid bangle's neutral layer, so bent it closes
    assert abs(s.dims["length"] - K.oval_curve(K.wrist_oval("M"), K.GAUGE["depth"] / 2).L) < 0.05, s.dims
    link = K.oval_link()
    tm = one_body(link.part("link"), "oval link")
    assert abs(tm.extents[1] - 17.7) < 0.05 and 11.5 < tm.extents[0] <= 12.8 and len(link.stones) == 2, tm.extents


def _spec(typ, notes="", techniques=(), findings=(), stones=()):
    return DS.from_dict({"piece": {"category": "bracelet", "type": typ, "subtypes": []}, "styles": [], "motifs": [],
                         "techniques": list(techniques), "stones": list(stones), "symmetry": "mirror",
                         "openwork": False, "metal": {"colour": "yellow"}, "findings": list(findings),
                         "notes": notes, "confidence": 0.9})


def test_intent_plan():
    from cad import intent as I, plan
    sp = _spec("bracelet.bangle.hinged", notes="oval bangle, braided strands, hinged")
    it = I.design_intent(sp, karat=18)
    e = it.elements[0]
    assert e.template == "bracelet.bangle_hinged" and e.params["surface"] == "braid", e
    assert K.read_spec(_spec("bracelet.link", notes="flat curb strip"))["surface"] == "curb"
    assert K.read_spec(_spec("bracelet.bangle.slip_on", techniques=["twisted_wire.rope"]))["body"] == "bangle_rigid"
    assert K.read_spec(_spec("bracelet.cuff"))["surface"] == "plain"
    e.params["step"] = COARSE
    it.elements[0].params.update({"size": "M"})
    asm, rep = plan.build(it.to_dict() | {"elements": [dict(it.to_dict()["elements"][0])]})
    assert rep["parts"] == ["bangle_top", "bangle_bottom"], rep
    assert rep["report"][1]["checks"]["pass"], rep["report"]


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            t = time.time()
            fn()
            print(f"ok {name} ({time.time() - t:.1f} s)")
