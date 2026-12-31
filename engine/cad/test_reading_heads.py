"""Self-check of the heads a reading names (cad.reading_heads, brief 17): each builds in a whole ring and on a flat
pendant plate, as one closed body with every stone seated and held, and castable. No network.

    cd engine/cad && uv run python test_reading_heads.py
"""
import os
import sys

# first, before any other import: run from engine/cad, engine/cad/types.py would shadow the stdlib `types`
sys.path[:] = [p for p in sys.path if os.path.abspath(p or ".") != os.path.dirname(os.path.abspath(__file__))]

import json
import re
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
RINGS = {"rg180": 7, "ring008": 16, "rg190": 1, "rg230": 1, "rg193": 7, "rg154": 12, "rg168": 11}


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
    head = reading_heads.design(spec.head.style, reading_heads.HeadContext(spec, rec, {"r0": 0.0, "tt": PLATE_MM}, [], 18))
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


def test_a_head_without_its_band_names_the_band_and_builds_no_ring():
    spec = reading("rg168")
    spec.shank.style = "custom:no_such_band"
    it = I.design_intent(spec, None, us_size=7)
    assert "shank.style" in {m["key"] for m in it.missing}, it.missing
    assert any(e.template == eye_halo.EYE_HALO for e in it.elements), "not its own head"
    try:
        plan.build(it)
    except PlanGap as gap:
        assert "shank.style" in str(gap), gap
    else:
        raise AssertionError("a ring was built without its band")


def test_heads_of_one_style_are_told_apart_by_their_motif():
    for key in ("rg154", "rg190", "rg230", "rg193"):
        spec = reading(key)
        spec.motifs = ["motif.wave"]  # a motif none of these heads draws
        context = reading_heads.HeadContext(spec, R.recommend(spec, us_size=7), {"r0": 0.0, "tt": PLATE_MM}, [], 18)
        assert reading_heads.design(spec.head.style, context) is None, f"{key}: a head drew a motif it does not know"


def test_motifs_are_open_through():
    windows = motif_heads._petal().genus()
    assert windows == 1, f"a star petal has its rhombus window, found {windows}"
    openings = motif_heads._leaf("leaf").genus()
    veins = len(motif_heads.GINKGO_LEAF["veins_deg"])
    assert openings >= veins - 1, f"{openings} openings in a ginkgo leaf of {veins} veins"


def test_old_path_heads_are_marked():
    """agent/METHOD.md names every module of the old path, so no one takes a training piece's head for a general one;
    nothing the workbench builds with imports the heads it marks."""
    method = (ENGINE.parent / "agent" / "METHOD.md").read_text(encoding="utf-8")
    table = method.split("**Old path, not for the workbench.**")[1].split("\n## ")[0]
    marked = ("motif_heads", "eye_head", "eye_halo", "dome", "rosette", "reading_heads", "clusters", "side_stones",
              "band_field", "blend", "intent", "plan", "fit", "coverage", "content", "compare", "categories", "isolate",
              "rows")
    assert all(f"`{m}`" in table for m in marked), [m for m in marked if f"`{m}`" not in table]
    assert motif_heads.__doc__.startswith("Old path, not for the workbench")
    heads_only = marked[:marked.index("intent")]
    users = [*(ENGINE / "bench").rglob("*.py"), *(ENGINE.parent / "agent" / "pieces").rglob("*.py")]
    imports = re.compile(rf"^\s*(?:from cad import [^#\n]*\b|from cad\.|import cad\.)(?:{'|'.join(heads_only)})\b", re.M)
    assert not [str(f) for f in users if imports.search(f.read_text(encoding="utf-8"))]


def test_the_toi_et_moi_page():
    """The heads page's two-head example runs as written: one body, both stones held."""
    section = (ENGINE.parent / "agent" / "skills" / "heads.md").read_text(encoding="utf-8").split("## Two heads on")[1]
    seen = {}
    exec(section.split("```python\n")[1].split("```")[0], seen)
    assert seen["report"]["pass"], seen["report"]["problems"][:3]
    assert seen["mesh"].is_watertight and sum(b.volume() > 1e-3 for b in seen["metal"].decompose()) == 1


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
