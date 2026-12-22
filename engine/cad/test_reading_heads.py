"""Self-check of the heads a reading names (cad.reading_heads, brief 17): each builds in a whole ring and on a flat
pendant plate, as one closed body with every stone seated and held, and castable. No network.

    cd engine/cad && uv run python test_reading_heads.py
"""
import os
import sys

# first, before any other import: run from engine/cad, engine/cad/types.py would shadow the stdlib `types`
sys.path[:] = [p for p in sys.path if os.path.abspath(p or ".") != os.path.dirname(os.path.abspath(__file__))]

import json
import time
import warnings
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ENGINE.parent), str(ENGINE)]
warnings.filterwarnings("ignore", category=RuntimeWarning)

import manifold3d as m3d  # noqa: E402

import design_spec as D  # noqa: E402
import recommend as R  # noqa: E402
from cad import intent as I  # noqa: E402
from cad import eye_halo, motif_heads, plan, quality, reading_heads  # noqa: E402
from cad.types import Assembly, Part, PlanGap  # noqa: E402

READINGS = ENGINE.parent / "analysis" / "understanding" / "readings.json"
US_SIZES = (4, 7, 12)
PLATE_MM = 1.2       # the flat pendant plate a head is tried on
PLATE_MARGIN_MM = 1.5

# recorded ring reading -> the stones its finished piece holds
RINGS = {"rg180": 7, "ring008": 16, "rg190": 1, "rg230": 1, "rg193": 7, "rg154": 12}
# readings whose head builds, but whose band does not yet: tried on a plate only, until the band does (move to RINGS)
PLATE_ONLY = {"rg168": 11}
BAND_GAPS = {"rg168": {"shank.style", "motif:custom:eye", "openwork"}}  # the crossover strands, which frame the eye


def reading(key: str):
    entry = json.loads(READINGS.read_text(encoding="utf-8"))["readings"][key]
    return D.from_dict(entry.get("spec", entry))


def check_solid(name: str, asm: Assembly, stones: int) -> str:
    """One closed body, every stone seated and held, castable."""
    mesh = plan.to_mesh(asm)  # the delivered metal, as the job makes it
    assert mesh.is_watertight, f"{name}: the metal is not closed"
    bodies = len(mesh.split(only_watertight=False))
    assert bodies == 1, f"{name}: {bodies} bodies, one is cast"
    held = quality.stone_checks(asm.union(), asm.stones(), expected=stones)
    assert held["pass"] and held["stones"] == stones, f"{name}: {held['stones']} stones, {held['problems'][:6]}"
    gauges = quality.gauge_check(mesh, "ring", 18)
    assert gauges["pass"], f"{name}: castability {gauges}"
    return f"{held['stones']} stones, {mesh.volume:.0f} mm3, castability {gauges['verdict']}"


def whole_ring(key: str, us: int) -> str:
    spec = reading(key)
    it = I.design_intent(spec, None, us_size=us)
    assert not it.missing, f"{key} US {us}: {it.missing}"
    asm, _ = plan.build(it)
    return check_solid(f"{key} US {us}", asm, RINGS[key])


def on_plate(key: str) -> str:
    """The same head on a flat plate, as a pendant carries it: no finger, no band."""
    spec = reading(key)
    spec.openwork = False  # a plate has no shoulders to open
    rec = R.recommend(spec, us_size=7)
    head = reading_heads.design(spec.head.style, reading_heads.HeadContext(spec, rec, {"r0": 0.0, "tt": PLATE_MM}, []))
    d = {"elements": [], "stones": json.loads(json.dumps([vars(s) for s in head.stones]))}
    across, along = (v / 2 + PLATE_MARGIN_MM for v in head.footprint)
    plate = Part("plate", "gallery", m3d.Manifold.cube([2 * across, 2 * along, PLATE_MM]).translate([-across, -along, 0]))
    asm = Assembly().add(plate)
    for e in head.elements:
        asm.add(*reading_heads.builder_of(e.template)(d, vars(e), 18))
    # the head's own stones: a ring's pave stays on its band
    return check_solid(f"{key} on a plate", asm, len(head.stones))


def test_every_head_in_a_whole_ring_and_on_a_plate():
    for key in RINGS:
        for us in US_SIZES:
            t = time.time()
            print(f"  {key} US {us}: {whole_ring(key, us)} ({time.time() - t:.1f} s)")
        print(f"  {key} on a plate: {on_plate(key)}")
    for key in PLATE_ONLY:
        t = time.time()
        print(f"  {key} on a plate: {on_plate(key)} ({time.time() - t:.1f} s)")


def test_a_head_without_its_band_names_the_band_and_builds_no_ring():
    for key, gaps in BAND_GAPS.items():
        for us in US_SIZES:
            it = I.design_intent(reading(key), None, us_size=us)
            assert {m["key"] for m in it.missing} == gaps, f"{key} US {us}: {it.missing}"
            assert any(e.template == eye_halo.EYE_HALO for e in it.elements), f"{key} US {us}: not its own head"
            try:
                plan.build(it)
            except PlanGap as gap:
                assert "shank.style" in str(gap), f"{key} US {us}: {gap}"
            else:
                raise AssertionError(f"{key} US {us}: a ring was built without its band")


def test_heads_of_one_style_are_told_apart_by_their_motif():
    for key in ("rg154", "rg190", "rg230", "rg193"):
        spec = reading(key)
        spec.motifs = ["motif.wave"]  # a motif none of these heads draws
        context = reading_heads.HeadContext(spec, R.recommend(spec, us_size=7), {"r0": 0.0, "tt": PLATE_MM}, [])
        assert reading_heads.design(spec.head.style, context) is None, f"{key}: a head drew a motif it does not know"


def test_motifs_are_open_through():
    windows = motif_heads._petal().genus()
    assert windows == 1, f"a star petal has its rhombus window, found {windows}"
    openings = motif_heads._leaf("leaf").genus()
    veins = len(motif_heads.GINKGO_LEAF["veins_deg"])
    assert openings >= veins - 1, f"{openings} openings in a ginkgo leaf of {veins} veins"


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
