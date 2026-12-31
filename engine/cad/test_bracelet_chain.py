"""Curb and cable link bracelets on the finished solids: the order's length pulled taut, one body per link, clearance, links that
cannot separate, stones in seats. Run: cd engine && uv run python cad/test_bracelet_chain.py"""
import resource
import sys
import tempfile
import time
from dataclasses import replace
import functools
from pathlib import Path
from types import SimpleNamespace

import manifold3d as m3d
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import design_spec as DS  # noqa: E402
import detail_metrics  # noqa: E402
import export  # noqa: E402
import final_check  # noqa: E402
import joints as J  # noqa: E402
import seats  # noqa: E402
import weight  # noqa: E402
from bench import checklist  # noqa: E402
from cad import bracelets as K  # noqa: E402
from cad import quality  # noqa: E402
from cad.bracelets import chain, check, ends  # noqa: E402

KINDS = ("curb", "cable")


def design(kind, length=None, karat=18, gems=()):
    spec = DS.from_dict({"piece": {"category": "bracelet", "type": "bracelet.link"}, "notes": f"{kind} chain"})
    read = K.read(spec, K.Order(length_mm=length), karat=karat)
    assert read.kind == kind, read
    return K.Design(kind, read.order, gems, karat)


def linking_number(a, b) -> float:
    """Gauss linking integral of two closed polylines: +-1 for two links of a chain, 0 for two apart."""
    da, db = np.roll(a, -1, 0) - a, np.roll(b, -1, 0) - b
    r = (a + da / 2)[:, None] - (b + db / 2)[None]
    cross = np.cross(da[:, None], db[None])
    return float(((r * cross).sum(-1) / np.linalg.norm(r, axis=-1) ** 3).sum() / (4 * np.pi))


def holds_alone(a, b) -> bool:
    """b cannot be taken off a, with nothing else there to help."""
    return J.escape_offset(a, b, reach=12.0, tilts=False) is None


def centrelines_are_linked():
    """With the wires disjoint (check.clearance), linked axes prove no motion at all separates two neighbours."""
    for kind in KINDS:
        link = chain.scaled(kind, 18)
        a = chain.centreline(link)
        turn = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]]) if link.upright_every_other else np.eye(3)
        near = linking_number(a, chain.centreline(link) @ turn.T + [link.pitch, 0, 0])
        far = linking_number(a, chain.centreline(link) + [2 * link.pitch, 0, 0])
        assert abs(abs(near) - 1) < 0.05, (kind, "neighbours are not linked", near)
        assert abs(far) < 0.05, (kind, "links two apart are linked", far)


def neighbours_cannot_separate():
    for kind in KINDS:
        piece = chain.build(design(kind))
        links = [m for _, m in piece.parts]
        for i in (0, 1, 2, len(links) - 2):
            assert holds_alone(links[i], links[i + 1]), f"{kind}: link {i + 1} comes off link {i}"
        # the same search must see two links that are not linked come apart
        assert not holds_alone(links[1], links[2].translate([chain.scaled(kind, 18).pitch, 0, 0])), kind
        broken = K.Piece(kind, piece.parts[:3], piece.size_mm, piece.target_mm, links=[("link_000", "link_002")])
        assert check.link_failures(broken), f"{kind}: check.py let two unlinked links pass"


def pulled_taut(piece, karat) -> float:
    """The closed length of the finished piece laid out and pulled straight, measured here without the builder: each
    link is drawn along +X in 0.01 mm steps until it meets the one before, then nothing may overlap."""
    taut = [piece.parts[0][1]]
    shift, step = 0.0, 0.01
    for (_, before), (name, link) in zip(piece.parts, piece.parts[1:]):
        k = 0
        while (before ^ link.translate([(k + 1) * step, 0, 0])).volume() <= check.OVERLAP_MM3:
            k += 1
            assert k * step < 5.0, f"{name} pulls off the link before it"
        shift += k * step
        taut.append(link.translate([shift, 0, 0]))
    for i, a in enumerate(taut):
        for b in taut[i + 1:i + 3]:
            assert (a ^ b).volume() <= check.OVERLAP_MM3, f"the pulled chain overlaps itself at link {i}"
    run = taut[-1].bounding_box()[3] - taut[0].bounding_box()[0] - 2 * ends.eye_reach(karat)
    return run + ends.closing_length(karat)


def is_the_ordered_length_taut(piece, ordered, karat=18) -> float:
    taut = pulled_taut(piece, karat)
    assert abs(taut - ordered) <= check.SIZE_TOL, f"{piece.kind}: pulled taut {taut:.2f} mm, ordered {ordered}"
    return taut


def builds_to_the_ordered_length(kind, length, karat=18):
    order = design(kind, length, karat)
    t0 = time.monotonic()
    piece = chain.build(order)
    built = time.monotonic() - t0
    report = check.verify(piece, order)
    assert abs(report["size_mm"] - (length or 179.0)) <= check.SIZE_TOL, report
    taut = is_the_ordered_length_taut(piece, length or 179.0, karat)
    assert [b["item"] for b in piece.bought] == ["jump ring", "lobster clasp"], piece.bought
    inner = [m.volume() for _, m in piece.parts[1:-1]]
    assert np.ptp(inner) < 1e-3 * np.mean(inner), "the links between the end links are not identical"
    print(f"  {kind} {length or 'default'} {karat}k: {report['bodies']} links, {report['size_mm']} mm, pulled taut {taut:.2f}, "
          f"build {built:.1f} s, verify {time.monotonic() - t0 - built:.1f} s")


def names_the_clasp_that_was_read():
    """The bought list is the order: it names the clasp in the photo, never the lobster the run is sized for."""
    for finding, item in (("clasp.box", "box clasp"), ("clasp.spring_ring", "spring ring clasp")):
        piece = chain.build(replace(design("curb"), findings=frozenset({finding})))
        assert [b["item"] for b in piece.bought] == ["jump ring", item], piece.bought
        assert "end rings" in piece.bought[-1]["spec"], piece.bought


def an_anklet_is_a_chain_at_ankle_length():
    """Its own type: with no length ordered it is built for an ankle (240 mm), never for a wrist."""
    spec = DS.from_dict({"piece": {"category": "bracelet", "type": "bracelet.anklet"}, "notes": "curb chain"})
    for ordered, want in ((None, 240.0), (260.0, 260.0)):
        read = K.read(spec, K.Order(length_mm=ordered), karat=18)
        piece = chain.build(read)
        assert read.kind == "curb" and abs(piece.target_mm - want) < 1e-6, (read.kind, piece.target_mm)
        assert abs(piece.size_mm - want) < 4.0, piece.size_mm
    assert "240" in " ".join(map(str, K.read(spec, K.Order(), karat=18).decisions))


def a_plain_anklet_is_a_fine_chain():
    """With no chain named it is the finest cable a casting can give, not a bracelet's 9 mm links (35 g)."""
    spec = DS.from_dict({"piece": {"category": "bracelet", "type": "bracelet.anklet"}})
    piece = chain.build(K.read(spec, K.Order(), karat=18))
    mesh = seats.manifold_to_trimesh(piece.metal())
    grams = mesh.volume * weight.density("18k", "yellow") / 1000
    assert piece.kind == "cable" and mesh.extents[1] < 3.6 and grams < 12.0, (piece.kind, mesh.extents, grams)
    assert detail_metrics.printer_ready(detail_metrics.measure(mesh))["pass"]
    cast = quality.gate(mesh, kind="bracelet", karat=18)
    assert cast["verdict"] == "pass", cast["failing"]


def stretched_end_links_hold_no_metal_twice():
    """The end links take up the remainder: stretched, the twisted curb wire folded into itself and every curb chain
    failed the sign-off's overlap check."""
    one = SimpleNamespace(bodies=1, category="bracelet", declared_voids_mm3=[], swivel=False)
    for kind in KINDS:
        link = chain.scaled(kind, 18)
        for stretch in (0.5, 1.0, 2.0):
            for side in (1, -1):
                mesh = seats.manifold_to_trimesh(chain.link_solid(link, stretch, side))
                graded = next(r for r in final_check.check_bodies(mesh, one) if r.name == "overlap")
                assert graded.status == "pass", (kind, stretch, side, graded.value)
                width = mesh.extents[0] - (2 * link.half_length + link.wire)
                assert abs(width - stretch) < 0.02, (kind, stretch, side, width)


def a_chain_bracelet_is_signed_off():
    """WN-02: laid out straight it makes no loop, and the sign-off could not measure its length."""
    for kind in KINDS:
        piece = chain.build(design(kind, 180.0))
        order = checklist.Order("bracelet", bodies=len(piece.parts), design=kind, length_mm=180.0)
        with tempfile.TemporaryDirectory() as out:
            rep = checklist.sign_off(seats.manifold_to_trimesh(piece.metal()), [], order, out, photo_stones=[],
                                     assembly=piece)
        assert rep["castable"], (kind, rep["failing"])


def sets_stones(kind):
    gems = (K.Gem("accent", "round", 2.0, 2.0, 5, "prong", "line"),)
    order = design(kind, gems=gems)
    piece = chain.build(order)
    report = check.verify(piece, order)
    assert report["stones"] == 5, report
    is_the_ordered_length_taut(piece, 179.0)


def passes_the_delivery_gates(kind, karat=18, gems=()):
    """What the job grades on the delivered metal (a short chain: every link is the same solid): print detail, a clean
    STL, the CAD quality gate's wall, surface and detail, and castability's 0.3 mm between bodies."""
    piece = chain.build(design(kind, 80.0, karat, gems))
    mesh = seats.manifold_to_trimesh(piece.metal())
    detail = detail_metrics.printer_ready(detail_metrics.measure(mesh))
    assert detail["pass"], (kind, karat, detail["fails"])
    bodies = len(piece.parts)
    topology = export.clean_for_stl(mesh, bodies=bodies)[1]["topology"]
    assert not export.stl_ok(topology, export.STL_INTEGRITY | {"bodies": bodies}), (kind, karat, topology)
    assert topology["degenerate"] == 0, (kind, karat, topology)
    graded = quality.gate(mesh, kind="bracelet", karat=karat, checks=("gauges", "surface", "detail"))
    assert graded["verdict"] == "pass", (kind, karat, graded["failing"], graded["rejects"][:3])
    gap = min(a.min_gap(b, 0.5) for (_, a), (_, b) in zip(piece.parts, piece.parts[1:]))
    assert gap >= 0.3, f"{kind} {karat}k: links {gap:.4f} mm apart, the castability rule is 0.3"
    print(f"  {kind} {karat}k{' with stones' if gems else ''}: gates pass, {len(mesh.faces)} faces, gap {gap:.3f}")


def reports_a_close_gap():
    """check.clearance_failures searches only as far as its rule: a gap under it is still reported exactly."""
    cube = m3d.Manifold.cube([1.0, 1.0, 1.0])
    for gap, said in ((0.05, "gap 0.050 < 0.3"), (0.11, "gap 0.110 < 0.3"), (0.31, None), (0.6, None)):
        parts = [("a", cube), ("b", cube.translate([1.0 + gap, 0, 0]))]
        found = check.clearance_failures(K.Piece("curb", parts, 0.0, 0.0))
        assert (not found) if said is None else (len(found) == 1 and said in found[0]), (gap, found)
        assert abs(check.gap_under(parts[0][1], parts[1][1], check.MIN_GAP) - min(gap, check.MIN_GAP)) < 1e-6, gap


def only_separate_casting_files_may_fit_closer():
    cube = m3d.Manifold.cube([1.0, 1.0, 1.0])
    near = [("top", cube), ("bottom", cube.translate([1.12, 0, 0]))]
    two = (("top",), ("bottom",))
    piece = functools.partial(K.Piece, "bangle_hinged", size_mm=0.0, target_mm=0.0)
    assert check.clearance_failures(piece(near)), "0.12 apart in one casting file: they fuse"
    assert check.clearance_failures(piece(near, castings=(("top", "bottom"),))), "declared as one file"
    assert not check.clearance_failures(piece(near, castings=two))
    close = [near[0], ("bottom", cube.translate([1.05, 0, 0]))]
    assert check.clearance_failures(piece(close, castings=two)), "under the fit"


def refuses_what_does_not_fit():
    for kind in KINDS:
        for order, word in ((design(kind, gems=(K.Gem("accent", "round", 2.0, 2.0, 200, "prong", "line"),)), "places"),
                            (design(kind, length=30.0), "at least 3")):
            try:
                chain.build(order)
            except K.BraceletError as e:
                assert word in str(e), e
            else:
                raise AssertionError(f"{kind}: {word}: not refused")


def main():
    names_the_clasp_that_was_read()
    a_chain_bracelet_is_signed_off()
    an_anklet_is_a_chain_at_ankle_length()
    a_plain_anklet_is_a_fine_chain()
    stretched_end_links_hold_no_metal_twice()
    reports_a_close_gap()
    only_separate_casting_files_may_fit_closer()
    centrelines_are_linked()
    neighbours_cannot_separate()
    for kind in KINDS:
        for length in (None, 165.0, 200.0):
            builds_to_the_ordered_length(kind, length)
        builds_to_the_ordered_length(kind, None, 22)
        sets_stones(kind)
        for karat in (18, 22):
            passes_the_delivery_gates(kind, karat)
        passes_the_delivery_gates(kind, gems=(K.Gem("accent", "round", 2.0, 2.0, 4, "prong", "line"),))
    refuses_what_does_not_fit()
    print(f"test_bracelet_chain: OK (peak {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024:.0f} MB)")


if __name__ == "__main__":
    main()
