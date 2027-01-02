"""Every seat fits its stone, proven with solids (STONES-01, STONES-04, STONES-22).

The gem has the delivered proportions (export.CUTS), not the cutter's own cone, so a seat cannot pass by being compared
with itself. For each holder: under 0.5 % of the gem lies in metal below its girdle, the light hole
clears the culet, metal reaches over the girdle all round, and the metal is one closed solid."""

import sys
from dataclasses import replace
from pathlib import Path

import manifold3d as m3d

sys.path.insert(0, str(Path(__file__).resolve().parent))
import export
import seat_rules as SR
import seats as S

ROUNDS = (1.2, 3.0, 6.5, 9.0)
FANCY = {"oval": (8.0, 6.0), "pear": (9.0, 6.0), "marquise": (10.0, 5.0), "cushion": (6.0, 6.0),
         "princess": (5.5, 5.5), "emerald": (7.0, 5.0), "radiant": (7.0, 5.0), "asscher": (6.0, 6.0),
         "heart": (6.0, 6.0), "lozenge": (7.6, 4.88), "hexagon": (7.0, 6.0), "kite": (7.0, 5.0), "trapezoid": (6.0, 4.0),
         "halfmoon": (7.0, 3.5)}
BURIED_MAX = 0.005
UP = S.frame_at([0, 0, 0], [0, 0, 1], [1, 0, 0])


def block(depth=12.0):
    return m3d.Manifold.cube([30, 30, depth], True).translate([0, 0, -depth / 2])


def gem_at(slot):
    """The slot's gem in the delivered proportions (export.CUTS) on its girdle outline, facing +z; the height of its
    girdle's lower edge; its girdle's thickness."""
    w, frame, kind = slot
    zg = S.girdle_height(w, kind) if slot.shape == "round" else S.fancy_girdle_height(slot.shape, w)
    table, crown, girdle, pavilion = export.CUTS.get(slot.shape, export.CUTS["pear"])  # a heart is cut like a pear
    gem = S._body(S._section(slot.shape, slot.length, w), pavilion * w, girdle * w, crown * w, table)
    return gem.translate([*frame[:2, 3], frame[2, 3] + zg]), frame[2, 3] + zg, girdle * w


def buried(metal, gem, z_girdle):
    """Share of the gem's volume in metal below its girdle."""
    lower = gem.trim_by_plane([0, 0, -1], -z_girdle)
    return (metal ^ lower).volume() / gem.volume()


def holds(metal, slot, z):
    """Pieces of metal at height z that reach over the girdle outline."""
    outline = S._section(slot.shape, slot.length, slot[0]).translate(tuple(slot[1][:2, 3]))
    return len((metal.slice(float(z)) ^ outline).decompose())


def check(name, setting, host, retained=0):
    metal = S.apply_settings(host, [setting])
    assert metal.status() == m3d.Error.NoError and len(metal.decompose()) == 1, f"{name}: not one closed solid"
    slot = setting.stones[0]
    gem, zg, girdle = gem_at(slot)
    # a setter-set prong overlaps the girdle by a third of its Ø on purpose: the setter cuts the bearing into it
    # (CONVENTIONS §3), so there the seat is judged without the prongs; cast in place, everything must clear
    seat = metal if setting.post_cutters else S.apply_settings(host, [replace(setting, retainers=[])])
    b = buried(seat, gem, zg)
    assert b <= BURIED_MAX, f"{name}: {100 * b:.1f} % of the stone is in metal below its girdle"
    culet = gem.bounding_box()[2]
    under = metal ^ m3d.Manifold.cylinder(0.09, 0.05, 0.05, 16).translate([*slot[1][:2, 3], culet - 0.09])
    assert under.volume() < 1e-6, f"{name}: metal touches the culet"
    if retained:
        z = zg + girdle + 0.05
        n = holds(metal, slot, z)
        assert n >= retained, f"{name}: {n} holds over the girdle, wanted {retained}"
    return b


def test_round_seats():
    for d in ROUNDS:
        for cip in (False, True):
            kw = dict(cast_in_place=cip, seat_fit=0.03 if cip else 0.0)
            # the depth the job asks for: the girdle's height, far above the culet
            check(f"seat_only {d} cip={cip}", S.seat_only(d, UP, S.girdle_height(d), **kw), block())
            check(f"prong_head {d} cip={cip}", S.prong_head(d, UP, **kw), block(), retained=4)


def test_collets():
    for d in ROUNDS:
        st = S.collet_setting(d, UP)
        check(f"collet {d}", st, block())
        crown = S.crown_height(d)
        assert st.meta["lip"] >= max(0.15, crown / 2), (d, st.meta["lip"])
        base, lip = SR.bezel_walls(d)
        assert st.meta["base_wall"] >= base and st.meta["lip_wall"] >= lip


def test_fancy_seats():
    for shape, (L, W) in FANCY.items():
        for cip in (False, True):
            st = S.fancy_seat(shape, L, W, UP, 0.2, cast_in_place=cip, seat_fit=0.03 if cip else 0.0)
            check(f"{shape} cip={cip}", st, block())


def test_prong_reaches_over_every_crown():
    """The tip a prong is built with, measured on the metal, reaches over the girdle at every size and a setter-set
    one reaches past the table (0.3 to bend over, PR-025/PR-046); an asked height that cannot hold is raised."""
    for d in (0.9, 1.5, 2.5, 3.0, 5.0, 6.5, 9.0):
        seat = S.prong_head(d, UP)
        top = seat.retainers[0].bounding_box()[5] - seat.meta["seat_frame"][2, 3]
        assert abs(top - seat.meta["prong_height"]) < 0.01
        assert top >= S.girdle_top(d) + 0.1 + seat.meta["prong_d"] / 2 - 1e-6 or top == 1.0, (d, top)
        if d >= 3.0:
            assert top >= S.girdle_top(d) + S.crown_height(d) + 0.3 - 0.01, (d, top)
        asked = S.prong_head(d, UP, prong_height=0.6).meta["prong_height"]
        assert asked >= SR.prong_tip_set(d, S.girdle_top(d), seat.meta["prong_d"]) - 1e-9, (d, asked)
    for bad in (0.4, 3.5):
        try:
            S.prong_head(6.5, UP, prong_height=bad)
        except ValueError:
            continue
        raise AssertionError(f"prong height {bad} on a 6.5 stone must be refused")


def test_pavilion_depths_match_the_exported_gems():
    """STONES-22: the seat's pavilion per cut is the delivered gem's (export.CUTS), within 0.02 of the width."""
    for shape in S.FANCY_SHAPES:
        if shape in export.CUTS:
            ours = S.pavilion_depth(shape, 1.0)
            assert abs(ours - export.CUTS[shape][3]) < 0.02, (shape, ours, export.CUTS[shape][3])


def test_every_exported_cut_has_a_seat_that_takes_it():
    """Every cut the 3DM can draw (export.CUTS) sits in seats.fancy_seat at the ordered length and width: the seat is as
    wide as the stone at the girdle, and the gem itself (export.gem_mesh, its own outline) is clear of the metal."""
    sizes = {**FANCY, "round": (5.0, 5.0), "wedge": (7.0, 4.5), "baguette": (5.0, 2.5), "trillion": (6.0, 6.0)}
    assert set(sizes) == set(export.CUTS), set(export.CUTS) ^ set(sizes)
    for shape, (L, W) in sizes.items():
        setting = S.fancy_seat(shape, L, W, UP, depth=6.0)
        zg = S.fancy_girdle_height(shape, W)
        girdle = export.CUTS[shape][2] * W
        stone = export.Stone(shape, (W,) if shape == "round" else (L, W), (0, 0, zg + girdle / 2))
        gem = S.trimesh_to_manifold(export.gem_mesh(stone))
        cutter = setting.cutters[0]
        out = (gem - cutter).volume() / gem.volume()
        assert out < BURIED_MAX, f"{shape}: {out:.1%} of the stone lies in metal"
        x0, y0, x1, y1 = cutter.slice(zg + girdle / 2).bounds()
        box = gem.bounding_box()
        for name, seat, want in (("length", x1 - x0, box[3] - box[0]), ("width", y1 - y0, box[4] - box[1])):
            assert abs(seat - want) < 0.02, f"{shape}: the seat's {name} is {seat:.3f}, the stone's {want:.3f}"


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    print("all seat fit checks passed")
