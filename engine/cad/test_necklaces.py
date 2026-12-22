"""Run: uv run python engine/cad/test_necklaces.py: every kind of necklace on its finished solids: closed named parts
apart on the tray, the ordered length, stones held, joints that hold and turn, the bought list; then necklaces broken on
purpose, which the checks must name; orders that must be refused; and the way from a reading through cad.categories."""
import resource
import sys
import time
from contextlib import contextmanager
from dataclasses import replace
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import design_spec as D  # noqa: E402
import manifold3d as m3d  # noqa: E402
import numpy as np  # noqa: E402
from cad import categories as C, intent as I, necklaces as N, plan  # noqa: E402
from cad.bracelets.model import Gem  # noqa: E402
from cad.types import PlanGap  # noqa: E402


def gem(size, count=1, setting="prong"):
    return Gem("centre", "round", size, size, count, setting, "single")


def plate(width, height, thick=1.5):
    solid = m3d.Manifold.cube([width, height, thick], True)
    return N.Casting(solid, left=(-width / 2, height / 2 - 2, 0), right=(width / 2, height / 2 - 2, 0))


def sculpted():
    """A lumpy solid with attachment points of unequal height, as a sculpted centre comes in."""
    lumps = [m3d.Manifold.sphere(r, 64).translate(p) for r, p in
             ((7, (0, -4, 0)), (5, (-7, 0, 0)), (5, (7, 1, 0)), (3, (0, -11, 2)))]
    return N.Casting(m3d.Manifold.batch_boolean(lumps, m3d.OpType.Add), left=(-12, 0, 0), right=(12, 1, 0))


DISC = N.Casting(m3d.Manifold.cylinder(1.5, 8, 8, 96))
ORDERS = {
    "pendant": N.Order("pendant", 450, gems=(gem(6),)),
    "pendant on a ring": N.Order("pendant", 500, parts=(DISC,), bail="jump_ring"),
    "pendant, cast chain": N.Order("pendant", 420, parts=(DISC,), chain=N.ChainSpec("curb", cast=True)),
    "y": N.Order("y", 450, gems=(gem(4, setting="bezel"), gem(6)), drop_mm=50),
    "station": N.Order("station", 450, gems=(gem(3, 7, "bezel"),)),
    "riviere": N.Order("riviere", 400, gems=(gem(5),), end_mm=3),
    "tennis": N.Order("riviere", 360, gems=(gem(3),)),
    "bib": N.Order("bib", 420, parts=(plate(18, 10), sculpted(), plate(18, 10))),
    "name": N.Order("name", 420, text="Sara"),
    "beads": N.Order("beads", 450, beads=N.Beads("pearl", 8, 5, 2)),
}


@lru_cache(maxsize=1)  # the last one only: they are large
def built(what):
    return N.assemble(ORDERS[what])


def bought(n, item):
    return sum(line["qty"] for line in n.findings if line["item"] == item)


def check_kind(what, parts=None, stones=0):
    """The module's own proof, then what can be seen without it: the tray, the length and the list."""
    n = built(what)
    bad = N.failures(n)
    assert not bad, bad
    names = [name for name, _ in n.parts]
    assert len(set(names)) == len(names) and (parts is None or sorted(names) == sorted(parts)), names
    assert all(m.status() == m3d.Error.NoError and m.volume() > 0 and len(m.decompose()) == 1 for _, m in n.parts)
    assert len(m3d.Manifold.batch_boolean([m for _, m in n.parts], m3d.OpType.Add).decompose()) == len(names)
    assert min(m.bounding_box()[2] for _, m in n.parts) > -1e-4  # on the tray
    assert len(n.stones) == stones and {s.extra["part"] for s in n.stones} <= set(names)
    assert not any(b.cast and b.name not in names or not b.cast and b.name in names for b in n.assembled)

    assert abs(n.length_mm - n.ordered_mm) <= N.LENGTH_TOL, n.length_mm
    run = [b.solid.bounding_box() for b in n.assembled if b.follows is None]
    reach = max(b[3] for b in run) - min(b[0] for b in run)  # drawn, tip to tip: the loops and the slack in it
    print(f"    {what}: {n.length_mm:.2f} of {n.ordered_mm} mm, {reach:.1f} drawn, {len(names)} cast, {stones} stones")
    if not any(b.chain and b.cast for b in n.assembled):
        assert -4 < reach - n.length_mm < 4, reach
    assert bought(n, "lobster clasp") == 1 and all(line["qty"] > 0 and line["spec"] for line in n.findings)
    return n


def test_pendant():
    n = check_kind("pendant", ["pendant"], 1)
    assert bought(n, "cable chain") == 1 and n.encloses[0][0] == "pendant"
    n = check_kind("pendant on a ring", ["pendant"])
    assert n.encloses[0][0] == "pendant_ring" and bought(n, "jump ring") == 4  # two ends, the clasp's, the bail's
    n = check_kind("pendant, cast chain")
    assert bought(n, "curb chain") == 0 and len(n.parts) > 50  # its links are cast, not bought


def test_y():
    n = check_kind("y", ["junction", "drop"], 2)
    assert abs(n.drop_mm - 50) <= N.LENGTH_TOL and bought(n, "cable chain") == 3, n.drop_mm


def test_station():
    n = check_kind("station", [f"station_{i}" for i in range(1, 8)], 7)
    at = [(b[0] + b[3]) / 2 for b in (n.body(f"station_{i}").solid.bounding_box() for i in range(1, 8))]
    assert np.ptp(np.diff(at)) < 0.01 and bought(n, "cable chain") == 8, np.diff(at)


def test_riviere():
    n = check_kind("riviere", stones=len(built("riviere").parts))
    sizes = [round(b.stones[0].dims[0], 2) for b in n.assembled if b.stones]
    assert sizes == sizes[::-1] and max(sizes) == 5 and sizes[0] == 3 and all(
        a <= b for a, b in zip(sizes, sizes[1:len(sizes) // 2])), sizes
    assert abs(n.length_mm - 400) < 0.01 and len(n.turns) == len(sizes) - 1
    n = check_kind("tennis", stones=len(built("tennis").parts))
    assert {round(b.stones[0].dims[0], 2) for b in n.assembled if b.stones} == {3.0}


def test_bib():
    n = check_kind("bib", ["section_1", "section_2", "section_3"])
    assert len(n.turns) == 2 and bought(n, "cable chain") == 2


def test_name():
    n = check_kind("name", ["name"])
    assert n.body("name").solid.bounding_box()[5] - n.body("name").solid.bounding_box()[2] < 2  # it faces front


def test_beads():
    n = check_kind("beads", ["cap_a", "cap_b", "spacer_1", "spacer_2"])
    row = [r for r in n.stringing if r["item"] == "pearl"]
    assert [r["no"] for r in n.stringing] == list(range(1, len(n.stringing) + 1))
    assert len(row) == bought(n, "pearl") and abs(n.length_mm - 450) < 0.01 and bought(n, "bead thread") == 1
    assert row[0]["size_mm"] == 5 and max(r["size_mm"] for r in row) == 8


def test_worn_is_a_closed_round():
    for what in ("bib", "beads"):
        n = built(what)
        bodies = N.worn(n)
        cast = {b.name: b.solid.volume() for b in bodies if b.cast}
        assert all(abs(cast[name] - m.volume()) < 1e-3 * m.volume() for name, m in n.parts)
        first, last = bodies[0].solid, next(b.solid for b in bodies if b.name == "clasp")
        assert float(first.min_gap(last, 5.0)) < 2.0, what


def broken(what, name, tool):
    """The necklace with a tool cut out of one of its assembled bodies."""
    n = built(what)
    old = n.body(name)
    cut = max((old.solid - tool).decompose(), key=lambda m: m.volume())
    return replace(n, assembled=[replace(b, solid=cut) if b is old else b for b in n.assembled])


def block(x0, x1, y0=-50, y1=50):
    return m3d.Manifold.cube([float(x1 - x0), float(y1 - y0), 100.0]).translate([float(x0), float(y0), -50.0])


def faults(n, *words):
    bad = N.failures(n)
    assert any(all(w in b for w in words) for b in bad), (words, bad)


def test_broken_ones_are_named():
    b = built("name").body("name").solid.bounding_box()
    faults(broken("name", "name", block(b[0] - 1, b[0] + 1.5)), "holds", "name", "come apart")  # the eye cut open
    b = built("pendant").body("pendant").solid.bounding_box()
    faults(broken("pendant", "pendant", block(b[0], b[3], b[4] - 1.0, b[4] + 1)), "pendant is not closed round")
    b = built("beads").body("thread").solid.bounding_box()
    faults(broken("beads", "thread", block(b[0] - 1, b[0] + 1.2)), "holds", "cap_a", "thread")  # its end knot gone
    b = built("riviere").body("link_005").solid.bounding_box()
    faults(broken("riviere", "link_005", block(b[3] - 1.2, b[3] + 1)), "holds", "link_005 and link_006")
    n = built("station")
    faults(replace(n, ordered_mm=460), "length", "460")
    moved = [replace(s, position=tuple(np.add(s.position, (0, 0, 3)))) if s is n.stones[2] else s for s in n.stones]
    faults(replace(n, stones=moved), "stone", "station_3")
    n = built("bib")
    faults(replace(n, parts=[*n.parts, n.parts[0]]), "share a name")
    tall = replace(plate(18, 40), left=(-9, -18, 0), right=(9, -18, 0))  # stands up over its eyes: jams round a neck
    faults(N.assemble(N.Order("bib", 420, parts=(tall, tall))), "turn", "section_1 and section_2")


def refused(order, *words):
    try:
        N.assemble(order)
    except N.NecklaceError as e:
        assert all(w in str(e) for w in words), e
        return
    raise AssertionError(f"built {order}")


def test_bad_orders_are_refused_by_name():
    refused(N.Order("choker"), "choker")
    refused(N.Order("pendant", float("nan"), gems=(gem(5),)), "pendant", "nan")
    refused(N.Order("pendant", 450), "pendant", "0 parts")
    refused(N.Order("pendant", 450, parts=(DISC,), gems=(gem(5),)), "1 parts and 1 gems")
    refused(N.Order("station", 80, gems=(gem(4, 9),)), "station", "too short")
    refused(N.Order("y", 450, gems=(gem(4), gem(6))), "y", "drop_mm")
    refused(N.Order("y", 450, gems=(gem(4), gem(6)), drop_mm=5), "y", "drop_chain", "too short")
    refused(N.Order("bib", 420, parts=(DISC, DISC)), "section_1", "left attachment")
    refused(N.Order("bib", 420, parts=(plate(18, 10),)), "bib", "1 section")
    two = replace(DISC, solid=DISC.solid + DISC.solid.translate([30, 0, 0]), left=(-8, 0, 0), right=(38, 0, 0))
    refused(N.Order("name", 420, parts=(two,)), "name", "2 bodies")
    refused(N.Order("name", 420, parts=(replace(DISC, left=(-14, 0, 0), right=(8, 0, 0)),)), "name", "does not reach")
    refused(N.Order("name", 420), "name", "neither")
    refused(N.Order("riviere", 400, gems=(gem(5),), end_mm=6), "riviere", "6")
    refused(N.Order("riviere", 400, gems=(gem(4, setting="bezel"),)), "riviere", "bezel")
    refused(N.Order("station", 400, gems=(gem(4, setting="pave"),)), "round", "pave")
    refused(N.Order("beads", 450), "beads", "item")
    refused(N.Order("beads", 450, beads=N.Beads("pearl", 6, 8)), "end bead 8")
    refused(N.Order("name", 420, text="Sara", chain=N.ChainSpec("spaghetti")), "spaghetti")
    refused(N.Order("name", 420, text="Sara", clasp="hook"), "hook")


@contextmanager
def necklace_row():
    """The row this module asks for in cad.categories.BUILDERS, for one test."""
    real = C.BUILDERS.get("necklace")
    C.BUILDERS["necklace"] = C.Builder("cad.necklaces:design", "cad.necklaces:build", on_finger=False,
                                       sized_by_order=True, needs_sketch=False)
    try:
        yield
    finally:
        C.BUILDERS.pop("necklace")
        if real:
            C.BUILDERS["necklace"] = real


def reading(ptype="pendant.drop", stones=(), findings=(), notes="", subtypes=()):
    return D.from_dict({"piece": {"category": "necklace", "type": ptype, "subtypes": list(subtypes)},
                        "stones": list(stones), "findings": [{"type": f} for f in findings], "notes": notes})


def row_of(count, arrangement, setting):
    return {"role": "centre", "shape": "round", "count": count, "arrangement": arrangement, "setting": setting}


def test_a_reading_becomes_a_necklace():
    cases = {
        "station": reading(stones=[row_of(5, "station", "bezel")], findings=["chain.cable", "clasp.lobster"],
                           notes="five station necklace"),
        "riviere": reading(stones=[row_of(60, "row", "prong")], findings=["clasp.lobster"], notes="tennis necklace"),
        "name": reading(notes='name necklace "Mia"', findings=["chain.rolo"]),
        "beads": reading(notes="pearl strand"),
        "y": reading("necklace.lariat", [
            row_of(1, "single", "prong"), {**row_of(1, "single", "bezel"), "role": "side"}]),
        "pendant": reading("pendant.solitaire", [row_of(1, "single", "prong")], ["chain.cable", "clasp.lobster"]),
    }
    with necklace_row():
        for kind, spec in cases.items():
            assert N.kind_of(spec) == kind, (kind, N.kind_of(spec))
            it = I.design_intent(spec, None, karat=18, order={"length_mm": 420})
            assert it.category == "necklace" and it.id_mm is None, kind
            assert not it.missing, (kind, it.missing)
            asm, rep = plan.build(it)
            mesh = plan.to_mesh(asm)
            assert mesh.is_watertight and len(mesh.split(only_watertight=False)) == it.cast_bodies, kind
            line = next(r for r in asm.meta["report"] if r["element"] == N.ELEMENT)
            assert abs(line["length_mm"] - 420) <= N.LENGTH_TOL, line
            assert any(b["item"] == "lobster clasp" for b in asm.meta["bought"]), kind
        assert N.kind_of(reading(notes="a pearl drop in a beaded bezel collar")) == "pendant"
        for spec, word in ((reading(notes="a bib"), "sections"), (reading(notes="name necklace"), "no text"),
                           (reading(notes="station necklace"), "no stones")):
            try:
                I.design_intent(spec, None, karat=18, order={"length_mm": 420})
            except PlanGap as e:
                assert word in str(e), e
            else:
                raise AssertionError(f"designed {word}")


if __name__ == "__main__":
    start = time.time()
    only = sys.argv[1:]
    for test in [v for k, v in list(globals().items()) if k.startswith("test_") and (not only or k in only)]:
        t = time.time()
        test()
        print(f"ok {test.__name__} {time.time() - t:.1f} s", flush=True)
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    print(f"PASS in {time.time() - start:.0f} s, peak memory {peak:.0f} MB")
