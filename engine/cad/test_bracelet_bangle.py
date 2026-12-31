"""Self-check for bangles, cuffs and strips (engine/cad/bracelets/bangle*.py), on the finished solids: every family
passes cad.bracelets.verify at the ordered size with exactly the stones that were read; a hinged bangle opens when its
barbs are pressed and is held shut when they are not."""
import json
import resource
import sys
import time
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))
import numpy as np  # noqa: E402

import bracelet as BR  # noqa: E402
import design_spec  # noqa: E402
import joints as J  # noqa: E402
from cad import bracelets as K  # noqa: E402
from cad.bracelets import bangle  # noqa: E402
from cad.bracelets.bangle_hinge import LIP, OPEN_DEG  # noqa: E402
from joints.catches import spring_limit  # noqa: E402

ANALYSIS = ENGINE.parent / "analysis"
R2, V6 = "understanding/readings_r2.json", "understanding/readings_v6.json"
COMPLEX = "bench_complex/readings.json"


def spec(piece_type: str, notes: str = "") -> dict:
    return {"piece": {"category": "bracelet", "type": piece_type}, "stones": [], "openwork": False, "notes": notes}


def reading(file: str, name: str) -> dict:
    r = json.loads((ANALYSIS / file).read_text())["readings"][name]
    return r.get("spec") or r["design_spec"]


def make(raw: dict, order: K.Order, karat: int = 18):
    design = K.read(design_spec.from_dict(raw), order, karat)
    t0 = time.monotonic()
    piece = K.build(design)
    return design, piece, time.monotonic() - t0


def passes(name: str, raw: dict, order: K.Order, size: float, stones: int = 0, karat: int = 18):
    design, piece, built = make(raw, order, karat)
    t0 = time.monotonic()
    report = K.verify(piece, design)
    assert abs(report["size_mm"] - size) < 0.1, f"{name}: measured {report['size_mm']}, ordered {size}"
    assert report["stones"] == stones, f"{name}: {report['stones']} stones, read {stones}"
    missing = [x for x in design.unbuilt if not any(x in n for n in piece.notes)]
    assert not missing, f"{name}: read but not reported: {missing}"
    print(f"  {name}: ok {report} (build {built:.1f} s, check {time.monotonic() - t0:.1f} s)", flush=True)
    return piece


def slip_ons():
    passes("plain slip-on", spec("bracelet.bangle.slip_on"), K.Order(inner_mm=65.0), 65.0)
    passes("twisted slip-on", spec("bracelet.bangle.slip_on", "twisted wire bangle"), K.Order(wrist_mm=165), 66.7)
    piece = passes("pave slip-on X15", reading(V6, "X15"), K.Order(wrist_mm=155), 60.3, 48)
    at = np.array([s.position for s in piece.stones])
    assert (at[:, 2] > 25).all() and abs(at[:, 0].mean()) < 0.5, "the pave patch is not centred on the front"
    try:
        make(spec("bracelet.bangle.slip_on"), K.Order(inner_mm=52.0))
    except K.BraceletError as e:
        assert "hand cannot pass" in str(e), e
    else:
        raise AssertionError("a closed bangle no hand passes must be refused")


def cuffs():
    major = BR.oval_for_wrist(160)[0]
    piece = passes("plain cuff", spec("bracelet.cuff"), K.Order(wrist_mm=160), major)
    V = np.asarray(piece.solid("cuff").to_mesh().vert_properties)[:, :3]
    back = V[V[:, 2] < 0]
    gap = back[back[:, 0] > 0, 0].min() - back[back[:, 0] < 0, 0].max()
    assert 25.0 <= gap <= 35.0, f"cuff gap {gap:.1f} outside 25-35"
    tip = back[back[:, 0] < back[back[:, 0] > 0, 0].min() + 0.2]
    tip = tip[tip[:, 0] > 0]
    assert np.ptp(tip[:, 1]) < 0.6 * np.ptp(V[:, 1]), "the cuff's ends are not rounded"
    passes("pave cuff CB21", reading(COMPLEX, "CB21"), K.Order(inner_mm=60.0), 60.0, 203)


def rotates_and_holds(name: str, raw: dict, order: K.Order, karat: int = 18):
    """Pressed, the top half swings 0..40 deg without touching; released, the barbs stop it and nothing gets out."""
    halves, *_ = bangle.hinged_halves(K.read(design_spec.from_dict(raw), order, karat))
    if karat == 18:                       # hardened. A cast arm cannot spring in 21k or 22k: bench.closures refuses it
        limit, _ = spring_limit('hardened', karat, 'yellow')
        assert halves.strain <= limit, f"{name}: the latch arms take {100 * halves.strain:.2f} %, limit {100 * limit:.2f} %"
    fixed = halves.bottom + halves.pin
    for deg in np.linspace(0.0, OPEN_DEG, 21):
        v = J.check.overlap(fixed, halves.opened(deg))
        assert v <= J.check.OVERLAP_MM3, f"{name}: at {deg:.0f} deg the halves collide by {v:.4f} mm3"
    for deg in (0.2, 0.5, 1.0):  # the barbs run into the wall between their windows and the mouth
        caught = halves.bottom ^ halves.opened(deg, pressed=False)
        for side in (caught.trim_by_plane([0, s, 0], 0.0) for s in (1, -1)):
            box = side.bounding_box()
            assert not side.is_empty() and box[4] - box[1] >= J.MIN_ENGAGE, f"{name}: a barb does not catch at {deg}"
    assert LIP >= J.MIN_ENGAGE
    # the clasp alone, cut off from the hinge
    clasp = J.base.box((0, 100), (-50, 50), (-10, 10))
    box = halves.bottom ^ clasp
    assert J.escape_offset(box, halves.top ^ clasp) is None, f"{name}: the clasp lets go"
    assert J.escape_offset(box, halves.top_pressed ^ clasp, tilts=False) is not None, f"{name}: it never opens"
    print(f"  {name}: opens 0-{OPEN_DEG:.0f} deg pressed, held when released", flush=True)


def hinged():
    major = BR.oval_for_wrist(170)[0]
    braided = spec("bracelet.bangle.hinged", "braided bangle")
    passes("braided hinged", braided, K.Order(wrist_mm=170), major)
    rotates_and_holds("braided hinged", braided, K.Order(wrist_mm=170))
    passes("flush hinged CB20", reading(R2, "CB20"), K.Order(inner_mm=58.0), 58.0, 16)
    rotates_and_holds("flush hinged CB20, 22k", reading(R2, "CB20"), K.Order(inner_mm=54.0), 22)
    passes("station hinged N7", reading(COMPLEX, "N7"), K.Order(wrist_mm=165), BR.OVAL_M[0], 4)


def strips():
    passes("woven strip", spec("bracelet.link", "braided"), K.Order(length_mm=185.0), 185.0)


def refuses_what_it_cannot_set():
    raw = reading(R2, "CB20")
    raw["stones"][0]["setting"] = "channel"
    try:
        make(raw, K.Order())
    except K.BraceletError as e:
        assert "channel" in str(e), e
    else:
        raise AssertionError("a setting without a builder must be refused, not swapped")


def main():
    slip_ons()
    cuffs()
    hinged()
    strips()
    refuses_what_it_cannot_set()
    print(f"test_bracelet_bangle: OK (peak {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024:.0f} MB)")


if __name__ == "__main__":
    main()
