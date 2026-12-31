"""Every head and setting of the library writes the seat it cuts on its metal (seats.read_seats), and the pictures'
seat check (seat_stones.fill) refuses each of its stones left out in turn and passes the piece with all of them.

    cd engine && PYTHONPATH=$PWD python -P test_seat_record_library.py [case ...]
"""
import sys
import warnings

import manifold3d as m3d
import numpy as np

import export
import render as R
import seat_stones as SS
import seats as S
from bench import gem_fit
from bench import pave as P
from bench.part_library import channel, flush, halo, woven
from bench.test_pave import FROM_ABOVE, ORDER, circle, dome
from cad import fancy_pave, eternity, heads as H
from cad.types import Assembly

warnings.filterwarnings("ignore")


def block(x=14.0, y=14.0, z=4.0):
    return S.manifold_to_trimesh(m3d.Manifold.cube((x, y, z), True).translate((0, 0, -z / 2)))


def top(low=0.1):
    return S.frame_at([0, 0, -low], [0, 0, 1], [1, 0, 0])


def plane():
    return S.SurfacePatch("plane", np.eye(4), size_u=8, size_v=4.5)


def on_block(*sets, host=None):
    return S.apply_settings(host or block(), list(sets)), [R.stone_from_solid(g) for g in S.stone_solids(list(sets))]


def of_part(*parts):
    a = Assembly().add(*parts)
    return a.to_mesh(), a.export_stones()


def of_assembly(a):
    return a.to_mesh(), a.export_stones()


def laid(pair):
    return pair[0], [s if isinstance(s, export.Stone) else s.to_export() for s in pair[1]]


def pave_tool():
    clay = dome(1.6)
    out = P.pave(clay, [P.Field("dome", (P.C.patch(clay, FROM_ABOVE, circle(3.4)),), P.fillers(1.2))], ORDER)
    return out.metal, out.stones


CASES = {
    # seats.py
    "prong_head": lambda: on_block(S.prong_head(3.0, top())),
    "prong_head_cip": lambda: on_block(S.prong_head(3.0, top(), cast_in_place=True)),
    "cluster": lambda: on_block(S.cluster_head([(2.0, top(-0.9)), (2.0, S.frame_at([2.1, 0, 0.8], [0, 0, 1]))])),
    "halo": lambda: on_block(S.halo_head(6.5, 1.3, top(), karat=18)),
    "seat_only": lambda: on_block(S.seat_only(3.0, top(0.0), 3.0)),
    "seat_only_cip": lambda: on_block(S.seat_only(3.0, top(0.0), 3.0, cast_in_place=True)),
    "collet": lambda: on_block(S.collet_setting(2.5, top())),
    "cabochon": lambda: on_block(S.cabochon_seat(6.0, 4.0, top(0.0))),
    **{f"fancy_{n}": (lambda n=n: on_block(S.single_seat(n, 6.0, 6.0 if n in ("asscher", "round") else 4.0, top(0.0),
                                                         hole_ratio=S.RULES["hole_ratio"], cone_half_angle_deg=45.0,
                                                         cast_in_place=False, seat_fit=0.0, stone_type="diamond",
                                                         pavilion_deg=S.GEM["pavilion_deg"],
                                                         crown_deg=S.GEM["crown_deg"])))
       for n in S.FANCY_SHAPES if n != "round"},
    "fancy_cip": lambda: on_block(S.fancy_seat("oval", 6.0, 4.0, top(0.0), 3.0, cast_in_place=True)),
    "pave_field": lambda: on_block(S.pave_field(plane(), 1.3, karat=18)),
    "channel_head": lambda: on_block(S.channel_head(2.0, 3, plane())),
    "bar_head": lambda: on_block(S.bar_head(2.0, 3, top())),
    "tension": lambda: on_block(S.tension_head(4.0, S.frame_at([0, 0, 0], [0, 0, 1], [1, 0, 0])),
                                host=S.manifold_to_trimesh(
                                    m3d.Manifold.cube((3, 4, 4), True).translate((-3.1, 0, -2))
                                    + m3d.Manifold.cube((3, 4, 4), True).translate((3.1, 0, -2)))),
    # cad
    **{f"claw_{n}": (lambda n=n, L=L, W=W: of_part(H.claw_head(n, L, W, karat=18)))
       for n, L, W in (("round", 5, 5), ("oval", 7, 5), ("pear", 7, 5), ("marquise", 8, 4), ("princess", 5, 5),
                       ("emerald", 7, 5), ("cushion", 6, 5), ("heart", 6, 6))},
    **{f"bezel_{n}": (lambda n=n, L=L, W=W: of_part(H.bezel_head(n, L, W, karat=18)))
       for n, L, W in (("round", 4, 4), ("oval", 6, 4))},
    "head_halo": lambda: of_part(H.halo_head("round", 5.0, 5.0, melee_d=1.3, karat=18)),
    "head_cluster": lambda: of_part(H.cluster_head(
        [{"shape": "round", "L": 3.0, "W": 3.0, "x": 0.0, "y": 0.0},
         {"shape": "round", "L": 2.0, "W": 2.0, "x": 2.75, "y": 0.0}], karat=18)),
    "head_pave": lambda: of_part(H.pave_field(5.0, 5.0, 1.2, karat=18)),
    "head_pave_band": lambda: of_part(H.pave_band(17.0, 1.8, 3.0, 60.0, 1.3, karat=18)),
    "fancy_pave": lambda: of_assembly(fancy_pave.build("princess", 2.0, 2.0, 17.3)),
    "eternity": lambda: of_assembly(eternity.build(2.0, 17.3)),
    # bench
    "line_channel": lambda: laid(channel.along(np.stack([14 * np.cos(np.linspace(0, 1.5, 60)),
                                                         14 * np.sin(np.linspace(0, 1.5, 60))], 1), 2.0)),
    "flush": lambda: laid(flush.set(block(14, 6, 3), [(-4, 0, 0), (0, 0, 0), (4, 0, 0)], 2.0)),
    "scalloped_halo": lambda: laid(halo.scalloped("oval", 8, 6, melee=1.3, karat=18)),
    "woven": lambda: laid(woven.claws(6.5, 6)),
    "pave_tool": pave_tool,
}


# Seats the search by shape reads empty on a true piece, none of them a recorded seat and all the same without this
# record work (the light hole in a tube on a flat block, the room past a channel's last stone, flush holes from behind).
# Held here so a change shows; a stone left out must add to them.
FALSE_SEATS = {"collet": 1, "line_channel": 1, "flush": 4}


def unrecorded(mesh, stones) -> list[int]:
    """The stones no record on the metal stands for."""
    seen = {k for spec, pose in mesh.metadata.get("seats") or () for _, k in gem_fit._near(stones, spec, pose)}
    return [k for k in range(len(stones)) if k not in seen]


def empty(mesh, stones, found) -> int:
    return SS.fill(mesh, stones, seats=found, invent=False)[1]["empty_seats"]


def check(name: str) -> list[str]:
    mesh, stones = CASES[name]()
    assert stones, name
    found = SS.detect_seats(mesh)
    wrong = []
    if bare := unrecorded(mesh, stones):
        wrong.append(f"no seat record for stones {bare}")
    full = empty(mesh, stones, found)
    if full != FALSE_SEATS.get(name, 0):
        wrong.append(f"{full} seats read empty with every stone in, {FALSE_SEATS.get(name, 0)} known")
    if missed := [i for i in range(len(stones)) if empty(mesh, stones[:i] + stones[i + 1:], found) <= full]:
        wrong.append(f"a missing stone goes unnoticed for {missed}")
    return [f"{name} ({len(stones)} stones): {w}" for w in wrong] or [f"{name} ({len(stones)} stones)"] * 0


if __name__ == "__main__":
    wrong = []
    for name in sys.argv[1:] or CASES:
        try:
            got = check(name)
        except Exception as e:  # noqa: BLE001  (every case is reported, then the run fails)
            got = [f"{name}: {type(e).__name__}: {e}"]
        print("FAIL " + "; ".join(got) if got else f"ok   {name}", flush=True)
        wrong += got
    assert not wrong, "\n".join(wrong)
    print("test_seat_record_library: OK")
