"""A seat in the metal without a stone is noticed in the customer's pictures: every library way of cutting a seat.

    cd engine && PYTHONPATH=$PWD python -P test_seat_record.py [case ...]

Each case is a piece built by the library with its stones. Every single stone is left out in turn and the pictures'
seat check (`seat_stones.fill`, as `render.job_piece` calls it) must refuse; with all its stones it must pass.
"""
import sys
import warnings

import manifold3d as m3d
import numpy as np
import trimesh

import render as R
import render_judge as RJ
import seat_stones as SS
import seats as S
import shank
from bench import pave as P
from bench.part_library import channel, halo, woven
from bench.test_pave import FROM_ABOVE, ORDER, circle, dome
from cad import contour as K, heads as H

warnings.filterwarnings("ignore")


def arc(radius, degrees):
    a = np.radians(np.linspace(0, degrees, 60))
    return np.stack([radius * np.cos(a), radius * np.sin(a)], 1)


def band():
    return shank.make_shank(17.3, "classic", width_bottom=4, thickness_bottom=2.0, width_top=6, thickness_top=2.2)


TOP = 17.3 / 2 + 2.2


def on_band(*sets):
    ring = S.apply_settings(band(), list(sets))
    return ring, [R.stone_from_solid(g) for g in S.stone_solids(list(sets))]


def top(low=0.1):
    return S.frame_at([0, 0, TOP - low], [0, 0, 1], [1, 0, 0])


def cylinder():
    fr = np.eye(4)
    fr[:3, :3] = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]]).T
    return S.SurfacePatch("cylinder", fr, size_u=8, size_v=4.5, radius=TOP)


def of_part(part):
    metal = part.shape - K.union(part.cutters) if part.cutters else part.shape
    return S.manifold_to_trimesh(metal), [s.to_export() for s in part.stones]


def pave_tool():
    clay = dome(1.6)
    laid = P.pave(clay, [P.Field("dome", (P.C.patch(clay, FROM_ABOVE, circle(3.4)),), P.fillers(1.2))], ORDER)
    return laid.metal, laid.stones


def scalloped_halo():
    metal, stones = halo.scalloped("oval", 8, 6, melee=1.3, karat=18)
    return metal, [s.to_export() for s in stones]


def woven_head():
    metal, stone = woven.claws(6.5, 6)
    return metal, [s.to_export() for s in stone]


CASES = {
    "pave": lambda: on_band(S.pave_field(cylinder(), 1.3, karat=18)),
    "halo_and_claws": lambda: on_band(S.halo_head(6.5, 1.3, top(), centre_prongs=4, karat=18)),
    "prong": lambda: on_band(S.prong_head(3.0, top(), n_prongs=4)),
    "channel_row": lambda: on_band(S.channel_head(2.0, 5, cylinder())),
    "bar_row": lambda: on_band(S.bar_head(2.0, 4, top())),
    "collet": lambda: on_band(S.collet_setting(2.5, top())),
    "oval_seat": lambda: on_band(S.single_seat("oval", 6.0, 4.0, top(0.0))),
    "head_claws": lambda: of_part(H.claw_head("round", 5.0, 5.0, karat=18)),
    "head_oval_claws": lambda: of_part(H.claw_head("oval", 7.0, 5.0, karat=18)),
    "head_bezel": lambda: of_part(H.bezel_head("round", 4.0, 4.0, karat=18)),
    "head_halo": lambda: of_part(H.halo_head("round", 5.0, 5.0, melee_d=1.3, karat=18)),
    "head_pave": lambda: of_part(H.pave_field(5.0, 5.0, 1.2, karat=18)),
    "line_channel": lambda: channel.along(arc(14.0, 90), 2.0),
    "pave_tool": pave_tool,
    "scalloped_halo": lambda: scalloped_halo(),
    "woven": woven_head,
}


def empty(mesh, stones, seats):
    return SS.fill(mesh, stones, seats=seats, invent=False)[1]["empty_seats"]


def planted() -> list[str]:
    """The one read "seat" that is let go is the open far end of the light hole under a stone in its recorded seat.
    Everything near it stays refused. `seats=` is given by hand, so only that rule is under test."""
    cutter = S.cq_to_manifold(S.round_seat_cutter(2.0, 3.0, 0.7))                  # recorded, drilled through
    holed = m3d.Manifold.cube((10.0, 6.0, 1.6), True).translate((0, 0, -0.8)) - cutter
    mesh = S.manifold_to_trimesh(holed)
    spec, pose = mesh.metadata["seats"][0]
    stone = R.stone_from_solid(S.stone_solids([S.Setting(kind="pave", stone_d=2.0, stones=[(2.0, np.eye(4), "seat")])])[0])
    up, down = np.array([0, 0, 1.0]), np.array([0, 0, -1.0])

    def read(x, d, normal, z=-1.5):
        return SS.Seat("cut", np.array([x, 0.0, z]), normal, d)

    plug = m3d.Manifold.cylinder(0.3, 1.0, circular_segments=64).translate((0, 0, -1.2))
    plugged = S.manifold_to_trimesh(S.trimesh_to_manifold(mesh) + plug)
    bare = trimesh.Trimesh(mesh.vertices, mesh.faces, process=False)               # the same metal, no record
    other = m3d.Manifold.cube((10.0, 6.0, 4.0), True).translate((0, 0, -2.0)) - cutter \
        - cutter.rotate((180, 0, 0)).translate((0, 0, -4.0))
    two_sided = S.manifold_to_trimesh(other)
    wrong = []
    for what, metal, seat, want in (
            ("the far end of a stone's own light hole", mesh, read(0.0, 1.4, down), 0),
            ("metal between it and the stone", plugged, read(0.0, 1.4, down), 1),
            ("facing the same side as the stone", mesh, read(0.0, 1.4, up), 1),
            ("as wide as the stone", mesh, read(0.0, 2.2, down, -2.2), 1),      # past SET_DEPTH: match lets it be
            ("off the stone's axis", mesh, read(2.5, 1.4, down), 1),
            ("metal with no record", bare, read(0.0, 1.4, down), 1)):
        if (got := empty(metal, [stone], [seat])) != want:
            wrong.append(f"planted: {what}: {got} seats read empty, {want} expected")
    if not empty(two_sided, [stone], []):
        wrong.append("planted: a recorded seat on the far side, on the same axis, with no stone goes unnoticed")
    if empty(mesh, [stone], []):
        wrong.append("planted: a stone in its recorded seat reads empty")
    print("FAIL" if wrong else "ok  ", "planted", *wrong, flush=True)
    return wrong


def gate(mesh, stones, **kw) -> tuple[bool, dict]:
    """(passed, report) as render.job_piece and render_schedule ask: the fill, then the seat check."""
    rep = SS.fill(mesh, stones, invent=False, **kw)[1]
    return RJ.seat_check(rep["seats_found"], rep["stones_placed"], rep["empty_seats"],
                         faults=rep.get("faults", ())).passed, rep


def claws_without_a_cutter():
    """A claw head built with no seat cutter (claws and rails only), so its metal carries no record."""
    part = H.claw_head("round", 5.0, 5.0, karat=18)
    return S.manifold_to_trimesh(part.shape), [s.to_export() for s in part.stones]


def records() -> list[str]:
    """A claw head without a cutter, a record only part of the piece has, and the count of the photo's stones."""
    wrong = []

    def want(what, got, expected):
        if got != expected:
            wrong.append(f"records: {what}: passed={got}, {expected} expected")

    mesh, stones = claws_without_a_cutter()
    assert not mesh.metadata.get("seats"), "the case must carry no record"
    want("claws with no cutter, the stone in", gate(mesh, stones)[0], True)
    want("claws with no cutter, the stone left out", gate(mesh, [])[0], False)

    two, both = on_band(S.prong_head(3.0, top()), S.collet_setting(2.5, S.frame_at([0, TOP - 0.6, 0], [0, 1, 0])))
    two_rec = two.metadata["seats"]
    assert len(two_rec) >= 2
    want("two recorded heads, both stones in", gate(two, both)[0], True)
    part = trimesh.Trimesh(two.vertices, two.faces, process=False)
    part.metadata["seats"] = [r for r in two_rec if np.linalg.norm(r[1][:, 3] - both[0].position) < 2.0]
    assert 0 < len(part.metadata["seats"]) < len(two_rec)
    passed, rep = gate(part, both)
    want("one part's record lost, all stones in", passed, False)
    if not any("record" in f for f in rep.get("faults", ())):
        wrong.append(f"records: the lost record is not named: {rep.get('faults')}")

    mesh, stones = on_band(S.channel_head(2.0, 5, cylinder()))
    for label, kw in (("as recorded", {}), ("no search, as handed_over draws", {"seats": []})):
        want(f"the photo's count, all in, {label}", gate(mesh, stones, photo_stones=len(stones), **kw)[0], True)
        for i in range(len(stones)):
            want(f"the photo's count, stone {i} left out, {label}",
                 gate(mesh, stones[:i] + stones[i + 1:], photo_stones=len(stones), **kw)[0], False)
    print("FAIL" if wrong else "ok  ", "records", *wrong, flush=True)
    return wrong


def check(name: str) -> list[str]:
    mesh, stones = CASES[name]()
    assert stones, name
    found = SS.detect_seats(mesh)
    wrong = []
    if n := empty(mesh, stones, found):
        wrong.append(f"{name}: {n} seats read empty with all {len(stones)} stones in")
    missed = [i for i in range(len(stones)) if not empty(mesh, stones[:i] + stones[i + 1:], found)]
    if missed:
        wrong.append(f"{name}: a missing stone goes unnoticed for no. {missed} of {len(stones)}")
    print("FAIL" if wrong else "ok  ", name, f"{len(stones)} stones", *wrong, flush=True)
    return wrong


if __name__ == "__main__":
    wrong = [] if sys.argv[1:] else planted() + records()
    wrong += [w for name in (sys.argv[1:] or CASES) for w in check(name) if name not in ("planted", "records")]
    assert not wrong, "\n".join(wrong)
    print("test_seat_record: OK")
