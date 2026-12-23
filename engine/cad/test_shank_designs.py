"""Self-check for brief 16's bands (cad.shank_crossover, cad.shank_loop): each recorded reading builds to one closed,
castable solid that passes the final check's metal and stone measurements. Offline.
Run: uv run python engine/cad/test_shank_designs.py"""
import json
import os
import sys

# first: run from engine/cad, engine/cad/types.py would shadow the stdlib `types`
sys.path[:] = [p for p in sys.path if os.path.abspath(p or ".") != os.path.dirname(os.path.abspath(__file__))]
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))

import design_spec as D  # noqa: E402
import final_check as FC  # noqa: E402
from cad import intent as I, plan, shank_crossover as SX, shank_loop as SL  # noqa: E402

READINGS = json.loads((ENGINE.parent / "analysis" / "understanding" / "readings.json").read_text())["readings"]
# weight.claim needs a quote, which only an order has
NOT_OF_THE_METAL = ("weight.claim",)


def build(key: str, us: int):
    spec = D.finalize(D.from_dict(json.loads(json.dumps(READINGS[key]["spec"]))))
    it = I.design_intent(spec, us_size=us, karat=18)
    assert not it.missing, (key, us, it.missing)
    asm, _ = plan.build(it.to_dict(), karat=18)
    return spec, it, asm, plan.to_mesh(asm)


def failures(spec, it, asm, mesh) -> list[str]:
    expected = FC.Expected("ring", 1, it.id_mm, "18k", "rose",
                           stones=[FC.ReadStones(g.role, g.shape, g.count, g.size_rel) for g in spec.stones],
                           open_shank=bool(spec.shank.open))
    results = FC.check_mesh(mesh, expected, [p.to_export() for p in asm.stones()])
    return [r.line() for r in results if not r.ok and r.name not in NOT_OF_THE_METAL]


def test_the_open_swirl_passes_at_every_size():
    for us in (4, 7, 11):
        spec, it, asm, mesh = build("rg158", us)
        assert mesh.is_watertight and len(mesh.split(only_watertight=False)) == 1, us
        assert len(asm.stones()) == 6, us
        assert not failures(spec, it, asm, mesh), (us, failures(spec, it, asm, mesh))


def test_the_crossover_frames_its_halo():
    for us in (4, 7, 11):
        spec, it, asm, mesh = build("rg168", us)
        assert mesh.is_watertight and len(mesh.split(only_watertight=False)) == 1
        assert not failures(spec, it, asm, mesh), failures(spec, it, asm, mesh)
        arms = [e for e in it.elements if e.name.startswith("arm_")]
        ya, yb = (np.array(a.path["y"]) for a in arms)
        theta = np.array(arms[0].path["theta"])
        halo = [s for s in it.stones if s.position[2] > it.id_mm / 2]
        reach = max(abs(s.position[1]) + max(s.size_mm) / 2 for s in halo)
        assert ya[theta == 0][0] > reach - SX.strand_width(float(it.elements[0].params["band_w"])) / 2, "eye too narrow"
        apart = ya - yb
        assert apart[0] > 0 and apart.min() < 0, "the strands must cross: one on each side, then swapped"


def test_the_bypass_swirl_round_its_cluster():
    for us in (4, 11):
        spec, it, asm, mesh = build("rg188", us)
        assert mesh.is_watertight and len(mesh.split(only_watertight=False)) == 1, us
        assert not failures(spec, it, asm, mesh), (us, failures(spec, it, asm, mesh))


def test_a_graded_row_shares_its_bead_in_the_gap():
    from cad.types import StonePlacement
    big, small = (StonePlacement("round", (d,), (x, 0.0, 0.0), (0.0, 0.0, 1.0), "pave")
                  for d, x in ((1.4, 0.0), (0.8, 1.22)))
    beads = plan._shared_beads([big, small])
    assert all(abs(q[0] - 0.76) < 0.02 for q, _, _ in beads), [q[0] for q, _, _ in beads]


def test_a_row_junction_has_a_bead_on_each_side():
    from cad.types import StonePlacement
    for pitch in (1.07, 1.27):  # the ribbon's and the star row's
        row = [StonePlacement("round", (1.0,), (i * pitch, 0.0, 0.0), (0.0, 0.0, 1.0), "pave") for i in range(4)]
        boxes = [b.bounding_box() for b in SL._row_beads(row)]
        at = np.array([[(b[0] + b[3]) / 2, (b[1] + b[4]) / 2] for b in boxes])
        bd = max(b[3] - b[0] for b in boxes)
        assert min(b[3] - b[0] for b in boxes) > bd - 0.01, "one bead size a row"
        assert min(np.linalg.norm(a - b) for i, a in enumerate(at) for b in at[i + 1:]) >= 0.88 * bd, "doubled"
        for i in range(4):  # four points a stone, on both sides of the row line and both ways along it
            touching = [a - (i * pitch, 0.0) for a in at if np.linalg.norm(a - (i * pitch, 0.0)) < 0.5 + bd / 2 - 0.05]
            assert len({(u > 0, v > 0) for u, v in touching}) == 4, (pitch, i, touching)


def test_the_cluster_posts_stay_out_from_round_its_stones():
    import manifold3d as m3d
    _, _, asm, _ = build("rg188", 11)
    posts = next(p for p in asm.parts if p.name == "cluster_posts")
    metal = sum(posts.retainers[1:], posts.retainers[0])
    for stone in next(p for p in asm.parts if p.name == "cluster").stones:
        x, y, z = stone.position
        girdle = m3d.Manifold.cylinder(1.0, max(stone.size_mm) / 2 + 0.1, circular_segments=64).translate([x, y, z - 0.2])
        assert (metal ^ girdle).volume() < 0.02, (stone.position, (metal ^ girdle).volume())


def test_the_row_beads_are_round_in_close_up():
    import seats
    from cad.types import StonePlacement
    row = [StonePlacement("round", (1.0,), (i * 1.1, 0.0, 0.0), (0.0, 0.0, 1.0), "pave") for i in range(3)]
    for bead in SL._row_beads(row):
        ball = seats.manifold_to_trimesh(bead)
        top = ball.face_adjacency_angles[ball.triangles_center[ball.face_adjacency][:, 0, 2] > ball.bounds[1, 2] - 0.15]
        assert np.degrees(top.max()) < 9, np.degrees(top.max())


def test_the_star_row_stones_stand_one_pitch_apart():
    from cad import shank_star as SS
    _, it, _, _ = build("rg154", 7)
    row = [s for s in it.stones if s.setting == "pave"]
    at = np.array([s.position for s in row])
    gaps = sorted(np.linalg.norm(a - b) for a, b in zip(at, at[1:]))[: len(at) - 3]  # not the two leaps over the leaf
    stone = max(row[0].size_mm)
    assert max(gaps) <= stone + SS.ROW_GAP + 0.03, (gaps, stone)


def test_an_outer_claw_tapers_as_it_bends_over_the_girdle():
    from cad import clusters as C
    claw = C._prong((0.0, 0.0), 0.6, 2.0, (0.4, 0.0))
    across = [np.ptp(np.asarray(claw.slice(z).to_polygons()[0])[:, 1]) for z in (0.5, 1.75)]
    assert across[1] < 0.85 * across[0], across


def test_the_smoothed_fillet_has_no_pits():
    import manifold3d as m3d
    import seats
    from cad import blend
    band = m3d.Manifold.cube((3.0, 3.0, 1.0), center=True)
    post = m3d.Manifold.cylinder(1.5, 0.4, circular_segments=64).rotate((25.0, 0.0, 0.0))

    def rough(smooth):
        t = seats.manifold_to_trimesh(blend.fillet(band, post, 0.4, smooth=smooth))
        long = np.linalg.norm(np.diff(t.vertices[t.face_adjacency_edges], axis=1)[:, 0], axis=1)
        return float(long[np.degrees(t.face_adjacency_angles) > 8].sum() / long.sum())  # the share that shows a step

    assert rough(True) < 0.7 * rough(False), (rough(True), rough(False))


def test_a_row_bead_is_small_and_the_sheet_says_what_the_setter_does():
    from types import SimpleNamespace

    import job
    from cad.types import StonePlacement
    for stone, bead in ((1.1, 0.44), (0.9, 0.40)):
        row = [StonePlacement("round", (stone,), (i * (stone + 0.12), 0.0, 0.0), (0.0, 0.0, 1.0), "pave") for i in range(3)]
        got = [b.bounding_box() for b in SL._row_beads(row)]
        assert all(abs(b[3] - b[0] - bead) < 0.005 for b in got), (stone, [b[3] - b[0] for b in got])
    spec = D.finalize(D.from_dict(json.loads(json.dumps(READINGS["rg154"]["spec"]))))
    _, rep = plan.build(I.design_intent(spec, us_size=7, karat=18).to_dict(), karat=18)
    steps = SimpleNamespace(records=[{"step": "cad_build", "report": rep}])
    assert job.handwork(steps) == [SL.ROW_BEAD_NOTE], job.handwork(steps)


def test_the_flower_holds_each_petal_within_150_degrees():
    from cad import quality as Q
    for us in (4, 7, 12):
        _, _, asm, _ = build("rg180", us)
        rows = Q.stone_checks(asm.union(), asm.stones())["rows"]
        assert max(r["hold_gap_deg"] for r in rows) <= 150, (us, [r["hold_gap_deg"] for r in rows])


def test_a_flower_claw_is_one_post_with_no_ledge_and_no_sliver():
    import manifold3d as m3d
    from cad import clusters as C
    _, _, asm, _ = build("rg180", 7)
    stone = asm.stones()[0]
    d, at = stone.size_mm[0], np.mean([s.position for s in asm.stones()], axis=0)
    base = stone.position[2] - C._girdle_over_seat(d) - (C.RIM - C.H.girdle_z("round", d))
    out = 0.866 * (d + C.PITCH_GAP) + 0.1  # past the point where the petal cups meet: the claws' side of the head

    a, half = 0.866 * (d + C.PITCH_GAP), (d + C.PITCH_GAP) / 2
    for z in (C.RIM + 0.01, C.RIM + 0.04):
        pts = np.vstack([q for p in asm.union().slice(float(base + z)).decompose() for q in p.to_polygons()]) - at[:2]
        r = np.hypot(*pts.T)
        inner = r[r > out].min()  # where the claws begin, between their two seats
        width = 2 * (np.hypot(inner - a, half) - d / 2)
        assert width >= 0.22, (z, round(float(inner), 3), round(float(width), 3))  # no sliver left between two seats
        for k in range(6):  # an inner bead's stem ends in the metal under it: no fin running into a slit
            turn = (k + 0.5) * np.pi / 3
            q = (d + C.PITCH_GAP) / np.sqrt(3) * np.array([np.cos(turn), np.sin(turn)])
            far = np.hypot(*(pts - q).T)
            assert 0.1 < far[far < 0.3].max() <= 0.2, (z, k, far[far < 0.3].max())

    whole = [asm.union().slice(float(base + z)).area() for z in np.arange(0.05, 0.55, 0.04)]
    drops = -np.diff(whole)
    assert drops.max() < 0.06, np.round(whole, 3).tolist()  # no ledge: nothing ends part way up the head


def over_table(metal, stones):
    """How far the metal round each stone stands over its table, mm (negative: under it)."""
    from cad import heads as H
    from cad import quality as Q
    import seats
    V = seats.manifold_to_trimesh(metal).vertices
    worst = -1.0
    for s in stones:
        x, y, d = Q.export_frame(Q._export_stone(s))
        rel, W = V - np.asarray(s.position, float), min(s.size_mm)
        pr = H.proportions(s.shape, W)
        near = np.hypot(rel @ x, rel @ y) < 0.62 * W
        worst = max(worst, float((rel[near] @ d).max()) - pr["girdle"] / 2 - pr["crown"])
    return worst


def test_a_row_claw_stands_no_higher_than_the_table():
    from cad import heads as H
    from cad import row_head as RH
    for stones, width in ((3, 3.0), (3, 5.0)):
        lay = RH.layout(RH.SHARED, "round", stones, width, width, 17.3)
        pr = H.proportions("round", lay.width)
        assert RH.holder_top(lay, RH.holder_radius(lay, 18)) <= pr["girdle"] / 2 + pr["crown"] + 1e-9


def test_no_claw_or_bead_stands_over_the_table():
    import manifold3d as m3d
    from cad import heads as H
    for key in ("rg180",):  # the flower; row_head's claws are checked below
        _, _, asm, _ = build(key, 7)
        metal, stones = asm.union(), asm.stones()
        assert over_table(metal, stones) <= 0.01, (key, over_table(metal, stones))
        s = stones[0]  # planted: a claw 0.3 mm over the table must be found
        pr = H.proportions(s.shape, min(s.size_mm))
        at = np.add(s.position, np.multiply(s.direction, pr["girdle"] / 2 + pr["crown"] + 0.3 - 0.2))
        planted = metal + m3d.Manifold.sphere(0.2, 32).translate([float(v) for v in at])
        assert over_table(planted, stones) > 0.25, (key, over_table(planted, stones))


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print(name, "OK")
