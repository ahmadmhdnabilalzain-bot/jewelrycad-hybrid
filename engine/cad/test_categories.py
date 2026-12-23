"""Run: uv run python engine/cad/test_categories.py: the seam another category plugs into (cad.categories). A toy
pendant (a disc with one bezel-set stone, no finger, no shank, id_mm None) goes through the shared path: design, the
coverage of its reading, build, declared bodies, claims, mesh and the stone gate. Nothing on the way may ask for a ring."""
import sys
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import design_spec as D  # noqa: E402
import seats  # noqa: E402
from cad import categories as C, contour as K, content, coverage, heads as H, intent as I, plan, quality as Q  # noqa: E402
from cad.types import Assembly, Part, PlanGap  # noqa: E402

DISC_TOP = 1.5


def reading(findings=()):
    return D.from_dict({
        "piece": {"category": "pendant", "type": "pendant.solitaire"},
        "stones": [{"role": "centre", "shape": "round", "count": 1, "arrangement": "single", "setting": "bezel"}],
        "head": {"style": "head.bezel"}, "findings": [{"type": f} for f in findings]})


def toy_intent(spec, fit, *, id_mm, us_size, karat, overrides, stone_type):
    it = I.DesignIntent(spec.piece.type, None, karat, "yellow", "mirror", category="pendant")
    it.elements = [I.Element("setting", "head", "head.bezel", "heads", {"stone": 5.0}, covers=["head.style"]),
                   I.Element("body", "ornament", "toy.disc", "", params={"apart": bool((overrides or {}).get("apart"))})]
    it.stones = [I.StoneIntent("round", (5.0,), (0.0, 0.0, DISC_TOP + 2.0), (0.0, 0.0, 1.0), group=0, part="setting", setting="bezel")]
    it.counts = coverage.counts(spec, it.stones)
    it.missing = coverage.gaps(spec, it.elements, it.counts)
    return it


def toy_build(d, ref, karat):
    head, _frame = plan.build_centre(d, d["elements"][0], karat)
    disc = K.slab(H.outline("round", 14.0, 14.0), 0.0, DISC_TOP)
    parts = [Part("body", "ornament", disc.translate([30.0, 0, 0]) if d["elements"][1]["params"]["apart"] else disc), head]
    return Assembly(parts, meta={"report": [{"element": "body", "built": "a disc"}]})


@contextmanager
def pendant_row(builder):
    """The pendant row set to `builder` (None: no row) for one test, the real one restored after."""
    real = C.BUILDERS.pop("pendant", None)
    if builder:
        C.BUILDERS["pendant"] = builder
    try:
        yield
    finally:
        C.BUILDERS.pop("pendant", None)
        if real:
            C.BUILDERS["pendant"] = real


@contextmanager
def toy_pendant():
    with pendant_row(C.Builder(f"{__name__}:toy_intent", f"{__name__}:toy_build", on_finger=False)):
        yield


def gap(fn, *words):
    try:
        fn()
    except PlanGap as e:
        assert all(w in str(e) for w in words), e
        return
    raise AssertionError(f"no PlanGap naming {words}")


def test_a_category_plugs_in_without_a_ring():
    with toy_pendant():
        it = I.design_intent(reading(), None, karat=18)
        assert it.id_mm is None and not it.missing, it.missing
        asm, rep = plan.build(it)
        mesh = plan.to_mesh(asm)
    assert (rep["category"], rep["cast_bodies"], rep["stones"], rep["claims"]) == ("pendant", 1, 1, ["head.style"]), rep
    assert mesh.is_watertight and len(mesh.split(only_watertight=False)) == 1
    stones = Q.stone_checks(seats.trimesh_to_manifold(mesh), asm.stones(), expected=1)
    assert stones["pass"], stones["problems"]
    graded = content.check(mesh, asm.stones(), reading(), claims=rep["claims"])
    assert graded["pass"] and not graded["measured"]["ring"], graded["failing"]


def test_a_finding_nobody_builds_is_a_gap():
    with toy_pendant():
        it = I.design_intent(reading(["bail.v_rabbit_ear"]), None, karat=18)
        gap(lambda: plan.build(it), "finding:bail.v_rabbit_ear")


def test_more_solids_than_declared_is_a_gap():
    with toy_pendant():
        asm, _rep = plan.build(I.design_intent(reading(), None, karat=18, overrides={"apart": True}))
        gap(lambda: plan.to_mesh(asm), "2 separate solids", "casts 1")


def test_a_loose_bead_is_a_gap_and_a_crumb_is_not():
    block = K.slab(H.outline("round", 10.0, 10.0), 0.0, 2.0)
    crumb = K.ball(0.3, (0.0, 0.0, 5.0))
    seat = Part("row_seats", "setting", plan._empty(), stones=[plan._placement(
        {"shape": "round", "size_mm": (1.2,), "position": (0.0, 0.0, 4.0), "setting": "pave"})], retainers=[crumb])
    gap(lambda: plan.to_mesh(Assembly([Part("body", "ornament", block), seat])), "row_seats", "touches no metal")
    asm = Assembly([Part("body", "ornament", K.union([block, crumb]))])
    assert len(plan.to_mesh(asm).split()) == 1 and asm.meta["debris_mm3"]


def test_no_builder_no_design():
    with pendant_row(None):
        gap(lambda: I.design_intent(reading(), None, karat=18), "pendant")
    gap(lambda: plan.build({"category": "bracelet", "elements": [], "stones": []}), "bracelet")


if __name__ == "__main__":
    for test in [v for k, v in list(globals().items()) if k.startswith("test_")]:
        test()
        print("ok", test.__name__)
    print("PASS")
