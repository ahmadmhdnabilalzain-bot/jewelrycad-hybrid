"""Self-checks for heads.pave_field (audit 2026-12-23: CC-04, CC-08, CC-09). Offline, plain asserts, on the finished solid.

    uv run python engine/cad/test_pave_field.py
"""
import sys

# engine/cad/types.py would shadow the standard library's `types` (see test_heads.py)
sys.path[:] = [p for p in sys.path if p not in ("", ".") and not p.replace("\\", "/").rstrip("/").endswith("engine/cad")]

from pathlib import Path  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import detail_metrics as DM  # noqa: E402
import seats  # noqa: E402
from cad import heads as H, quality as Q  # noqa: E402
from cad.types import Assembly, PlanGap  # noqa: E402

SPECK_MM3 = 0.05  # a union's slivers are not bodies (plan.SPECK_MM3)


def finished(part):
    """The cast metal of a part, one body, every stone passing the gate's stone check."""
    metal = Assembly([part]).union()
    bodies = [q for q in metal.decompose() if q.volume() > SPECK_MM3]
    assert len(bodies) == 1, f"{len(bodies)} bodies"
    rep = Q.stone_checks(metal, part.stones, expected=len(part.stones))
    assert rep["pass"], rep["problems"][:3]
    return metal


def test_single_row_strips():
    """CC-04: a strip that holds one row of stones (collinear sites) builds, and holds every stone."""
    for width, length, d, stones in ((2.0, 4.0, 0.8, 3), (2.0, 6.0, 0.8, 6), (2.5, 8.0, 1.0, 6), (1.5, 10.0, 0.8, 10),
                                     (4.0, 2.0, 0.9, 2)):
        part = H.pave_field(width, length, d, karat=18)
        assert len(part.stones) == stones, (width, length, d, len(part.stones))
        finished(part)
    for width, length, d in ((10.0, 1.8, 0.9), (24.0, 4.0, 3.0)):  # one stone to a row: collinear across the width
        finished(H.pave_field(width, length, d, karat=18))


def refused(build, what):
    try:
        build()
    except PlanGap as err:
        assert what in str(err), str(err)
    else:
        raise AssertionError(f"built instead of a PlanGap about {what}")


def test_sizes_that_cannot_be_made():
    """CC-09: a stone the plate or band cannot hold, or an arc under one stone, is refused by name and number."""
    refused(lambda: H.pave_field(1.0, 1.0, 1.5, karat=18), "width 1.00 mm")
    refused(lambda: H.pave_field(4.0, 1.2, 1.0, karat=18), "length 1.20 mm")
    refused(lambda: H.pave_band(17.3, 1.8, 1.0, 90, 2.0, karat=18), "width 1.00 mm")
    for arc in (0, 3):
        refused(lambda: H.pave_band(17.3, 1.8, 3.0, arc, 1.2, karat=18), "arc of")
    finished(H.pave_field(1.5, 1.5, 1.0, karat=18))  # the least plate of a 1.0 stone


def test_no_flat_plate_for_a_curved_one():
    """CC-09: radius only ever reached meta; asking for it now fails instead of handing over a flat plate."""
    try:
        H.pave_field(8.0, 8.0, 1.2, radius=9, karat=18)
    except TypeError:
        return
    raise AssertionError("radius accepted")


FIELD_FACES_PER_STONE = 4800  # the face budget of a 1.0 mm field (CC-08): 5492 with 72 segments round every bead


def test_face_budget():
    """CC-08: a field of small melee stays within its face budget and still passes the gate's printer bar."""
    part = H.pave_field(6.0, 12.0, 1.0, karat=18)
    metal = finished(part)
    per_stone = metal.num_tri() / len(part.stones)
    assert per_stone <= FIELD_FACES_PER_STONE, f"{per_stone:.0f} faces a stone"
    detail = Q.detail_check(seats.manifold_to_trimesh(metal))
    assert detail["pass"], detail["failing"]


def test_printer_detail_at_every_size():
    """The gate's `detail` check: seat edges read as edges and no facet coarser than the printer bar, field and band,
    on both sides of PAVE_FINE_MM. 0.8, 2.0 and 2.5 mm failed it (slivers round every seat)."""
    for part in (H.pave_field(4.0, 8.0, 0.8, karat=18), H.pave_field(8.0, 12.0, 1.5, karat=18), H.pave_field(10.0, 4.0, 3.0, karat=18),
                 H.pave_band(17.3, 1.8, 6.4, 90, 1.6, karat=18), H.pave_band(17.3, 1.8, 10.0, 90, 2.5, karat=18)):
        detail = Q.detail_check(seats.manifold_to_trimesh(finished(part)))
        assert detail["pass"], (part.meta["kind"], part.meta["stone_d"], detail["failing"])


def test_rim_rails():
    """rim=True, the designer's narrow tile: a wire RIM_W wide along each long side, the stones and beads inside."""
    for width, length, d in ((2.6, 10.0, 0.9), (6.0, 8.0, 1.5)):
        part = H.pave_field(width, length, d, rim=True, karat=18)
        mesh = seats.manifold_to_trimesh(finished(part))
        v = mesh.vertices
        for side in (-1, 1):
            rail = v[abs(v[:, 1] - side * (width / 2 - H.RIM_W / 2)) < 0.05]
            top = rail[abs(rail[:, 2] - H.RIM_W / 2) < 0.02]
            assert top[:, 0].min() < -length / 2 + 0.2 and top[:, 0].max() > length / 2 - 0.2, (d, "no rail")
        assert max(abs(s.position[1]) for s in part.stones) + d / 2 <= width / 2 - H.RIM_W, (d, "stone under rim")
        detail = Q.detail_check(mesh)
        assert detail["pass"], (d, detail["failing"])
    refused(lambda: H.pave_field(2.0, 10.0, 0.9, rim=True, karat=18), "width")


def test_an_over_budget_union_drops_only_flat_splits():
    """A 30 x 30 field of 0.8 stones was 5.33 M faces, over export's 5 M file cap. Over the 3 M budget the union
    merges what the booleans split flat: same solid, same detail, under 3 700 faces a stone (4 002 before)."""
    part = H.pave_field(8.0, 8.0, 0.8, karat=18)
    asm = Assembly()
    asm.add(part)
    whole, budget = asm.union(), DM.DELIVER_FACES
    DM.DELIVER_FACES = 0
    try:
        lean = asm.union()
    finally:
        DM.DELIVER_FACES = budget
    assert lean.num_tri() < 3700 * len(part.stones) < whole.num_tri(), (lean.num_tri(), whole.num_tri())
    assert abs(lean.volume() - whole.volume()) < 1e-4, (lean.volume(), whole.volume())
    detail = Q.detail_check(seats.manifold_to_trimesh(lean))
    assert detail["pass"], detail["failing"]


def main():
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            f()
            print(f"  ok   {name}")
    print("PASS")


if __name__ == "__main__":
    main()
