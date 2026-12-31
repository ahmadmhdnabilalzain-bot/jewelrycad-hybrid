"""Self-check for engine/cad/bracelets/station.py: the read station and charm bracelets as finished solids, closed at
the ordered length, held together link by link, bending at their hinges, with every stone in a seat."""
import json
import sys
import time
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))
import castability  # noqa: E402
import design_spec  # noqa: E402
import detail_metrics as DM  # noqa: E402
import export as E
import final_check  # noqa: E402
import joints as J  # noqa: E402
import seats as S  # noqa: E402
from cad import bracelets as K  # noqa: E402
from cad import plan  # noqa: E402
from cad import quality as Q  # noqa: E402
from cad.bracelets import check, station  # noqa: E402

ROUND = K.Gem("station", "round", 4.0, 4.0, 3, "prong", "single")
BEND_DEG = 25.0  # a 12 mm segment on a 55 mm wrist turns about 25 degrees against the next


def reading(file: str, name: str, length_mm: float = 170.0, karat: int = 18) -> K.Design:
    spec = json.loads((ROOT / "analysis/understanding" / file).read_text())["readings"][name]["spec"]
    return K.read(design_spec.from_dict(spec), K.Order(length_mm=length_mm), karat=karat)


def solid_failures(piece: K.Piece) -> list[str]:
    """check.failures without the slow stone sampling."""
    return (check.body_failures(piece) or check.clearance_failures(piece) + check.link_failures(piece)
            + check.size_failures(piece))


def refused(design: K.Design, words: str):
    try:
        station.build(design)
    except K.BraceletError as e:
        assert words in str(e), e
    else:
        raise AssertionError(f"must be refused: {words}")


def verifies(label: str, design: K.Design) -> K.Piece:
    t0 = time.monotonic()
    piece = K.build(design)
    t1 = time.monotonic()
    report = K.verify(piece, design)
    print(f"  {label}: {report} (build {t1 - t0:.1f} s, check {time.monotonic() - t1:.1f} s)")
    return piece


def prints_clean(label: str, piece: K.Piece):
    """The delivered mesh (edges split as in plan.to_mesh) passes the export's STL bar and the printer's detail bar."""
    mesh = S.manifold_to_trimesh(piece.metal().refine_to_length(plan.MAX_EDGE_MM))
    clean, report = E.clean_for_stl(mesh, bodies=len(piece.parts))
    why = E.stl_ok(report["topology"], E.STL_INTEGRITY | {"bodies": len(piece.parts)})
    detail = DM.measure(mesh, stones=piece.stones)  # as cad.quality does: before the STL cleaning
    print(f"  {label}: {len(clean.faces)} faces, detail edge {detail['detail_edge_mm']['p95']} mm, "
          f"turn {detail['turn_surface_deg']} deg")
    fails = why + DM.printer_ready(detail)["fails"]
    assert not fails, f"{label}: {fails}"


def casts_without_feathers(piece: K.Piece):
    """Light holes and hinge leaves meet at full walls: a round hole across a leaf's edge left 0.04 mm feathers."""
    triangles = S.manifold_to_trimesh(piece.metal().refine_to_length(plan.MAX_EDGE_MM)).triangles
    thickness = castability.analyse(triangles, kind=None, scale=1.0)[0]["checks"]["thickness"]
    assert thickness["verdict"] == "pass", thickness["reasons"]
    mesh = S.manifold_to_trimesh(piece.metal())
    holes = final_check.check_narrow_holes(final_check._surface(mesh))
    assert holes.status == final_check.PASS, holes.reason


def names_what_is_bought(piece: K.Piece):
    items = {b["item"]: b for b in piece.bought}
    assert items["cable chain"]["length_mm"] > 0 and "lobster clasp" in items, items


def bends_at_every_hinge(piece: K.Piece):
    """Each segment turns towards the wrist about its pin without touching the one before."""
    pins = [m for n, m in piece.hardware if n.startswith("pin_")]
    assert len(pins) == 4, f"15 stones make 5 rigid groups of 3, got {len(pins)} pins"
    for i, pin in enumerate(pins):
        bb = pin.bounding_box()
        axis = ((bb[0] + bb[3]) / 2, 0.0, (bb[2] + bb[5]) / 2)
        fixed = piece.solid(f"station_{i + 1}") + pin
        for deg in (BEND_DEG / 2, BEND_DEG):
            turned = piece.solid(f"station_{i + 2}").transform(J.base.rotation_about(axis, (0, 1, 0), deg))
            v = J.check.overlap(fixed, turned)
            assert v < J.check.OVERLAP_MM3, f"hinge {i + 1} jams at {deg} degrees: {v:.4f} mm3"


def holds_together_as_one(piece: K.Piece):
    """The declared links reach every body from the first end ring, so end to end nothing hangs on an undeclared
    joint; and a link whose neighbours are gone is found loose."""
    reached, todo = set(), ["ring_a"]
    while todo:
        name = todo.pop()
        reached.add(name)
        todo += [other for pair in piece.links if name in pair for other in pair if other not in reached]
    assert reached == {n for n, _ in (*piece.parts, *piece.hardware)}, "a body is not linked to the rest"
    hardware = [(n, m) for n, m in piece.hardware if n not in ("chain_a_3", "chain_a_5")]
    broken = replace(piece, hardware=hardware, links=[("chain_a_2", "chain_a_4")])
    assert len(check.link_failures(broken)) == 1, "a loose link passed"


def only_the_chain_follows_the_length():
    volumes = set()
    for length in (160.0, 190.0):
        piece = K.build(reading("readings.json", "glbr0020", length))
        assert abs(piece.size_mm - length) <= check.SIZE_TOL and solid_failures(piece) == []
        volumes.add(round(sum(m.volume() for n, m in piece.parts if n.startswith("station_")), 1))
    assert len(volumes) == 1, f"the cast bar changed with the ordered length: {volumes}"


def other_karats():
    for karat in (14, 22):
        for name in ("glbr0020", "H4"):
            bad = solid_failures(K.build(reading("readings.json", name, karat=karat)))
            assert bad == [], (karat, name, bad)


def charms():
    pears = K.Gem("station", "pear", 5.0, 3.0, 2, "prong", "single")
    order = K.Order(length_mm=170.0)
    piece = verifies("stone charms", K.Design("charm", order, (ROUND, pears)))
    assert sum(n.startswith("charm_ring_") for n, _ in piece.hardware) == 5
    names_what_is_bought(piece)
    prints_clean("stone charms", piece)
    prints_clean("disc charm", verifies("disc charm", K.Design("charm", order)))
    refused(K.Design("charm", order, (replace(ROUND, count=40),)), "40 charms")


def cluster_links():
    """CB23, read as a tennis bracelet whose stones sit in clusters. Sampling every stone takes many minutes: one
    whole link is sampled."""
    design = reading("readings_r2.json", "CB23")
    t0 = time.monotonic()
    piece = K.build(design)
    print(f"  CB23: {len(piece.stones)} stones, {piece.notes[1]} (build {time.monotonic() - t0:.1f} s)")
    assert len(piece.stones) == 200 and solid_failures(piece) == [], solid_failures(piece)
    link = piece.solid("station_2")
    lo, hi = link.bounding_box()[0], link.bounding_box()[3]
    stones = [s for s in piece.stones if lo + 1.5 < s.position[0] < hi - 1.5]
    rep = Q.stone_checks(link, stones)
    share = 200 // sum(n.startswith("station_") for n, _ in piece.parts)  # the stones are dealt evenly over the links
    assert rep["pass"] and rep["stones"] in (share, share + 1), (rep["stones"], share, rep["problems"])


def builds_each_cluster_link_once():
    """CB23 repeats a few links: each different one is built once in a bracelet, and none is kept for the next."""
    real, built = station._cluster_link, []
    station._cluster_link = lambda stones, karat: built.append(stones) or real(stones, karat)
    try:
        piece = station.build(reading("readings_r2.json", "CB23"))
    finally:
        station._cluster_link = real
    links = sum(n.startswith("station_") for n, _ in piece.parts)
    assert len(built) == len(set(built)) and built and links > 0, (len(built), len(set(built)), links)


def refusals():
    order = K.Order(length_mm=170.0)
    refused(K.Design("station", order), "no stones")
    refused(K.Design("station", order, (replace(ROUND, count=50),)), "the stones take")


def main():
    bar = verifies("GLBR-0020", reading("readings.json", "glbr0020"))
    names_what_is_bought(bar)
    prints_clean("GLBR-0020", bar)
    casts_without_feathers(bar)
    bends_at_every_hinge(bar)
    holds_together_as_one(bar)
    halos = verifies("H4", reading("readings.json", "H4"))
    holds_together_as_one(halos)
    assert sum(s.setting == "pave" for s in halos.stones) == 48
    only_the_chain_follows_the_length()
    other_karats()
    charms()
    cluster_links()
    builds_each_cluster_link_once()
    refusals()
    prints_clean("H4 at 180 mm", K.build(reading("readings_r2.json", "H4", 180.0)))
    prints_clean("H4", halos)
    print("test_bracelet_station: OK")


if __name__ == "__main__":
    main()
