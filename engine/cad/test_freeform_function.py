"""Self-checks of engine/cad/freeform_function.py (brief 01): synthetic bodies, the finished solid measured, plain
asserts, no network. Run from the repo root:  uv run python engine/cad/test_freeform_function.py
(FREEFORM_PICTURES=<dir> also writes previews of the built pieces.)"""
import math
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
# this folder must not shadow the standard library (cad/types.py vs `types`)
sys.path[:] = [p for p in sys.path if Path(p or ".").resolve() != HERE]
sys.path.insert(0, str(HERE.parent))

import export  # noqa: E402
import manifold3d as m3d  # noqa: E402
import numpy as np  # noqa: E402
import seats  # noqa: E402

from cad import freeform_function as F  # noqa: E402
from cad.freeform_types import (  # noqa: E402
    Back,
    FingerHole,
    FreeformError,
    Pad,
    Request,
    Seat,
)

BUILT: dict = {}


def torus(major=9.6, tube=1.0):
    """A ring band around the Y axis."""
    circle = m3d.CrossSection.circle(tube, 64).translate((major, 0))
    return m3d.Manifold.revolve(circle, 180).rotate((90, 0, 0))


def disc(r=6.0, h=2.0):
    return m3d.Manifold.cylinder(h, r, r, 128, True)


def dome(r=6.0):
    return m3d.Manifold.sphere(r, 128).trim_by_plane((0, 0, 1), 0.0)


def heart(h=2.0):
    """A heart plate in XY, the notch at the top (+Y), 12 mm wide."""
    t = np.linspace(0, 2 * np.pi, 200, endpoint=False)
    x = 16 * np.sin(t) ** 3
    y = 13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t)
    p = np.c_[x, y] * 12 / 32
    if np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]) < 0:
        p = p[::-1]
    return m3d.Manifold.extrude(m3d.CrossSection([p.tolist()]), h).translate((0, 0, -h / 2))


def hollow_ring():
    """An oversize ring band (bore 19 mm) for a 17 mm finger."""
    return torus(10.5, 1.0)


def verts(man):
    return np.asarray(man.to_mesh().vert_properties)[:, :3].astype(float)


def one_body(man, n=1):
    parts = [p for p in man.decompose() if p.volume() > 1e-3]
    assert man.status() == m3d.Error.NoError and len(parts) == n, [p.volume() for p in man.decompose()]


def records(elements, element):
    return [e for e in elements if e["element"] == element]


def bore_diameter(man, axis=1):
    """Twice the smallest distance of the surface from the axis, triangle interiors included."""
    keep = [i for i in range(3) if i != axis]
    low = np.inf
    for z in np.linspace(-0.6, 0.6, 13):
        for k in range(720):
            a = 2 * math.pi * (k + 0.37) / 720
            end = np.zeros(3)
            end[keep] = 40 * math.cos(a), 40 * math.sin(a)
            start = np.zeros(3)
            start[axis] = end[axis] = z
            hits = man.ray_cast(tuple(start), tuple(end))
            if hits:
                low = min(low, hits[0].distance * 40)
    return 2 * low


def built(name, body, **kw):
    kw.setdefault("size_mm", 20.0)
    t = time.time()
    out = F.apply(body, Request(part=name, **kw))
    BUILT[name] = (out, time.time() - t)
    return out


def fails(body, expect, **kw):
    kw.setdefault("size_mm", 20.0)
    try:
        F.apply(body, Request(**kw))
    except FreeformError as e:
        assert e.step == "function" and expect in str(e), str(e)
        return str(e)
    raise AssertionError(f"no error with {expect!r}")


def check_stone(man, placement, burnished=False):
    """Independent of the module's own check: the gem from seats, its overlap, and the metal that holds it."""
    W = min(placement.size_mm)
    frame = seats.frame_at(placement.position, placement.direction, placement.x_axis)
    gem = (seats.round_brilliant(W) if placement.shape == "round"
           else seats.fancy_body(placement.shape, max(placement.size_mm), W))
    gem = seats.place(gem, seats.offset_frame(frame, dz=-0.01 * W))
    share = (man ^ gem).volume() / gem.volume()
    assert share <= 0.02, share
    n = frame[:3, 2]
    if burnished:  # a rim beside the girdle: sliding the stone any way sideways runs into metal
        for k in (0, 1):
            for s in (-1, 1):
                move = tuple(s * 0.25 * frame[:3, k])
                assert (man ^ gem.translate(move)).volume() - share * gem.volume() > 1e-4, placement.setting
    else:          # lifted by 0.15 mm the stone still meets the prongs or beads
        assert (man ^ gem.translate(tuple(0.15 * n))).volume() > 1e-3, (placement.setting, share)
    assert (man ^ gem.translate(tuple(8 * n))).volume() < 1e-6          # nothing far over the table


def test_nothing_asked():
    body = disc()
    man, stones, elements = built("plain", body, kind="pendant")
    assert stones == [] and elements == [] and abs(man.volume() - body.volume()) < 1e-6


def test_finger_hole_exact():
    hole = FingerHole(17.4)
    man, _, elements = built("ring", torus(), finger_hole=hole)
    one_body(man)
    assert abs(bore_diameter(man) - 17.4) < 2e-3, bore_diameter(man)
    assert records(elements, "finger_hole")[0]["id_mm"] == 17.4


def test_finger_hole_leaves_no_pinch_edge():
    """The band is filled down to the bore without slivers between neighbouring sectors or against the body: the
    file a reader welds has no edge with more than two faces."""
    for name, body in (("thin", torus(9.0, 0.4)), ("wide", torus(10.5, 1.0))):
        man, _, _ = built(f"pinch_{name}", body, finger_hole=FingerHole(17.0))
        mesh = seats.manifold_to_trimesh(man)
        assert len(export.pinch_edges(mesh)) == 0, (name, len(export.pinch_edges(mesh)))


def test_finger_hole_adds_metal():
    """A band wider than the finger is filled down to the exact bore; a thin wire is brought up to min_band."""
    for name, body in (("wide_ring", hollow_ring()), ("wire_ring", torus(9.0, 0.45))):
        man, _, elements = built(name, body, finger_hole=FingerHole(17.0, min_band_mm=1.0))
        one_body(man)
        assert abs(bore_diameter(man) - 17.0) < 2e-3, bore_diameter(man)
        e = records(elements, "finger_hole")[0]
        assert e["added_mm3"] > 5 and e["sectors_filled"] > 100, e
        for k in range(72):  # 1.0 mm of metal radially, measured at mid band
            a = 2 * math.pi * (k + 0.5) / 72
            hits = man.ray_cast((0, 0, 0), (30 * math.cos(a), 0, 30 * math.sin(a)))
            r = [h.distance * 30 for h in hits]
            assert abs(r[0] - 8.5) < 2e-3 and r[1] - r[0] >= 0.98, r


def test_sleeve_adds_no_flange_on_a_tapering_band():
    """A band wide at the finger and narrow outside, thinner than the sleeve: the fill follows its section, it does
    not stand out as a ledge as wide as the widest part (seen on the rg112 signet)."""
    section = [(8.9, -2.0), (8.75, 0.0), (8.9, 2.0), (9.3, 1.0), (9.45, 0.0), (9.3, -1.0)]
    body = m3d.CrossSection([section[::-1]]).revolve(256).rotate((90, 0, 0))
    man, _, _ = built("taper_ring", body, finger_hole=FingerHole(17.0))
    one_body(man)
    hits = man.ray_cast((0.0, -5.0, 9.45), (0.0, 5.0, 9.45))  # along the finger axis, at the outer radius
    widest = max(abs(-5.0 + 10.0 * h.distance) for h in hits)
    assert widest <= 1.1, widest


def width_at(man, x, z):
    """Metal intervals along the finger axis at (x, z): [(y0, y1), ...]."""
    ys = sorted(-6.0 + 12.0 * h.distance for h in man.ray_cast((x, -6.0, z), (x, 6.0, z)))
    return list(zip(ys[::2], ys[1::2]))


def test_a_round_wire_shank_that_meets_the_floor_is_not_squared():
    """A 1.04 mm round wire holds the 1.0 mm band: the margin over it filled every sector and flattened the wire."""
    hole = FingerHole(17.35)
    ring = m3d.Manifold.revolve(m3d.CrossSection.circle(0.52, 64).translate((hole.id_mm / 2 + 0.52, 0)), 360)
    _, info = F.fill_band(ring.rotate((90, 0, 0)), hole)
    assert info["sectors_filled"] == 0 and info["added_mm3"] == 0, info


def test_what_stands_beside_the_band_does_not_pull_the_fill_out_to_it():
    """A hollow head with wings wider than the band, hanging lower than the floor asks: nothing is stretched out to
    where the wings stand (they are not in its width), and since 2026-12-31 no band is laid across the hollow either:
    the first metal over the finger there is the sketch's own arch."""
    hole = FingerHole(17.3)

    def sector(r0, r1, a0, a1, z0, z1):
        a = np.radians(np.linspace(a0, a1, 90))
        ring = [(r1 * np.cos(t), r1 * np.sin(t)) for t in a] + [(r0 * np.cos(t), r0 * np.sin(t)) for t in a[::-1]]
        return m3d.CrossSection([ring]).extrude(z1 - z0).translate((0, 0, z0))

    shank = sector(8.7, 10.2, 0, 360, -2, 2) - sector(8.0, 11.0, 40, 140, -3, 3)
    arch = sector(8.7, 14.5, 30, 45, -2, 2) + sector(8.7, 14.5, 135, 150, -2, 2) + sector(13, 14.5, 30, 150, -2, 2)
    wings = sector(10.3, 14.5, 45, 135, 3, 5) + sector(13, 14.5, 45, 135, 1.9, 3.1)
    body = (shank + arch + wings).rotate((90, 0, 0))                    # bore along Y, head +Z
    filled, info = F.fill_band(body, hole)
    assert info["sectors_filled"] > 0, info
    local = filled.transform(np.linalg.inv(F.S.frame_at(hole.centre, hole.axis))[:3])
    top = np.linalg.inv(F.S.frame_at(hole.centre, hole.axis))[:3, :3] @ np.array([0.0, 0.0, 1.0])
    spans = F._radial_spans(local, float(np.arctan2(top[1], top[0])), 0.0, 40)
    assert spans[0][0] >= 13.0 - 0.05, spans


def test_the_cut_of_the_hole_keeps_the_openings_the_first_reading_found():
    """rg168, N4, rg173: the surface fit narrows an opening under the 0.4 mm the reading knows; a second reading of the
    fitted body took it for a thin band and bridged it with a wedge the sketch never had. The band is read once."""
    hole = FingerHole(17.35)
    r = hole.id_mm / 2

    def split(gap: float):
        def ring(r0, r1, z0, z1):
            both = m3d.CrossSection.circle(r1, 360) - m3d.CrossSection.circle(r0, 360)
            return both.extrude(z1 - z0).translate((0, 0, z0))
        arm = m3d.Manifold.cube((2 * r + 6, 2 * r + 6, gap), True)        # two arms, open all round
        return (ring(r, r + 1.4, -2.0, 2.0) - arm).rotate((90, 0, 0))

    sketch, fitted = split(0.7), split(0.34)
    _, info = F.fill_band(sketch, hole)
    assert info["sectors_filled"] == 0 and any(info["known"][1]), "the reading sees the opening"
    again, once = [], []
    F._finger_hole(fitted, hole, again)                      # read anew: the narrowed opening is bridged
    F._finger_hole(fitted, hole, once, info["known"])
    assert again[0]["added_mm3"] > 0.5 and once[0]["added_mm3"] < 1e-3, (again, once)


def test_the_fill_runs_on_past_the_place_that_is_under_the_floor():
    """rg154: filling only the sectors under 1.0 left steps beside them; their neighbours get the margin too."""
    hole = FingerHole(17.35)
    ring = m3d.Manifold.revolve(m3d.CrossSection.circle(0.55, 64).translate((hole.id_mm / 2 + 0.55, 0)), 360)
    ring = ring.rotate((90, 0, 0))
    thinned = ring - m3d.Manifold.cube((2.0, 3.0, 2.0), True).translate((0, 0, -(hole.id_mm / 2 + 1.0 + 0.9)))
    _, info = F.fill_band(thinned, hole)
    assert 15 <= info["sectors_filled"] <= 60, info

def test_the_fill_keeps_a_split_shank_open():
    """rg154: the sleeve spanned both arms of a split shank and filled the slot between them (FF-04)."""
    arms = [torus(9.6, 0.5).translate((0, y, 0)) for y in (-1.2, 1.2)]
    bridge = m3d.Manifold.cube((2.0, 3.0, 1.0), True).translate((0, 0, 9.6))
    man, _, _ = built("split_shank", m3d.Manifold.batch_boolean([*arms, bridge], m3d.OpType.Add),
                      finger_hole=FingerHole(17.0))
    one_body(man)
    for x, z in ((0.0, -9.0), (9.0, 0.0), (-9.0, 0.0)):  # in the arms, away from the bridge
        got = width_at(man, x, z)
        assert len(got) == 2 and got[1][0] - got[0][1] > 1.0, (x, z, got)


def test_the_fill_under_an_overhanging_head_is_as_wide_as_the_hoop():
    """CB03: under a head with no band of its own the sleeve was as wide as the head: a flat slab (FF-04)."""
    open_top = torus(9.6, 1.0) - m3d.Manifold.cube((7.0, 6.0, 6.0), True).translate((0, 0, 10.0))
    head = m3d.Manifold.cube((9.0, 8.0, 2.0), True).translate((0, 0, 10.6))
    man, _, _ = built("overhang", open_top + head, finger_hole=FingerHole(17.0))
    one_body(man)
    got = width_at(man, 0.0, 9.0)  # between the bore and the head
    assert len(got) == 1 and got[0][1] - got[0][0] <= 2.5, got


def test_a_hollow_under_the_head_stays_open():
    """The fill ran from the finger to the far wall of a hollow head and made it a solid block (FF-04). The band
    alone, laid across the hollow, was still metal the sketch does not have (N3, 2026-12-31): nothing is
    laid where the sketch has no metal within the band's depth of the finger."""
    dome = m3d.Manifold.sphere(7.0, 96) - m3d.Manifold.sphere(5.5, 96)
    dome = (dome ^ m3d.Manifold.cube((16.0, 16.0, 8.0), True).translate((0, 0, 4.0))).translate((0, 0, 8.6))
    man, _, _ = built("hollow_head", torus(9.6, 1.0) - m3d.Manifold.sphere(5.6, 96).translate((0, 0, 8.6)) + dome,
                      finger_hole=FingerHole(17.0))
    one_body(man)
    up = sorted(h.distance * 30 for h in man.ray_cast((0, 0, 0), (0, 0, 30)))
    assert len(up) == 2 and up[0] > 13.0, up               # the dome's own inner face, nothing between it and the finger
    down = sorted(h.distance * 30 for h in man.ray_cast((0, 0, 0), (0, 0, -30)))
    assert abs(down[0] - 8.5) < 2e-3 and down[1] - down[0] >= 0.98, down


def test_the_fill_does_not_reach_for_a_head_above_a_band_that_is_there():
    """rg193: beside the head's post the fill ran on from the wire band up to the head's rim: two new stubs (FF-04)."""
    plate = m3d.Manifold.cube((9.0, 4.0, 1.0), True).translate((0, 0, 11.0))
    post = m3d.Manifold.cube((1.0, 1.0, 1.6), True).translate((0, 0, 10.0))
    man, _, _ = built("floating_head", torus(9.0, 0.45) + post + plate, finger_hole=FingerHole(17.0))
    one_body(man)
    hits = sorted(h.distance * 30 for h in man.ray_cast((0, 0, 0), (9.0, 0, 28.6)))  # 3.3 mm beside the post
    assert len(hits) == 4 and hits[2] - hits[1] > 0.4, hits


def test_finger_hole_in_a_plate():
    man, _, _ = built("plate_ring", disc(11.0, 2.0).rotate((90, 0, 0)), finger_hole=FingerHole(17.0))
    one_body(man)
    assert abs(bore_diameter(man) - 17.0) < 2e-3


def test_flat_back():
    man, _, elements = built("flat", dome(), kind="brooch", back=Back("flat", depth_mm=0.7))
    one_body(man)
    v = verts(man)
    assert abs(v[:, 2].min() - 0.7) < 1e-5, v[:, 2].min()
    face = records(elements, "back")[0]["face_mm2"]
    assert abs(face - math.pi * (36 - 0.49)) < 0.5, face


def test_scooped_back():
    for name, body in (("scoop_dome", dome()), ("scoop_disc", disc(6.0, 3.0))):
        man, _, elements = built(name, body, kind="pendant", back=Back("scooped", wall_mm=0.8))
        one_body(man)
        e = records(elements, "back")[0]
        assert e["wall_measured_mm"] >= 0.8 - 0.02 and e["removed_mm3"] > 0.2 * body.volume(), e
        # measured on the finished solid along the surface normal: the hollow starts only after >= wall of metal
        if name == "scoop_dome":
            normals = [np.array([math.sin(a) * math.cos(b), math.sin(a) * math.sin(b), math.cos(a)])
                       for a in (0.05, 0.4, 0.8) for b in (0.3, 2.0, 4.4)]
            rays = [(20 * n, 0 * n) for n in normals]
        else:
            rays = [((x, y, 20), (x, y, -20)) for x, y in ((0, 0), (2, 0), (0, -3), (3, 2), (4.6, 0))]
        for start, end in rays:
            hits = man.ray_cast(tuple(start), tuple(end))
            thick = (hits[1].distance - hits[0].distance) * np.linalg.norm(np.subtract(end, start))
            assert 0.8 <= thick < 1.2, (name, start, thick)
    disc_man = BUILT["scoop_disc"][0][0]
    hits = disc_man.ray_cast((20, 0, -1.0), (-20, 0, -1.0))  # the side wall of the disc, near the open back
    assert (hits[1].distance - hits[0].distance) * 40 >= 0.8
    fails(disc(6.0, 0.6), "nothing to scoop", back=Back("scooped", wall_mm=0.8))


def test_pads():
    for name, body, pad in (("pad_heart", heart(), Pad("bail")),            # into the notch
                            ("pad_dome", dome(), Pad("post", direction=(0, 0, 1), diameter_mm=2.0)),
                            ("pad_ring", torus(), Pad("clasp", direction=(1, 0, 0))),
                            ("pad_wire", torus(9.0, 0.45), Pad("clasp", direction=(0, 0, 1), diameter_mm=2.0))):
        man, _, elements = built(name, body, pads=[pad])
        one_body(man)
        e = records(elements, "pad")[0]
        d = np.asarray(pad.direction)
        top = float(np.dot(e["top"], d))
        assert abs(float((verts(man) @ d).max()) - top) < 2e-3 or name == "pad_heart", (name, e)
        r = pad.diameter_mm / 2
        boss = math.pi * r * r * (e["height_mm"] + e["base_below_surface_mm"] + 1.0)
        assert 0.3 < e["added_mm3"] < boss, e                       # a boss, not a lump
        # the whole boss is there: a probe just under its top, 0.95 of its radius, is solid metal
        probe = seats.place(m3d.Manifold.cylinder(0.3, 0.95, 0.95, 64),
                            seats.frame_at(np.asarray(e["top"]) - 0.35 * d, d))
        assert (probe - man).volume() < 1e-3, (name, (probe - man).volume())
    heart_e = records(BUILT["pad_heart"][0][2], "pad")[0]
    assert abs(heart_e["surface"][0]) < 0.3 and heart_e["top"][1] > heart_e["surface"][1] + 0.79, heart_e
    assert records(BUILT["pad_wire"][0][2], "pad")[0]["bridged"]  # a 2 mm boss on a 0.9 mm wire


def test_pad_position_off_the_body():
    fails(disc(), "no surface", pads=[Pad("bail", position=(30, 0, 0), direction=(0, 1, 0))])


def test_prong_and_claw_seats():
    man, stones, elements = built("solitaire", torus(9.6, 1.2), finger_hole=FingerHole(17.0),
                                  seats=[Seat("round", (4.0,), (0, 0, 11), n_prongs=4)])
    one_body(man)
    assert abs(bore_diameter(man) - 17.0) < 2e-3
    check_stone(man, stones[0])
    assert records(elements, "seat")[0]["overlap_pct"] <= 2
    man, stones, _ = built("claw_dome", dome(), seats=[Seat("round", 3.0, (2, 0, 8), setting="claw", n_prongs=6)])
    one_body(man)
    check_stone(man, stones[0])


def test_a_head_over_a_thin_band_is_raised_clear_of_the_finger():
    """rg230: the culet would reach into the finger hole. The head stands higher on a footing and says by how much."""
    hole = FingerHole(17.0)
    for name, size, top in (("lift_6", 6.0, 9.5), ("lift_8", 8.0, 9.5)):
        outline = [[8.5, -3.5], [top, -3.5], [top, 3.5], [8.5, 3.5]]
        band = m3d.Manifold.revolve(m3d.CrossSection([outline]), 180).rotate((90, 0, 0))
        man, stones, elements = built(name, band, finger_hole=hole,
                                      seats=[Seat("round", size, (0, 0, top), setting="bezel")])
        one_body(man)
        seat = records(elements, "seat")[0]
        assert seat["lift_mm"] > 0.2 and "footing_mm" in seat, seat
        gem = F._gem(stones[0])
        wall = float(np.hypot(*verts(gem)[:, [0, 2]].T).min()) - hole.id_mm / 2
        assert wall >= 0.6 - 1e-3, (name, wall)
        assert bore_diameter(man) >= hole.id_mm - 2e-3, bore_diameter(man)


def test_bezel_bead_pave_flush():
    man, stones, elements = built("plate_stones", disc(8.0, 2.0), kind="pendant", seats=[
        Seat("round", 3.0, (-4, 0, 3), setting="bezel"), Seat("round", 2.0, (0, 0, 3), setting="bead"),
        Seat("round", 1.5, (3, 0, 3), setting="pave"), Seat("round", 2.0, (0, 4, 3), setting="flush")])
    one_body(man)
    assert len(stones) == 4 and len(records(elements, "seat")) == 4
    for s in stones:
        check_stone(man, s, burnished=s.setting in ("bezel", "flush"))
    man, stones, _ = built("dome_pave", dome(), seats=[
        Seat("round", 2.0, (0, 0, 9), setting="pave"),
        Seat("round", 2.0, (3, 0, 5), direction=(0.5, 0, 0.866), setting="bead"),
        Seat("round", 2.0, (-3, 0, 5), direction=(-0.5, 0, 0.866), setting="flush")])
    one_body(man)
    for s in stones:
        check_stone(man, s, burnished=s.setting == "flush")


def test_fancy_seats():
    man, stones, _ = built("fancy", disc(10.0, 2.0), kind="pendant", seats=[
        Seat("oval", (6.0, 4.0), (-4, 0, 5), x_axis=(0, 1, 0)), Seat("pear", (5.0, 3.5), (4, 0, 5), setting="bezel"),
        Seat("princess", (3.0, 3.0), (0, 6, 5), setting="claw")])
    one_body(man)
    for s in stones:
        check_stone(man, s, burnished=s.setting == "bezel")


def test_thin_body_gets_a_boss():
    man, stones, elements = built("thin", disc(6.0, 0.7), kind="pendant",
                                  seats=[Seat("round", 3.0, (0, 0, 2), setting="flush")])
    one_body(man)
    boss = records(elements, "boss_behind")[0]
    assert boss["needed_mm"] > boss["body_mm"], boss
    culet = verts(seats.round_brilliant(3.0)).min(0)[2]
    culet_z = stones[0].position[2] - 0.03 + culet
    low = man.ray_cast((0.01, 0.01, -20), (0.01, 0.01, 20))[0].distance * 40 - 20
    assert culet_z - low >= 0.6 - 1e-3, (culet_z, low)          # the wall under the culet
    check_stone(man, stones[0], burnished=True)


def test_errors_are_loud():
    fails(disc(), "runs into the stone", seats=[Seat("round", 3.0, (0, 0, 3)), Seat("round", 3.0, (1, 0, 3))])
    fails(torus(9.6, 1.0), "finger hole", finger_hole=FingerHole(17.4),
          seats=[Seat("round", 3.0, (0, 0, 11), setting="flush")])
    fails(disc(), "no surface", seats=[Seat("round", 3.0, (30, 0, 3))])
    fails(disc(), "round stones", seats=[Seat("oval", (5, 3), (0, 0, 3), setting="pave")])
    fails(disc(), "request is for 2", bodies=2)
    cuff = torus() - m3d.Manifold.cube((30, 10, 30), True).translate((15, 0, 0))
    fails(cuff, "no band", finger_hole=FingerHole(17.4))


def test_all_together_and_pair():
    man, stones, elements = built(
        "all", disc(8.0, 3.0), kind="pendant", back=Back("scooped", wall_mm=0.9),
        pads=[Pad("bail")], seats=[Seat("round", 4.0, (0, 0, 5))])
    one_body(man)
    assert [e["element"] for e in elements] == ["back", "pad", "seat"], elements
    check_stone(man, stones[0])
    low, high = verts(man).min(0), verts(man).max(0)
    assert np.allclose(low, (-8, -8, -1.5), atol=1e-3) and abs(high[1] - 8.8) < 0.01, (low, high)  # disc + pad only
    assert records(elements, "pad")[0]["added_mm3"] < 6, elements
    pair = disc(3.0).translate((-5, 0, 0)) + disc(3.0).translate((5, 0, 0))
    man, stones, _ = built("pair", pair, kind="earrings", bodies=2, back=Back("flat"),
                           seats=[Seat("round", 2.0, (-5, 0, 3)), Seat("round", 2.0, (5, 0, 3))])
    one_body(man, 2)


def pictures(out_dir):
    import export
    for name, ((man, stones, _), _) in BUILT.items():
        meshes = [(seats.manifold_to_trimesh(man), (214, 180, 110))]
        meshes += [(seats.manifold_to_trimesh(F._gem(s)), (110, 170, 230)) for s in stones]
        export.render_views(meshes, Path(out_dir) / name, size=420)


def test_an_exact_shank_takes_the_ripple_out_of_the_lower_hoop_and_leaves_the_head():
    """rg193: the general body's plain shank came out rippled; it is swept exactly and joined, the head stays."""
    hole = FingerHole(17.3)
    a = np.linspace(0, 2 * np.pi, 721)[:-1]
    outer = (hole.id_mm / 2 + 1.2 + 0.1 * np.sin(33 * a))[:, None] * np.c_[np.cos(a), np.sin(a)]
    band = m3d.CrossSection([outer]) - m3d.CrossSection.circle(hole.id_mm / 2, 720)
    head = m3d.Manifold.cube((4.0, 4.0, 2.0), True).translate((0, hole.id_mm / 2 + 2.0, 0))
    body = (band.extrude(2.0).translate((0, 0, -1.0)) + head).rotate((90, 0, 0))     # bore along Y, head +Z
    out = F.exact_shank(body, hole, width=2.0, thickness=1.2)
    assert len(out.decompose()) == 1
    local = out.transform(np.linalg.inv(F.S.frame_at(hole.centre, hole.axis))[:3])
    down = np.linalg.inv(F.S.frame_at(hole.centre, hole.axis))[:3, :3] @ np.array([0.0, 0.0, -1.0])
    bottom = float(np.arctan2(down[1], down[0]))
    radii = [F._radial_spans(local, bottom + t, 0.0, 40)[0][1] for t in np.radians(np.arange(-79.0, 80.0, 0.7))]
    assert max(radii) - min(radii) < 0.02 and abs(np.mean(radii) - (hole.id_mm / 2 + 1.2)) < 0.02, (min(radii), max(radii))
    above = m3d.Manifold.cube((30, 30, 10), True).translate((0, 0, hole.id_mm / 2 + 6.0))
    assert abs((out ^ above).volume() - (body ^ above).volume()) < 1e-3


def test_the_exact_shank_tapers_as_the_photo_measured_it():
    """Most shanks are not one section all round: width and thickness given by angle from the bottom."""
    hole = FingerHole(17.3)
    r = hole.id_mm / 2
    band = m3d.CrossSection.circle(r + 1.4, 720) - m3d.CrossSection.circle(r, 720)
    body = band.extrude(3.0).translate((0.0, 0.0, -1.5)).rotate((90, 0, 0))
    out = F.exact_shank(body, hole, section=((0, 2.0, 1.05), (30, 2.2, 1.15), (60, 2.6, 1.3), (90, 3.0, 1.4)))
    assert len(out.decompose()) == 1
    for deg, width, thickness in ((0, 2.0, 1.05), (30, 2.2, 1.15), (60, 2.6, 1.3), (-60, 2.6, 1.3)):
        a = math.radians(deg - 90.0)                              # from the bottom (-Z) of the hoop, bore along Y
        ray = m3d.Manifold.cube((8.0, 8.0, 0.02), True).translate((r + 0.5, 0.0, 0.0))
        cut = (out ^ ray.rotate((0, -math.degrees(a), 0))).rotate((0, math.degrees(a), 0))
        x0, y0, _, x1, y1, _ = cut.bounding_box()
        assert abs((y1 - y0) - width) < 0.03 and abs(x1 - (r + thickness)) < 0.02, (deg, y1 - y0, x1 - r)


def test_the_exact_shank_meets_a_shoulder_in_one_fair_surface_not_a_notch():
    """CB03: the new band under the hollow head left a crevice against the shoulders."""
    hole = FingerHole(17.3)
    r = hole.id_mm / 2
    band = m3d.CrossSection.circle(r + 1.2, 720) - m3d.CrossSection.circle(r, 720)
    # a shoulder stands on the hoop across one seam (3 o'clock); where the exact band takes over, its cut end makes a corner
    shoulder = m3d.CrossSection([[(r + 0.6, -1.4), (r + 2.6, -1.4), (r + 2.6, 1.6), (r + 0.6, 1.6)]])
    body = ((band + shoulder).extrude(2.0).translate((0, 0, -1.0))).rotate((90, 0, 0))
    probe = m3d.Manifold.sphere(0.04, 16).translate((r + 1.35, 0.0, -0.15))      # in that corner, off both faces
    out = F.exact_shank(body, hole, width=2.0, thickness=1.2)
    assert (out ^ probe).volume() > 0.9 * probe.volume(), "the notch is still open"
    assert len(out.decompose()) == 1
    v = np.asarray(out.to_mesh().vert_properties)[:, :3]
    assert np.hypot(v[:, 0], v[:, 2]).min() > r - 0.012, "the blend reached into the finger hole"    # the band's own facets
    far = m3d.Manifold.sphere(0.2, 24).translate((r + 1.45, 0.0, -2.2))       # 1.7 mm down the band: still open air
    assert (out ^ far).volume() < 1e-7


def test_a_break_at_the_edge_never_takes_most_of_the_band_away():
    """CB03 under the head: a sliver of metal at one edge and a wide break beside it are not an opening to the edge."""
    hole = FingerHole(17.3)
    r = hole.id_mm / 2
    local = m3d.Manifold.cylinder(0.05, r + 0.7, r + 0.7, 360, False).translate((0.0, 0.0, -1.5))
    extent = np.array([[-1.5, 2.5]] * F.BAND_SECTORS)
    breaks = [[(-1.45, 2.45)] for _ in range(F.BAND_SECTORS)]
    assert F._open_slots(local, breaks, extent, r, 1.2, 40.0)[0] == []


def test_a_split_that_runs_together_ends_round_and_runs_on_as_a_fading_groove():
    """A split between two rails ends in metal as a V. It stays open down to 0.4 mm, ends there with a round end, and
    the line goes on as an outside groove as deep as it is wide, gone within 2 mm: the eye still sees the line."""
    hole = FingerHole(17.3)
    r = hole.id_mm / 2
    z = lambda section, lo, hi: section.extrude(hi - lo).translate((0.0, 0.0, lo))
    local = z(m3d.CrossSection.circle(r + 1.5, 720) - m3d.CrossSection.circle(r, 720), -1.4, 1.4)
    gap = lambda deg: 1.2 - 0.8 * (deg - 200.0) / 70.0                 # 1.2 mm at 200 deg, 0.4 mm at 270 deg
    for d in range(200, 270):
        local -= m3d.Manifold.hull_points([(rr * math.cos(math.radians(a)), rr * math.sin(math.radians(a)), h)
                                           for rr in (r - 0.5, r + 2.0) for a in (d, d + 1.02)
                                           for h in (-gap(a) / 2, gap(a) / 2)])
    frame = F.S.frame_at(hole.centre, hole.axis)
    out = F._finger_hole(local.transform(frame[:3]), hole, []).transform(np.linalg.inv(frame)[:3])
    top = lambda deg, h: max((b for _, b in F._radial_spans(out, math.radians(deg), h, 40)), default=0.0)
    past = lambda mm: 270.0 + math.degrees(mm / (r + 1.5))
    assert top(262.0, 0.0) == 0.0, f"open down to the end: {top(262.0, 0.0)}"
    assert 0.2 < r + 1.5 - top(past(0.4), 0.0) < 0.45, f"a groove carries the line on: {r + 1.5 - top(past(0.4), 0.0)}"
    assert r + 1.5 - top(past(1.0), 0.0) < r + 1.5 - top(past(0.4), 0.0), f"and it fades: {r + 1.5 - top(past(1.0), 0.0)}"
    assert r + 1.5 - top(past(2.2), 0.0) < 0.02, "gone within 2 mm"
    assert r + 1.5 - top(past(0.4), 0.5) < 0.02, "no wider than the line"
    pieces = [round(p.volume(), 4) for p in out.decompose() if p.volume() > 0.001]    # apply() drops the specks
    assert len(pieces) == 1, pieces


def test_an_opening_whose_far_side_is_outside_the_hoops_width_stays_open():
    """rg154: further round, the second rail has left the band altogether; the opening begins inside the hoop's width
    and ends beyond it. Filling the part inside closes the split all the same."""
    hole = FingerHole(17.3)
    r = hole.id_mm / 2
    local = m3d.Manifold.cylinder(0.05, r + 0.7, r + 0.7, 360, False).translate((0.0, 0.0, -1.5))
    extent = np.array([[-1.4, 0.72]] * F.BAND_SECTORS)
    breaks = [[(0.3, 1.36)] for _ in range(F.BAND_SECTORS)]
    assert F._open_slots(local, breaks, extent, r, 1.2, 40.0)[0] == [(0.3, 0.72)]


def test_a_rail_leaving_the_hoops_width_keeps_its_opening():
    """rg154: the split shank's second rail leaves the band sideways, so only a sliver of it is inside the width the
    lower half says the band has. The opening beside it is still the design's."""
    hole = FingerHole(17.3)
    r = hole.id_mm / 2
    ring = m3d.CrossSection.circle(r + 0.7, 360) - m3d.CrossSection.circle(r, 360)
    upper = m3d.CrossSection.square((40.0, 20.0)).translate((-20.0, -20.0))        # local y < 0 is the head's half
    z = lambda section, lo, hi: section.extrude(hi - lo).translate((0.0, 0.0, lo))
    local = z(ring - upper, -1.4, 0.72) + z(ring ^ upper, -1.4, 0.08) + z(ring ^ upper, 0.68, 1.75)
    frame = F.S.frame_at(hole.centre, hole.axis)[:3]
    filled, info = F.fill_band(local.transform(frame), hole)
    assert info["sectors_filled"] > 0, "the thin band must be filled, or the test says nothing"
    back = filled.transform(np.linalg.inv(F.S.frame_at(hole.centre, hole.axis))[:3])
    for deg in (240.0, 270.0, 300.0):
        spans = F._radial_spans(back, math.radians(deg), 0.38, 40)
        assert not any(a < r + 1.0 for a, _ in spans), (deg, spans)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            start = time.time()
            fn()
            print(f"ok {name}  {time.time() - start:.1f} s", flush=True)
    print("slowest builds:", {k: round(s, 1) for k, (_, s) in sorted(BUILT.items(), key=lambda kv: -kv[1][1])[:5]})
    if os.environ.get("FREEFORM_PICTURES"):
        pictures(os.environ["FREEFORM_PICTURES"])
