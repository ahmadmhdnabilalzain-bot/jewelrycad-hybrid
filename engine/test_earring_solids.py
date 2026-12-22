"""The finished earring solids of SURFACE-05, -20, -21 and the post part of -27 (offline, synthetic).

    SURFACE-05  ring, shell, halo, basket and crescent studs: one casting, the boss on metal over >= 80 % of its base
    SURFACE-27  the post is really held: free in its hole, stopped sideways, and a loose part is refused
    SURFACE-20  spirals, wings and lobes give a left and a right; a disc is copied; letters read on both ears
    SURFACE-21  a hoop stays metal, opens for the lobe and is closed by a wire that is held at both ends; a modelled
                bail no chain can pass gets an eye

    uv run python engine/test_earring_solids.py
"""
import math
import sys
import time
from pathlib import Path
from types import SimpleNamespace as NS

import manifold3d as m3d
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import earring as E  # noqa: E402
import findings as F  # noqa: E402
import nonring as N  # noqa: E402

BOSS_R = F.RULES["post_boss_d"] / 2


def cyl(h, r, n=96):
    return m3d.Manifold.cylinder(h, r, r, n)


def box(x, y, z, centre=(0, 0, 0)):
    return m3d.Manifold.cube([x, y, z], True).translate(list(map(float, centre)))


def union(parts):
    return m3d.Manifold.batch_boolean(list(parts), m3d.OpType.Add)


def bodies(man):
    return sum(p.volume() > 1e-3 for p in man.decompose())


def raises(words, fn, *args, **kw):
    try:
        fn(*args, **kw)
    except ValueError as e:
        assert words in str(e), e
        return
    raise AssertionError(f"no error with {words!r}")


# ---------------------------------------------------------------- pieces

def open_ring():
    return cyl(1.5, 6) - cyl(4, 4.6).translate([0, 0, -1])


def ball_shell():
    return m3d.Manifold.sphere(5, 96) - m3d.Manifold.sphere(4.4, 96)


def studs():
    halo = open_ring() + (cyl(3, 2.6) - cyl(4, 2.0).translate([0, 0, -.5])).translate([0, 0, -.5]) + union(
        box(3, .8, .8, (3.6, 0, .7)).rotate([0, 0, a]) for a in (45, 135, 225, 315))
    crescent = cyl(1.5, 6) - cyl(4, 5).translate([0, 2.5, -1])
    return {"wire ring": m3d.CrossSection.circle(.8, 48).translate([5, 0]).revolve(96), "flat ring": open_ring(),
            "wide ring": cyl(1.5, 7) - cyl(4, 4).translate([0, 0, -1]), "closed shell": ball_shell(),
            "open shell": ball_shell().trim_by_plane([0, 0, 1], 0), "halo": halo, "crescent": crescent,
            "crescent on its tips": crescent.rotate([0, 0, 180]), "crescent on its side": crescent.rotate([0, 0, 90])}


def base_on_metal(man, at):
    """Share of the boss's circle with metal right in front of the boss, on the finished casting."""
    disc = m3d.CrossSection.circle(BOSS_R, 96).translate([float(at[0]), float(at[1])])
    return (man.slice(float(at[2]) + 0.32) ^ disc).area() / disc.area()


def spiral():
    t = np.linspace(0, 2.2 * 2 * math.pi, 90)
    r = 0.6 + 3.4 * t / t[-1]
    ridge = union(cyl(.5, .35, 16).translate([float(a * math.cos(b)), float(a * math.sin(b)), 1.0]) for a, b in zip(r, t))
    return cyl(1.2, 5) + ridge


def wing():
    return m3d.CrossSection([[(0, 0), (7, 2), (9, 6), (4, 5), (0, 3)]]).extrude(1.2) + cyl(1.2, 2.5)


def letter_f(z, h=.5):
    return (box(.5, 3, h) + box(1.6, .5, h, (.55, 1.25, 0)) + box(1.2, .5, h, (.35, .1, 0))).translate([.8, .5, z])


def torus(r, wire):
    return m3d.CrossSection.circle(wire, 32).translate([r, 0]).revolve(128)


def reading(category, ptype, findings=(), **kw):
    return NS(piece=NS(category=category, type=ptype), findings=[NS(type=t) for t in findings], stones=[],
              symmetry="mirror", main_stone=lambda: None, **kw)


# ---------------------------------------------------------------- SURFACE-05 and -27: the post

def test_posts_stand_on_metal():
    for name, body in studs().items():
        e = E.make_earring(body, finding="post")
        at = e.dims["post_seat"]["at"]
        com = E.EP.PH.centre_of_mass(body)
        share = base_on_metal(e.left, at)
        print(f"  {name}: base on metal {share:.0%}, post at {at}, {e.notes[:-1]}")
        for one in (e.left, e.right):
            assert bodies(one) == 1, (name, bodies(one))
        assert share >= 0.8, (name, share)
        assert abs(at[0] - com[0]) <= BOSS_R and at[1] >= com[1] - 1e-3, (name, at, com)
        assert [b["item"] for b in e.bought] == ["ear post (friction, notched)", "friction ear back"]
        held(name, e)


def held(name, e):
    """The bought post: free in its hole, stopped by the boss to every side, nothing of the piece behind the ear."""
    post = e.findings[0][1]
    assert (post ^ e.left).volume() < 1e-3, (name, "the post stands in metal", (post ^ e.left).volume())
    for dx, dy in ((.2, 0), (-.2, 0), (0, .2), (0, -.2)):
        assert (post.translate([dx, dy, 0]) ^ e.left).volume() > 0.01, (name, "the post is loose to", dx, dy)


def test_hollow_stud_stays_hollow():
    body = ball_shell()
    added = E.make_earring(body, finding="post").left.volume() - body.volume()
    assert 0 < added < 5, f"the post seat added {added:.1f} mm3"  # the boss alone is 4


def test_dense_sketch_is_fast():
    body = open_ring().refine_to_length(0.12)
    t = time.time()
    e = E.make_earring(body, finding="post")
    took = time.time() - t
    print(f"  {body.num_tri()} triangles: {took:.1f} s")
    assert bodies(e.left) == 1 and took < 60, took


def test_loose_parts_are_refused():
    apart = cyl(1.2, 5) + cyl(1.2, 1).translate([20, 0, 0])
    for finding in ("post", "french_hook", "none"):
        raises("2 bodies", E.make_earring, apart, finding=finding)


# ---------------------------------------------------------------- SURFACE-20: the pair

def is_mirror(e):
    flipped = e.left.mirror([1, 0, 0])
    flipped = flipped.translate([e.right.bounding_box()[0] - flipped.bounding_box()[0], 0, 0])
    return (flipped - e.right).volume() < 0.01


def test_handed_designs_come_as_left_and_right():
    disc = cyl(1.2, 5)
    lobes = {f"lobe {w}": disc + box(2 * w, w, 1.2, (5, 0, .6)) for w in (0.8, 1.6)}
    for name, body, mode in (("spiral", spiral(), "mirror"), ("wing", wing(), "mirror"), ("disc", disc, "copy"),
                             ("dome", m3d.Manifold.sphere(5, 96).trim_by_plane([0, 0, 1], 0), "copy"),
                             *((n, b, "mirror") for n, b in lobes.items())):
        e = E.make_earring(body, finding="drop_eye")
        print(f"  {name}: {e.dims['pair']}, score {e.dims['mirror_score']}")
        assert e.dims["pair"] == mode, (name, e.dims)
        assert is_mirror(e), name  # a copied piece is its own mirror image
    assert E.make_earring(disc, finding="none", symmetry="polar").dims["pair"] == "mirror"


def test_letters_read_on_both_ears():
    body, text = wing(), letter_f(1.4).translate([-1.5, 0, 0])
    e = E.make_earring(body, finding="post", text=text)
    assert e.dims["pair"] == "mirror" and bodies(e.left) == bodies(e.right) == 1
    x0, y0, _, x1, y1, z1 = text.bounding_box()
    want = text.slice(1.5)
    for one in (e.left, e.right):
        got = one.slice(1.5)
        b = got.bounds()
        moved = got.translate([x0 - b[0], y0 - b[1]])
        assert (moved ^ want).area() > 0.99 * want.area() and abs(got.area() - want.area()) < 0.01, "reversed letters"
    plain = E.make_earring(body, finding="post")  # under the letters the bodies are left and right
    assert is_mirror(plain)
    baked = E.make_earring(body + text, finding="post", lettered=True)
    assert baked.dims["pair"] == "copy" and any("lettering" in n for n in baked.notes), baked.notes
    raises("reverse the lettering", E.make_earring, body + text, pair="mirror", lettered=True)


def test_the_reading_reaches_the_pair():
    body = wing() + letter_f(1.4).translate([-1.5, 0, 0])
    for notes, mode in (("initial F stud", "copy"), ("no lettering", "mirror"), ("", "mirror")):
        _, _, rep, _ = N.build(body, reading("earring", "earring.stud", notes=notes), 18)
        assert rep["pair"] == mode, (notes, rep["pair"])


# ---------------------------------------------------------------- SURFACE-21: hoops and modelled bails

def test_hoops_stay_metal_and_close():
    oval = torus(8, 1.0).scale([1.0, 1.4, 1.0])
    for name, body in (("hoop 30", torus(14, 1.0)), ("huggie", torus(5, 1.25)), ("oval", oval),
                       ("thin", torus(10, 0.65)), ("flat band", cyl(3, 9) - cyl(6, 7.6).translate([0, 0, -1]))):
        for karat in (18, 22):
            metal, bought, rep, _ = N.build(body, reading("earring", "earring.hoop", ["finding.hoop"]), karat)
            assert bodies(metal) == 2, (name, bodies(metal))
            assert rep["volume_mm3_each"] >= 0.75 * body.volume(), (name, rep["hoop"])
            assert [b["item"] for b in bought] == ["hoop ear wire (curved to the hoop)"] and bought[0]["qty"] == 2
            hoop_works(name, E.make_earring(body, finding="hoop", karat=karat), rep["hoop"])
        print(f"  {name}: {rep['hoop']}")
    raises("no opening", E.make_earring, cyl(1.2, 5), finding="hoop")
    raises("wide", E.make_earring, torus(3, 1.0), finding="hoop")


def hoop_works(name, e, dims):
    (_, wire), metal = e.findings[0], e.left
    assert (wire ^ metal).volume() < 1e-3, (name, "the wire stands in metal", (wire ^ metal).volume())
    top = metal.bounding_box()[4]
    lobe = m3d.Manifold.cube([3.6, 40, 40], True).translate([0, dims["inner_mm"] / 2 + 20, 0])
    assert (lobe ^ metal).volume() < 1e-3 or top < dims["inner_mm"] / 2, (name, "no room for a 3.6 mm lobe")
    assert (lobe ^ wire).volume() > 1, (name, "no wire through the lobe")
    for side in (-1, 1):  # held at both ends: neither forward, back, up nor down
        half = metal ^ m3d.Manifold.cube([100, 200, 100], True).translate([side * 50, 0, 0])
        for move in ((0, .3, 0), (0, -.3, 0), (0, 0, .3), (0, 0, -.3)):
            assert (wire.translate(list(move)) ^ half).volume() > 0.01, (name, "the wire is free at", side, move)


def test_the_hoop_is_not_stripped_as_a_wire():
    scene = E.P.to_trimesh(torus(14, 1.0) + m3d.Manifold.sphere(4, 48).translate([0, -14, 0]))
    grid = N.analysis_grid(scene, cells=120, repaired=scene)
    for found in (["finding.hoop"], ["post"]):
        part = N.cast_part(scene, reading("earring", "earring.hoop", found), grid=grid)
        assert "ear_wire" not in part.report and part.report["kept_voxels_frac"] == 1.0, part.report
    assert N.earring_finding(reading("earring", "earring.huggie", ["post"])) == "hoop"
    assert N.earring_finding(reading("earring", "earring.hoop", ["finding.french_hook"])) == "french_hook"


def test_a_modelled_bail_must_pass_a_chain():
    disc = box(16, 16, 1.6)
    fake = disc + cyl(1.6, 2.4).translate([0, 9.5, -.8])
    small = fake - cyl(9, .7).translate([0, 9.8, -4])
    front = disc + (cyl(1.6, 2.6) - cyl(4, 1.5).translate([0, 0, -1])).translate([0, 10, -.8])
    side = disc + (cyl(3, 2.4) - cyl(6, 1.5).translate([0, 0, -1])).rotate([0, 90, 0]).translate([-1.5, 9.7, 0])
    for name, body, added in (("solid", fake, True), ("small hole", small, True), ("ring", front, False),
                              ("tube", side, False)):
        metal, _, rep, _ = N.build(body, reading("pendant", "pendant.charm", ["bail.fixed"]), 18)
        print(f"  {name}: {N.bail_opening_mm(body)} mm, {rep['bail']}")
        assert (rep["bail"] == "drop_eye") == added, (name, rep["bail"])
        assert bodies(metal) == 1 and N.bail_opening_mm(metal) >= (N.CHAIN_WIDTH_MM if added else 2.5), name
        assert any("modelled bail" in n for n in rep["notes"]) == added, rep["notes"]


def main():
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            t = time.time()
            fn()
            print(f"ok {name} ({time.time() - t:.1f} s)", flush=True)


if __name__ == "__main__":
    main()
