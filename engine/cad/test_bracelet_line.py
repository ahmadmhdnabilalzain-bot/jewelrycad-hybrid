"""Self-check for cad/bracelets/line.py on the finished solids: the tennis (GLBR-0031) and bar-link (GLBR-0013)
readings at the assumed and at ordered lengths, small and wide stones, heavy karats, links that hold and still turn.

    python cad/test_bracelet_line.py          every size; the slow stone check on short bracelets of the same links
    python cad/test_bracelet_line.py --full   cad.bracelets.verify, stones included, on every reading and length"""
import itertools
import json
import sys
import time
from dataclasses import replace
from functools import lru_cache
from pathlib import Path

import manifold3d as m3d
import numpy as np

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))
import detail_metrics  # noqa: E402
from bench import closures, split  # noqa: E402
import export  # noqa: E402
import final_check  # noqa: E402
import findings as F  # noqa: E402
import joints as J  # noqa: E402
import design_spec as D  # noqa: E402
import seats  # noqa: E402
from cad import bracelets as K  # noqa: E402
from cad import plan  # noqa: E402
from cad import quality  # noqa: E402
from cad.bracelets import check, line, seat  # noqa: E402

READINGS = ENGINE.parent / "analysis" / "understanding"
CURL_DEG = 25.0  # a closed bracelet of 15 links turns 24 deg per joint; the longest pitch here needs less
SHORT_MM = 62.0  # a few links: every rule but the count
build = lru_cache(maxsize=None)(K.build)  # one build per design; no test changes a built piece


def read(file: str, key: str, length: float | None = None, karat: int = 18) -> K.Design:
    spec = json.loads((READINGS / file).read_text())["readings"][key]["spec"]
    return K.read(D.from_dict(spec), K.Order(length_mm=length), karat)


def tennis(shape: str, length: float, width: float, karat: int = 18) -> K.Design:
    return K.Design("tennis", K.Order(length_mm=SHORT_MM), (K.Gem("station", shape, length, width, 30, "prong", "line"),),
                    karat)


def metal_failures(piece: K.Piece) -> list:
    """Every check of cad.bracelets.failures but the stones, and every joint on its own."""
    return (check.body_failures(piece) or check.clearance_failures(piece) + check.link_failures(piece)
            + check.size_failures(piece))


def checks_the_readings(full: bool):
    for file in ("readings.json", "readings_r2.json"):
        for key in ("glbr0013", "glbr0031"):
            for length in (None, 165.0, 200.0):
                t0 = time.monotonic()
                design = read(file, key, length)
                piece = build(design)
                built = time.monotonic() - t0
                assert abs(piece.size_mm - (length or 179.0)) < 1e-6, (key, length, piece.size_mm)
                shapes = [s.shape for s in piece.stones]
                cycle = [g.shape for g in design.gems]
                assert shapes == [cycle[i % len(cycle)] for i in range(len(shapes))], shapes
                sizes = {(g.shape, g.length, g.width) for g in design.gems}
                assert {(s.shape, *s.dims) for s in piece.stones} == sizes, "a stone is not the size that was read"
                pins = next(b for b in piece.bought if b["item"] == "hinge pin wire")
                assert pins["qty"] == len(piece.parts) - 1 == len(piece.stones) - 1, pins
                if full:
                    K.verify(piece, design)
                assert metal_failures(piece) == [], metal_failures(piece)
                print(f"  {file} {key} {piece.size_mm:.0f} mm: {len(piece.parts)} links, built in {built:.1f} s, "
                      f"checked in {time.monotonic() - t0 - built:.0f} s", flush=True)


def seats_every_stone():
    """The whole of verify, stones included, on short bracelets of the same links."""
    designs = [tennis("round", 2.5, 2.5), tennis("round", 3, 3), tennis("princess", 5, 5), tennis("oval", 5, 4),
               tennis("round", 4, 4, 22), tennis("emerald", 5, 3.75, 14),
               replace(read("readings.json", "glbr0013"), order=K.Order(length_mm=SHORT_MM + 10))]
    for design in designs:
        piece = build(design)
        report = K.verify(piece, design)
        assert check.link_failures(piece) == [], check.link_failures(piece)
        metal = piece.metal()
        for stone in piece.stones:
            inside = (seat.gem_solid(stone) ^ metal).volume()
            assert inside < 1e-3, f"{stone.name} at x = {stone.position[0]:.1f}: {inside:.4f} mm3 inside metal"
        print(f"  {design.kind} {design.karat}k {design.gems[0].shape} {design.gems[0].length}: {report}", flush=True)


def links_curl():
    """Each link turns CURL_DEG round its hinge, towards the wrist, without touching its neighbour."""
    for design in (tennis("princess", 5, 5), tennis("round", 2.5, 2.5), read("readings.json", "glbr0013", 80.0)):
        piece = build(design)
        for i in range(len(piece.parts) - 1):
            a, b, pin = piece.parts[i][1], piece.parts[i + 1][1], piece.solid(f"pin_{i:02d}")
            bb = pin.bounding_box()
            axis = ((bb[0] + bb[3]) / 2, 0, (bb[2] + bb[5]) / 2)
            for deg in range(0, int(CURL_DEG) + 1, 5):
                turned = b.transform(J.rotation_about(axis, (0, 1, 0), deg))
                hit = J.check.overlap(a + pin, turned)
                assert hit < 1e-4, f"{design.kind} joint {i}: {hit:.4f} mm3 collide at {deg} deg"


def prints_fine():
    """The delivery gates on the mesh the job delivers: claws and seats as fine as the printer resolves (GLBR-0031 read
    detail edge 0.167 mm and turn 14.5 deg, GLBR-0013 0.14 and 18), and an STL with no face of no area and no pinch."""
    for name, design in (("tennis", read("readings.json", "glbr0031", SHORT_MM)),
                         ("line", read("readings_r2.json", "glbr0013", 200.0))):
        piece = build(design)
        solid = m3d.Manifold.batch_boolean([m for _, m in piece.parts], m3d.OpType.Add)
        mesh = seats.manifold_to_trimesh(solid.refine_to_length(plan.MAX_EDGE_MM))
        grade = detail_metrics.printer_ready(detail_metrics.measure(mesh, stones=piece.stones))
        assert grade["pass"], (name, grade["fails"])
        _, rep = export.clean_for_stl(mesh, bodies=len(piece.parts))
        bad = export.stl_ok(rep["topology"], export.STL_INTEGRITY | {"bodies": len(piece.parts)})
        assert bad == [] and rep["rods"] == 0, (name, bad, f"{rep['rods']} pinches sealed")
        print(f"  {name}: printer ready, {rep['topology']['faces']} faces", flush=True)


def loose_joints(piece: K.Piece, pins: dict) -> list:
    """check.link_failures of the piece with these pins: {name: solid}."""
    hardware = [*((n, pins[n]) for n, _ in piece.hardware if n in pins),
                *((n, m) for n, m in piece.hardware if not n.startswith("pin"))]
    links = [(a, b) for a, b in piece.links if not b.startswith("pin") or b in pins]
    return check.link_failures(replace(piece, hardware=hardware, links=links))


def needs_its_joint():
    """SURFACE-01: neighbours hold by their hinge alone; without the pin, or with one that has no heads, they fail."""
    piece = build(tennis("princess", 5, 5))
    joints = len(piece.parts) - 1
    pins = {n: m for n, m in piece.hardware if n.startswith("pin")}
    assert loose_joints(piece, pins) == [], loose_joints(piece, pins)
    bad = loose_joints(piece, {})
    assert len(bad) == joints and all(b.startswith("holds: link_") for b in bad), bad
    d = line.link_joint(18).dims["pin"]
    rods = {}
    for name, m in pins.items():
        bb = m.bounding_box()
        rod = J.base.cylinder_x(bb[1], bb[4], d / 2).rotate([0, 0, 90])
        rods[name] = rod.translate([(bb[0] + bb[3]) / 2, 0, (bb[2] + bb[5]) / 2])
    bad = loose_joints(piece, rods)
    assert sum(b.startswith("holds: pin_") for b in bad) == joints, f"pins with no heads were accepted: {bad}"


def a_pin_kept_by_two_loose_ends():
    """A hinge pin riveted over, or with a nut at each end, is held by its ends and not by a head of its own: declared as
    Pin.ends it holds; with nothing at one end it stays refused."""
    def rod(r, x0, x1):
        return m3d.Manifold.cylinder(x1 - x0, r, r, 64).rotate([0, 90, 0]).translate([x0, 0, 0])

    knuckle = m3d.Manifold.cube([4.0, 3.0, 3.0], True) - rod(0.45, -3, 3)
    nut = lambda x0: rod(0.8, x0, x0 + 0.6) - rod(0.4, x0 - 1, x0 + 2)  # noqa: E731

    def refused(ends: dict, declare: tuple) -> list:
        piece = K.Piece("tennis", [("knuckle", knuckle)], 180.0, 180.0, hardware=[("pin", rod(0.4, -2.9, 2.9)), *ends.items()],
                        links=[("knuckle", "pin"), *(("pin", n) for n in ends)],
                        pins=[closures.Pin("pin", (1.0, 0.0, 0.0), ends=declare)] if declare else [])
        return check.link_failures(piece)

    both = {"nut_a": nut(-2.7), "nut_b": nut(2.1)}
    assert refused(both, ("nut_a", "nut_b")) == []
    assert refused(both, ()), "two loose nuts held the pin with nothing declared"
    bad = refused({"nut_a": both["nut_a"]}, ("nut_a",))
    assert any(b.startswith("holds: pin") for b in bad), f"a pin with nothing at one end passed: {bad}"
    bad = refused({**both, "nut_b": nut(4.0)}, ("nut_a", "nut_b"))
    assert any("nut_b" in b and "not on" in b for b in bad), bad
    bad = refused(both, ("nut_a", "nut_c"))
    assert any("nut_c" in b for b in bad), bad


def a_pin_kept_by_ends_cast_in_their_own_files():
    """A flower head cast by itself and soldered on a hinge wire keeps it as a bought nut does; one that shares its file with
    another part is no loose end, and one that is not on the pin keeps nothing."""
    def rod(r, x0, x1):
        return m3d.Manifold.cylinder(x1 - x0, r, r, 64).rotate([0, 90, 0]).translate([x0, 0, 0])

    knuckle = m3d.Manifold.cube([4.0, 3.0, 3.0], True) - rod(0.45, -3, 3)
    flower = lambda x0: rod(0.8, x0, x0 + 0.6) - rod(0.4, x0 - 1, x0 + 2)  # noqa: E731

    def refused(castings: tuple, second: float = 2.1) -> list:
        parts = [("knuckle", knuckle), ("flower_a", flower(-2.7)), ("flower_b", flower(second))]
        piece = K.Piece("tennis", parts, 180.0, 180.0, hardware=[("pin", rod(0.4, -2.9, 2.9))], castings=castings,
                        links=[("knuckle", "pin"), ("pin", "flower_a"), ("pin", "flower_b")],
                        pins=[closures.Pin("pin", (1.0, 0.0, 0.0), ends=("flower_a", "flower_b"))])
        return check.link_failures(piece)

    apart = (("knuckle",), ("flower_a",), ("flower_b",))
    assert refused(apart) == []
    for shared in ((("knuckle", "flower_b"), ("flower_a",)), (("knuckle",), ("flower_a", "flower_b")), ()):
        bad = refused(shared)
        assert any("flower_b" in b and "bought, or cast in a file of its own" in b for b in bad), (shared, bad)
    bad = refused(apart, second=4.0)
    assert any("flower_b" in b and "not on" in b for b in bad), bad


def box_clasp_is_built_when_read():
    """WN-03: a box clasp and safety catch read in the photo are cast and latch; no lobster stands in for them."""
    design = read("readings.json", "glbr0031")
    assert {"clasp.box", "safety_catch"} <= design.findings, design.findings
    piece = build(design)
    items = [b["item"] for b in piece.bought]
    assert not {"lobster clasp", "jump ring"} & set(items), items
    assert any(i.startswith("safety catch") for i in items) and [n for n, _ in piece.hardware].count("safety") == 1, items
    assert not any("safety" in x for x in design.unbuilt), design.unbuilt
    assert abs(piece.size_mm - 179.0) < 1e-6, piece.size_mm
    first, last = piece.parts[0][1], piece.parts[-1][1].translate([-piece.closed_mm, 0, 0])   # as it lies; size_mm is pulled straight
    assert J.escape_offset(last, first, tilts=False) is None, "the clasp lets go of the tongue"
    assert J.check.overlap(last, first) < 1e-4, "box and tongue collide when closed"
    assert metal_failures(piece) == [], metal_failures(piece)
    K.verify(piece, design)
    assert [b["item"] for b in build(replace(design, findings=frozenset())).bought].count("lobster clasp") == 1


def finds_the_metal_within_reach():
    """quality.within stops its search at the reach, and answers as a full search of every distance does."""
    rng = np.random.default_rng(1)
    surface, points = rng.random((2000, 3)), rng.random((3000, 3)) * 1.4 - 0.2
    nearest = np.linalg.norm(points[:, None] - surface[None], axis=2).min(axis=1)
    for reach in (0.02, 0.06, 0.3):
        near = quality.within(surface, points, reach)
        assert np.array_equal(near, nearest <= reach) and 0 < near.sum() < len(points), (reach, near.sum())


def the_light_version_takes_gold_only_from_the_wrist_side():
    """Row 122: every design is offered lighter. What no wearing view shows of a link is the middle of the lower ring's
    end walls and of their backing, under its stone on the wrist side: it goes, the sides stay, every link is one body."""
    from bench import checklist, shown_loss
    from bench.piece import Piece
    design = read("readings.json", "glbr0031", 170.0)
    standard, light = build(design), build(replace(design, light=True))
    assert [s.position for s in light.stones] == [s.position for s in standard.stones]
    full, left = standard.metal(), light.metal()
    taken = full - left
    assert taken.volume() > 0.02 * full.volume(), f"{taken.volume():.1f} mm3 of {full.volume():.0f} taken: not a saving"
    assert (left - full).volume() < 0.01, "the light version has metal the standard one has not"
    for name, link in light.parts:
        bodies = [c for c in link.decompose() if c.volume() > 0.01]
        assert len(bodies) == 1, f"{name} of the light version is {len(bodies)} bodies"
    top = max(c.bounding_box()[5] for c in taken.decompose() if c.volume() > 0.01)  # boolean crumbs aside
    frame_bottom = -seat.FRAME_T - 0.05
    assert top < frame_bottom - 1.0, f"metal is taken up to z {top:.2f}, near the girdle frame at {frame_bottom:.2f}"
    def piece(linked):
        return Piece(seats.manifold_to_trimesh(linked.metal()), list(linked.stones),
                     checklist.Order(kind="bracelet", length_mm=170.0, design="tennis", bodies=len(linked.parts)), None, [],
                     findings=tuple((n, seats.manifold_to_trimesh(m)) for n, m in linked.hardware), assembly=linked)
    seen = shown_loss.find(piece(standard), piece(light))
    assert not seen, shown_loss.words(seen)


def no_sharp_corner_under_a_hinge():
    """A root that reaches the basket's bottom under the hinge clearance ended there in a 36-53 degree corner, under
    0.15 mm across at its tip: the sign-off's hair check failed on it or not as its sample points happened to fall."""
    along_y = np.array([[1, 0, 0, 0], [0, 0, 1, 0], [0, 1, 0, 0]], float)  # x-z drawn as x-y, at y = 0
    for key in ("glbr0031", "glbr0013"):
        design = read("readings.json", key, 170.0)
        sharp = []
        for (name, link), stone, gem in zip(build(design).parts, build(design).stones, itertools.cycle(design.gems)):
            low = seat.basket(gem.shape, gem.length, gem.width, design.karat, within=True).bottom
            y = 0.45 * stone.dims[1]  # through the root and the basket's rings, beside the light hole
            for q in link.translate([0, -y, 0]).transform(along_y).slice(0.0).simplify(0.005).to_polygons():
                for a, p, b in zip(np.roll(q, 1, 0), q, np.roll(q, -1, 0)):
                    if abs(p[1] - low) < 0.01:
                        u, v = a - p, b - p
                        angle = np.degrees(np.arccos(np.clip(u @ v / np.linalg.norm(u) / np.linalg.norm(v), -1, 1)))
                        if angle < 75:
                            sharp.append((name, round(float(p[0]), 2), round(float(angle))))
        assert not sharp, f"{key}: {len(sharp)} sharp corners at a basket's bottom, e.g. {sharp[:4]}"


def neighbours_stones_nearly_touch():
    """GLBR-0031: 5.5 mm stones 5.76 mm apart (x1.05). Claws stand within the stone's end, so links sit at x1.04-1.08 of
    the stone and two links' claws still stand a casting gap apart. Under 4.75 mm the riveted hinge between two links
    sets the pitch, 4.99 mm, whatever the claws do."""
    for shape, size in (("princess", 5.0), ("round", 5.0), ("princess", 6.0), ("round", 4.0)):
        design = tennis(shape, size, size)
        piece = build(design)
        xs = sorted(float(s.position[0]) for s in piece.stones)
        pitch = (xs[-1] - xs[0]) / (len(xs) - 1)
        low, high = (1.04 * size, 1.08 * size) if size >= 4.75 else (4.98, 5.0)
        assert low <= pitch <= high, f"{shape} {size}: pitch {pitch:.2f} is x{pitch / size:.3f}"
        for i in range(len(piece.parts) - 1):
            gap = piece.parts[i][1].min_gap(piece.parts[i + 1][1], 1.0)
            assert gap >= J.CLEARANCE - 0.01, f"{shape} {size}: links {i} and {i + 1} stand {gap:.3f} apart"


def refuses_what_it_cannot_build():
    good = tennis("round", 4, 4)
    for design, word in ((replace(good, gems=()), "at least one stone"), (replace(good, kind="curb"), "curb"),
                         (replace(good, order=K.Order(length_mm=24.0)), "at least 2")):
        try:
            line.build(design)
        except K.BraceletError as e:
            assert word in str(e), e
        else:
            raise AssertionError(f"built a bracelet that cannot be made: {word}")


def the_tongue_below_18k_is_made_of_sheet():
    """The cast tongue holds at 18k only. At 14k, 21k and 22k it is a body of its own, of cold worked sheet, soldered to
    its cast plate: in the piece's bought list and on the sheet with its own line and its place in the order of work."""
    for karat in (14, 18, 21, 22):
        design = replace(read("readings.json", "glbr0013", karat=karat), order=K.Order(length_mm=SHORT_MM))
        piece = build(design)
        made = [b for b in piece.bought if b["item"].startswith("tongue spring")]
        names = [n for n, _ in piece.hardware]
        said = " | ".join(piece.notes)
        assert "clasp measured apart: holds" in said, (karat, said)
        if karat == 18:
            assert not made and "tongue" not in names and not piece.soldered, (karat, made, names)
        else:
            assert len(made) == 1 and f"{karat}k sheet" in made[0]["spec"] and "tongue" in names, (karat, made, names)
            assert piece.soldered == [(names_of(piece)[0], "tongue")], piece.soldered
            own = [n for n in piece.notes if n.startswith("made by hand")]
            order = [n for n in piece.notes if n.startswith("bench order")]
            assert len(own) == 1 and f"{karat}k" in own[0] and " g" in own[0], (karat, own)
            assert len(order) == 1 and "solder" in order[0] and "laser" in order[0], (karat, order)
        assert not [n for n in piece.notes if split.SPEAKS_OF_PARTS.search(n)], "the delivery check would refuse the folder"
        assert metal_failures(piece) == [] and check.connection_failures(piece) == [], (karat, metal_failures(piece))
        away = replace(piece, hardware=[(n, m.translate([0, 0, 6.0]) if n == "tongue" else m) for n, m in piece.hardware])
        if karat != 18:                                   # planted: a sheet that sits nowhere near its plate
            assert any("tongue" in f for f in check.link_failures(away)), check.link_failures(away)


def the_row_runs_on_over_the_box_below_18k():
    """The longer box of a sheet tongue takes links: the box carries their stones, so the count is the 18k order's. No
    seat reaches the tongue's room (a casting wall of floor under every culet) and the box stays one body."""
    for key in ("glbr0013", "glbr0031"):
        at18 = build(read("readings.json", key, 170.0))
        assert not [n for n in at18.notes if "the box carries" in n], "18k stays as it was signed"
        for karat in (14, 21, 22):
            design = read("readings.json", key, 170.0, karat)
            piece = build(design)
            said = [n for n in piece.notes if n.startswith("the box carries")]
            on_box = int(said[0].split()[3]) if said else 0
            assert on_box >= 1 and "tongue out" in said[0], (key, karat, said)
            # 22k's knuckles set the tennis links 5.9 mm apart: 28 do not fit 170 mm, and the sheet says how many do
            wanted = 27 if (key, karat) == ("glbr0031", 22) else len(at18.stones)
            assert len(piece.stones) == wanted, (key, karat, len(piece.stones), wanted)
            assert bool([n for n in piece.notes if n.startswith("the order's 18k count")]) == (wanted < len(at18.stones))
            assert len(piece.parts) == len(piece.stones) - on_box, (key, karat)
            assert "the clasp carries no stone" not in piece.notes
            wall = F.karat_value(F.RULES["box_wall"], "flat", karat)
            box_link = piece.parts[-1][1]
            for stone in piece.stones[-on_box:]:       # solid under the culet, as deep as a casting wall
                x, y, _ = stone.position
                culet = seat.gem_solid(stone).bounding_box()[2]
                floor = m3d.Manifold.cylinder(wall - 0.05, 0.25, 0.25, 24).translate([x, y, culet - line.CULET_RELIEF - wall])
                assert (floor ^ box_link).volume() > 0.999 * floor.volume(), (key, karat, x, "no floor under the culet")
            last = piece.stones[-1]                     # a casting wall of box beyond the outermost box stone
            past = box_link.bounding_box()[3] - (last.position[0] + last.dims[0] / 2)
            assert past >= wall - 0.01, (key, karat, "box end wall", round(float(past), 3), wall)
            whole = m3d.Manifold.batch_boolean([m for _n, m in piece.parts], m3d.OpType.Add)
            buried = [r["what"] for r in final_check._buried_culets(whole, piece.stones)]
            assert buried == [], (key, karat, buried)
            assert metal_failures(piece) == [], (key, karat, metal_failures(piece))


def names_of(piece: K.Piece) -> list:
    return [n for n, _ in piece.parts]


def main():
    finds_the_metal_within_reach()
    refuses_what_it_cannot_build()
    needs_its_joint()
    neighbours_stones_nearly_touch()
    no_sharp_corner_under_a_hinge()
    a_pin_kept_by_two_loose_ends()
    a_pin_kept_by_ends_cast_in_their_own_files()
    box_clasp_is_built_when_read()
    the_tongue_below_18k_is_made_of_sheet()
    the_row_runs_on_over_the_box_below_18k()
    the_light_version_takes_gold_only_from_the_wrist_side()
    links_curl()
    prints_fine()
    checks_the_readings("--full" in sys.argv)
    seats_every_stone()
    print("test_bracelet_line: OK")


if __name__ == "__main__":
    main()
