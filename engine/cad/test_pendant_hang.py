"""cad.pendant_hang (SURFACE-04, the bail part of SURFACE-27): every bail on every top shape is one body, really joined,
open for its chain and hangs straight; a loose, blocked or crooked bail is refused. The checks measure the finished solid
with their own code, not the module's report.

    uv run python -P engine/cad/test_pendant_hang.py
"""
import json
import math
import resource
import sys
import time
from pathlib import Path

import manifold3d as m3d
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "engine")]

import export as E  # noqa: E402
import findings as F  # noqa: E402
import pendant as P  # noqa: E402
import seats  # noqa: E402
from cad import heads as HD, pendant_hang as H, pendants as PD, plan as CP  # noqa: E402
from cad.types import Assembly  # noqa: E402

THICK = 1.5
CHAIN = 1.5
CLEAR = 0.5  # vs_bail_chain_fit


def plate(points) -> m3d.Manifold:
    return m3d.CrossSection([np.asarray(points, float)]).extrude(THICK).translate([0, 0, -THICK / 2])


def heart() -> m3d.Manifold:
    t = np.linspace(0, 2 * np.pi, 160, endpoint=False)[::-1]
    y = 13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t)
    return plate(np.c_[16 * np.sin(t) ** 3, y] * 9 / 16)


def wings() -> m3d.Manifold:
    return plate([[0, -4], [11, 6], [10, 8], [0, 0], [-10, 8], [-11, 6]])


def crescent() -> m3d.Manifold:
    return m3d.Manifold.cylinder(THICK, 9, 9, 160, True) - m3d.Manifold.cylinder(4, 7.5, 7.5, 160, True).translate([0, 4, 0])


def star() -> m3d.Manifold:
    a = np.pi / 2 + np.arange(10) * np.pi / 5
    r = np.where(np.arange(10) % 2 == 0, 10, 4)
    return plate(np.c_[r * np.cos(a), r * np.sin(a)])


def disc() -> m3d.Manifold:
    return m3d.Manifold.cylinder(THICK, 8, 8, 160, True)


def lopsided() -> m3d.Manifold:
    """A plate whose highest corner is far from its balance line."""
    return plate([[-8, -6], [8, -6], [8, 2], [-6, 9], [-8, 9]])


SHAPES = {f.__name__: f for f in (heart, wings, crescent, star, disc, lopsided)}
NOTCHED = ("heart", "wings", "crescent")


def refused(call, *words) -> None:
    try:
        call()
    except ValueError as e:
        assert all(w in str(e) for w in words), f"{words} not in: {e}"
        return
    raise AssertionError(f"not refused, expected an error naming {words}")


def tilt(metal: m3d.Manifold, pivot) -> float:
    c = seats.manifold_to_trimesh(metal).center_mass
    return math.degrees(math.atan2(abs(c[0] - pivot[0]), pivot[1] - c[1]))


def chain_passes(hung: H.Hung, chain: float) -> bool:
    """A straight piece of chain with its clearance, pushed through the opening just under where the bail bears."""
    d = chain + CLEAR
    along_z = hung.dims.get("plane") == "face"
    pin = m3d.Manifold.cylinder(2 * d + 0.9, d / 2 - 0.02, d / 2 - 0.02, 48, True)  # then the chain turns up
    pin = pin if along_z else pin.rotate([0, 90, 0])
    x, y, z = hung.dims["centre"]
    return (hung.metal ^ pin.translate([x, y, z])).volume() < 2e-3


def check(name: str, body: m3d.Manifold, hung: H.Hung, chain: float) -> None:
    mesh = seats.manifold_to_trimesh(hung.metal)
    assert mesh.is_watertight and len(mesh.split(only_watertight=False)) == 1, f"{name}: not one closed body"
    assert abs((body + hung.bail).volume() - hung.metal.volume()) < 1e-3, f"{name}: body + bail is not the metal"
    # bodies, not the kernel's zero-volume crumbs of a claw head's union (under H.CRUMB_MM3; to_mesh drops them)
    assert H._shells(body + hung.bail)[0] == 1, f"{name}: body + bail falls apart"
    joint = body.volume() + hung.bail.volume() - (body + hung.bail).volume()
    assert joint > 0.1, f"{name}: the bail shares {joint:.3f} mm³ with the body"
    assert chain_passes(hung, chain), f"{name}: a {chain} mm chain does not pass"
    assert abs(tilt(hung.metal, hung.pivot) - hung.tilt_deg) < 0.05
    assert hung.tilt_deg <= 5.0, f"{name}: hangs {hung.tilt_deg}° off"


def test_every_bail_on_every_shape():
    for shape, make in SHAPES.items():
        body = make()
        for bail in H.BAILS:
            hung = H.hang(body, bail, chain_width=CHAIN)
            check(f"{shape} {bail}", body, hung, CHAIN)
            _, rep = E.clean_for_stl(seats.manifold_to_trimesh(hung.metal))
            assert E.stl_ok(rep["topology"]) == [] and rep["rods"] == 0, f"{shape} {bail}: STL needs {rep['rods']} rods"
            assert hung.dims["kind"] == bail
            assert [b["item"] for b in hung.bought] == (["jump ring"] if bail == "jump_ring" else [])


def head(*parts) -> tuple[m3d.Manifold, m3d.Manifold]:
    """(metal, stones) of a stone head turned as cad.pendant_build does, its length along +Y; coarse, for speed."""
    turn = np.array([[0.0, -1, 0, 0], [1, 0, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]])
    asm = Assembly()
    asm.add(*(HD.place(p, turn) for p in parts))
    gems = [seats.trimesh_to_manifold(E.gem_mesh(s.to_export())) for s in asm.stones()]
    return CP.union(asm, chord=0.02, angle_deg=12.0), PD.union(gems)


def cluster(size: float = 4.0, n: int = 6):
    melee = 0.55 * size
    ring = [{"shape": "round", "W": melee, "x": math.cos(a) * (size + melee) / 2, "y": math.sin(a) * (size + melee) / 2}
            for a in np.linspace(0, 2 * math.pi, n, endpoint=False)]
    return HD.cluster_head([{"shape": "round", "W": size, "x": 0.0, "y": 0.0}] + ring, karat=18)


HEADS = {"claw": lambda: head(HD.claw_head("round", 6, 6, n_claws=4, karat=18)),
         "claw princess": lambda: head(HD.claw_head("princess", 5, 5, n_claws=4, karat=18)),
         "claw pear": lambda: head(HD.claw_head("pear", 8, 5, karat=18)),
         "bezel": lambda: head(HD.bezel_head("oval", 7, 5, karat=18)),
         "halo": lambda: head(HD.claw_head("round", 6, 6, n_claws=4, karat=18), HD.halo_head("round", 6, 6, melee_d=1.3, karat=18)),
         "cluster": lambda: head(cluster())}


def test_every_bail_on_every_stone_head():
    """No plate under the bail: rails, claws and a gallery, with stones the bail must not stand in (gpd0006)."""
    for name, make in HEADS.items():
        body, stones = make()
        for bail in H.BAILS:
            hung = H.hang(body, bail, chain_width=1.0, stones=stones)
            check(f"{name} {bail}", body, hung, 1.0)
            assert (hung.bail ^ stones).volume() < 2e-3, f"{name} {bail}: the bail stands in a stone"
    seat = H.find_seat(disc())
    ring = H.stand(seat, H.flat_ring_top(F.flat_ring_bail()[0]), H.NO_STONES)
    refused(lambda: H.finish(seat, ring, "flat_ring", None, 18, stones=ring.solid), "flat_ring", "stone")


def test_notch_is_bridged_by_a_strong_bar():
    for shape in NOTCHED:
        body = SHAPES[shape]()
        seat = H.find_seat(body)
        bar = seat.body - body
        x0, y0, z0, x1, y1, z1 = bar.bounding_box()
        assert x0 < 0 < x1 and y1 - y0 >= 1.19, f"{shape}: {bar.bounding_box()}"
        assert body.bounding_box()[4] - seat.anchor[1] <= H.NOTCH_MM + 1e-6, f"{shape}: seat at {seat.anchor}"
        bare = H.find_seat(body, bridge=False)
        assert bare.body is body and bare.anchor[1] < seat.anchor[1] - 1
    assert H.find_seat(disc()).body.volume() == disc().volume()


def test_big_chains_and_karats():
    for bail in H.BAILS:
        for karat in (18, 22):
            check(f"disc {bail} {karat}k", disc(), H.hang(disc(), bail, chain_width=2.5, karat=karat), 2.5)


def test_waist_of_crossed_rods():
    """bridge=False: the loop stands in the waist, 0.4 clear of it on its post (crossrod)."""
    rods, _ = PD.hyperboloid(15, 1.9, 33.9, 32.8)
    hung = H.hang(rods, "fixed", bridge=False, post=0.4, plane="face")
    assert hung.dims["post"] >= 0.4 and len(hung.metal.decompose()) == 1 and hung.tilt_deg < 1
    ring_bottom = hung.dims["centre"][1] - hung.dims["od"] / 2
    assert abs(ring_bottom - hung.dims["anchor"][1] - hung.dims["post"]) < 0.01
    assert hung.dims["anchor"][1] < rods.bounding_box()[4] - 3, "the bail belongs in the waist"


def test_fixed_loop_lets_the_face_look_forward():
    """'side': the ring stands square to the face and only a chain running side to side passes; 'face': the reverse."""
    for plane, width in (("side", 1.0), ("face", 4.0)):
        hung = H.hang(disc(), "fixed", plane=plane)
        x0, _, _, x1, _, _ = hung.bail.bounding_box()
        assert abs(x1 - x0 - width) < 0.05, (plane, x1 - x0)
        pin = m3d.Manifold.cylinder(6.0, 0.9, 0.9, 48, True)
        c = hung.dims["centre"]
        across, through = ((hung.metal ^ q.translate(c)).volume() for q in (pin.rotate([0, 90, 0]), pin))
        assert (across < 1e-3) == (plane == "side") and (through < 1e-3) == (plane == "face"), (plane, across, through)
    refused(lambda: H.hang(disc(), "fixed", plane="top"), "plane", "top")


def test_jump_ring_hangs_free():
    H.hang(disc(), "jump_ring", inner_d=1.5, karat=22)  # the small loop grows to hold the thicker 22k ring
    hung = H.hang(heart(), "jump_ring", chain_width=CHAIN)
    ring = hung.bought[0]["solid"]
    assert (hung.metal ^ ring).volume() == 0 and hung.metal.min_gap(ring, 0.5) >= PD.INTERLOCK_MIN
    assert hung.dims["jump_ring"]["id"] >= hung.dims["wire"] + CHAIN + CLEAR, "loop wire and chain share the ring"


def test_back_bails_do_not_show():
    for shape in ("heart", "star", "disc"):
        body = SHAPES[shape]()
        for bail in H.BACK_BAILS:
            hung = H.hang(body, bail)
            shows = (hung.metal.project() - body.project()).area()
            assert shows < 0.1, f"{shape} {bail}: {shows:.2f} mm² shows"


def test_bad_bails_are_refused():
    body = disc()
    loop, _ = PD.loop_bail((0, 8.0, 0), 2.0, 1.0)
    H.fuse(body, loop, "loop")
    refused(lambda: H.fuse(body, loop.translate([0, 1, 0]), "loop"), "attach", "loop", "2 bodies")
    refused(lambda: H.fuse(body, loop.translate([0, 0.29, 0]), "loop"), "attach", "mm³ shared")  # a touch
    hole = m3d.Manifold.cylinder(6, 1, 1, 48, True)
    refused(lambda: H.check_open(body, hole.translate([0, 8.5, 0]), "loop"), "opening", "loop")
    refused(lambda: H.hang(body, "ribbon"), "ribbon")


def test_crooked_hanging_is_measured_and_refused():
    assert abs(H.hang_tilt_deg(disc(), (8.0, 8.0, 0)) - 45) < 0.1
    assert H.hang_tilt_deg(disc(), (0.0, -8.0, 0)) > 179, "a pivot under the centre of gravity turns it over"
    seat = H.find_seat(disc())
    solid, dims = PD.loop_bail((3.0, PD.top_on_line(disc(), 3.0)[1], 0), 2.0, 1.0)
    c = np.asarray(dims["centre"])
    crooked = H.Bail(solid, m3d.Manifold(), c, c + [0, 1, 0], dims)
    refused(lambda: H.finish(seat, crooked, "fixed", None, 18), "hang", "fixed", "limit")


def test_mesh_path_uses_the_same_seat():
    """SURFACE-04 where it was found: engine/pendant.py on heart and wings gave a loose bail."""
    for shape in SHAPES:
        for bail in ("drop_eye", "flat_ring", "rabbit_ear", "hidden"):
            p = P.make_pendant(SHAPES[shape](), bail=bail, chain_width=CHAIN)
            assert p.dims["bodies"] == 1 and p.dims["tilt_deg"] <= 5, (shape, bail, p.dims)
            json.dumps([p.dims, p.bought])  # the job report and the spec sheet hold plain values only
            for ring in (f for f in p.findings if not f.cast):
                assert (p.metal ^ ring.manifold()).volume() < 1e-6, f"{shape} {bail}: the jump ring is stuck"


if __name__ == "__main__":
    t0 = time.time()
    for test in [f for n, f in list(globals().items()) if n.startswith("test_")]:
        test()
        print("ok", test.__name__)
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    print(f"PASS in {time.time() - t0:.1f} s, peak {peak:.0f} MB")
