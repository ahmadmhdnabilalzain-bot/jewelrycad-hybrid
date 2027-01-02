"""Self-checks for engine/final_check.py: the final gate on the delivered files. Offline, synthetic only.

Good pieces, written with export.deliver as a job does, must pass: a plain band, a thin rounded band, a solitaire, a pavé
ring, an openwork band, an earring pair. Then one thing is broken at a time, in the files or in the metal, and the gate
must fail on that thing, by name, with its number and place: floating head, 0.30 mm side, notch, sealed void, missing
stone, missing centre, unseated stone, sunk stone, buried culet, wrong size, wrong alloy weight, an STL that is not the
3DM, overlapping shells, an open band. A missing input fails as "not measured".

    uv run python engine/test_final_check.py
"""
import json
import math
import shutil
import sys
import tempfile
import time
from dataclasses import replace
from functools import lru_cache
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh

ENGINE = Path(__file__).resolve().parent
sys.path.insert(0, str(ENGINE))
import export as E  # noqa: E402
import final_check as FC  # noqa: E402
import seats  # noqa: E402
import weight as W  # noqa: E402
from cad import heads as H  # noqa: E402
from cad.types import Assembly, Part  # noqa: E402

ID7 = 17.32
R = ID7 / 2


# ---------------------------------------------------------------- pieces

def turned(section, sections=360):
    """A solid of revolution about the finger axis (+Y) from an (r, y) polygon."""
    return m3d.CrossSection([np.asarray(section, float)]).revolve(sections).rotate([-90, 0, 0])


def band(t=1.7, w=2.6, r=R):
    return turned([(r, -w / 2), (r + t, -w / 2), (r + t, w / 2), (r, w / 2)])


def domed_band(t=1.05, w=2.0):
    a = np.linspace(0, math.pi, 48)
    return turned([(R, -w / 2), *zip(R + t * np.sin(a), -w / 2 * np.cos(a)), (R, w / 2)][:-1])


def with_head(ring, part, z):
    """The head on the ring at height z, its seats cut through both (cad.types.Assembly), the bore cleared."""
    shank = Part('shank', 'shank', ring.translate([0, 0, -z]))
    bore = m3d.Manifold.cylinder(60, R, R, 360, True).rotate([90, 0, 0])
    man = Assembly([shank, part]).union().translate([0, 0, z]) - bore
    return man, [replace(s.to_export(), position=tuple(np.add(s.position, (0, 0, z)))) for s in part.stones]


@lru_cache(None)
def solitaire():
    # 3.0 wide: in the 2.6 band the head's opening leaves walls of 0.18 mm beside it, which do not cast
    return with_head(band(w=3.0), H.claw_head('round', 5.0, 5.0, karat=18), R + 1.7 + 1.6)


@lru_cache(None)
def pave_ring():
    signet = band(t=1.7, w=5.0) + m3d.Manifold.cube([8, 5, 2.4], True).translate([0, 0, R + 1.6])
    return with_head(signet, H.pave_field(3.0, 4.0, 1.0, karat=18), R + 2.8)


@lru_cache(None)
def openwork():
    """Two 0.7 x 1.0 rails joined by posts."""
    rail = band(t=0.75, w=1.0)
    man = rail.translate([0, 2, 0]) + rail.translate([0, -2, 0])
    for a in range(0, 360, 15):
        post = m3d.Manifold.cylinder(3.4, 0.4, 0.4, 24, True).rotate([90, 0, 0]).translate([R + 0.4, 0, 0])
        man = man + post.rotate([0, a, 0])
    return man


def mesh_of(man):
    return seats.manifold_to_trimesh(man)


def expected(man, reading=(), category='ring', bodies=1, karat='18k', colour='yellow', **kw):
    return FC.Expected(category=category, bodies=bodies, inner_diameter_mm=ID7 if category == 'ring' else None,
                       karat=karat, colour=colour, stones=list(reading),
                       grams=round(W.weight_g(man.volume(), karat, colour), 2), **kw)


SOLITAIRE = (FC.ReadStones('centre', 'round', 1, 0.29),)
PAVE = (FC.ReadStones('accent', 'round', 5, 0.06),)


def deliver(tmp, man, gems=(), name='piece'):
    d = Path(tmp) / name
    shutil.rmtree(d, ignore_errors=True)
    out = E.deliver(d, mesh_of(man), list(gems), {'design': name, 'metal': 'gold_18k_yellow',
                                                  'inner_diameter_mm': ID7, 'min_wall_mm': 1.0})
    return {k: Path(out[k]) for k in ('stl', '3dm', 'manifest')}


def gate(files, exp):
    return FC.check_files(files['stl'], files['3dm'], exp, manifest=files['manifest'])


def fails(rep, *names):
    """Exactly these results fail, each with a number, a limit or a reason."""
    got = {r.name for r in rep.failing}
    assert got == set(names), f'failing {sorted(got)}, wanted {sorted(names)}\n{rep.text()}'
    for r in rep.failing:
        assert r.reason or r.limit is not None, r
    return rep


# ---------------------------------------------------------------- good pieces pass

def test_good_pieces_pass(tmp):
    earring = m3d.Manifold.sphere(4.0, 96)
    pair = earring + earring.translate([12, 0, 0])
    man, gems = solitaire()
    pave, melee = pave_ring()
    cases = {'plain': (band(), (), expected(band())),
             'domed': (domed_band(), (), expected(domed_band())),
             'solitaire': (man, gems, expected(man, SOLITAIRE)),
             'pave': (pave, melee, expected(pave, PAVE)),
             'openwork': (openwork(), (), expected(openwork())),
             'earrings': (pair, (), expected(pair, category='earring', bodies=2))}
    for name, (m, g, exp) in cases.items():
        rep = gate(deliver(tmp, m, g, name), exp)
        assert rep.passed, f'{name}:\n{rep.text()}'
        print(f'{name}: pass in {rep.seconds:.1f} s, warnings: {[r.line() for r in rep.results if r.status == "warn"]}')


def test_the_gate_finds_the_shells_of_a_mesh_once(tmp):
    """Every check that asks for the bodies of the metal asks about the same mesh: a minute each on a large piece."""
    files, real, asked = deliver(tmp, band(), name='once'), FC._shell_of_face, []
    FC._shell_of_face = lambda m: asked.append(len(m.faces)) or real(m)
    try:
        assert gate(files, expected(band())).passed
        assert len(asked) == 2, asked                   # the STL's metal and the 3DM's
        metal = mesh_of(band())
        before = FC.Shells.of(metal).volume.sum()
        metal.apply_scale(2.0)
        assert math.isclose(FC.Shells.of(metal).volume.sum(), 8 * before), 'a changed mesh is read again'
    finally:
        FC._shell_of_face = real


# ---------------------------------------------------------------- one defect at a time: the metal

def test_floating_head(tmp):
    man, gems = solitaire()
    lump = m3d.Manifold.cube([3, 3, 3], True).translate([0, 0, R + 12])
    broken = man + lump
    rep = fails(gate(deliver(tmp, broken, gems), expected(broken, SOLITAIRE)), 'bodies')
    assert '27.000 mm3' in rep.failing[0].where, rep.failing[0]


def test_a_hollow_with_no_way_out_for_a_2mm_probe(tmp):
    """CS-02, casting_rules.csv cast.hollow.escape: a pinhole lets no resin or investment out."""
    ball = m3d.Manifold.sphere(4.5, 128) - m3d.Manifold.sphere(3.2, 96)

    def drilled(d, *turns):
        hole = m3d.Manifold.cylinder(6, d / 2, d / 2, 64)
        return ball - m3d.Manifold.batch_boolean([hole.rotate([a, 0, 0]) for a in turns], m3d.OpType.Add)

    for d in (0.3, 1.2):
        r = fails(gate(deliver(tmp, drilled(d, 0), name=f'pin{d}'), expected(ball, category='pendant')), 'hollow.drain')
        assert 'no 2 mm way out' in r.text(), r.text()
    man = drilled(2.3, 0, 180)
    rep = gate(deliver(tmp, man, name='drained'), expected(man, category='pendant'))
    assert rep.passed, rep.text()


def test_a_hollow_open_all_over_or_no_bigger_than_the_probe_is_not_refused(tmp):
    """CS-02, the lead's calibration: openwork drains through its windows together, and designer files carry pockets of a
    single ball. Twelve windows are told, not refused; two pinholes stay refused."""
    ball = m3d.Manifold.sphere(4.5, 128) - m3d.Manifold.sphere(3.2, 96)
    phi = (1 + 5 ** 0.5) / 2
    ring_of = [(0, a, b * phi) for a in (-1, 1) for b in (-1, 1)]
    twelve = ring_of + [(y, z, x) for x, y, z in ring_of] + [(z, x, y) for x, y, z in ring_of]

    def drilled(d, dirs):
        holes = [m3d.Manifold.cylinder(6, d / 2, d / 2, 48).rotate(
            [0, np.degrees(np.arccos(z / np.linalg.norm((x, y, z)))), np.degrees(np.arctan2(y, x))]) for x, y, z in dirs]
        return ball - m3d.Manifold.batch_boolean(holes, m3d.OpType.Add)

    for d in (1.5, 1.0):
        man = drilled(d, twelve)
        rep = gate(deliver(tmp, man, name=f'open{d}'), expected(man, category='pendant'))
        found = [r for r in rep.results if r.name == 'hollow.drain']
        assert [r.status for r in found] == ['warn'], rep.text()
    man = drilled(1.2, [(0, 0, 1), (0, 0, -1)])
    r = fails(gate(deliver(tmp, man, name='two'), expected(man, category='pendant')), 'hollow.drain')
    assert 'no 2 mm way out' in r.text(), r.text()
    # designer file 20 drains through 1.6 mm mouths: from there up to 2 mm is the caster's note, under it a refusal
    man = drilled(1.7, [(0, 0, 1), (0, 0, -1)])
    rep = gate(deliver(tmp, man, name='mouths'), expected(man, category='pendant'))
    assert [r.status for r in rep.results if r.name == 'hollow.drain'] == ['warn'], rep.text()
    pocket = (m3d.Manifold.sphere(3.0, 96) - m3d.Manifold.sphere(1.08, 96)
              - m3d.Manifold.cylinder(5, 0.8, 0.8, 64))
    rep = gate(deliver(tmp, pocket, name='pocket'), expected(pocket, category='pendant'))
    assert [r.status for r in rep.results if r.name == 'hollow.drain'] == ['pass'], rep.text()


def test_the_drain_grid_measured_in_slabs_is_the_same_to_the_bit():
    """At 90 million cells scipy's own sums took 7 GB and the signing was killed: the slabs may change the memory, nothing else."""
    from scipy.ndimage import distance_transform_edt
    rng = np.random.default_rng(5)
    for share in (.3, .9999):                           # crowded, and so empty that whole slabs hold no metal
        air = rng.random((3 * FC.NEAR_SLAB + 7, 31, 23)) < share
        whole = distance_transform_edt(air, sampling=FC.DRAIN_PITCH_MM)
        assert np.array_equal(FC._depth(air, FC.DRAIN_PITCH_MM), whole)
        for reach in (FC.DRAIN_HOLE_MM / 2, 1.3):
            assert np.array_equal(FC._near(~air, FC.DRAIN_PITCH_MM, reach), whole < reach)
    assert not FC._near(np.zeros((70, 4, 4), bool), FC.DRAIN_PITCH_MM, 1.0).any()


def test_each_declared_casting_drains_by_itself(tmp):
    """A casting lying beside another does not shut its holes: each is cast alone. A file that declares one casting is
    read as it lies."""
    def holed(*turns, d=2.3):
        hole = m3d.Manifold.cylinder(6, d / 2, d / 2, 64)
        ball = m3d.Manifold.sphere(4.5, 128) - m3d.Manifold.sphere(3.2, 96)
        return ball - m3d.Manifold.batch_boolean([hole.rotate([a, 0, 0]) for a in turns], m3d.OpType.Add)

    lid = m3d.Manifold.cylinder(1.0, 3.0, 3.0, 96, True)
    lids = lid.translate([0, 0, 5.4]) + lid.translate([0, 0, -5.4])          # 0.55 mm clear of both mouths

    def read(man, bodies, name, castings=()):
        rep = gate(deliver(tmp, man, name=name), expected(man, category='pendant', bodies=bodies, castings=castings))
        return [r.status for r in rep.results if r.name == 'hollow.drain'], rep.text()

    apart = tuple(mesh_of(m) for m in (holed(0, 180), lids.decompose()[0], lids.decompose()[1]))
    got, text = read(holed(0, 180) + lids, 3, 'apart', apart)
    assert got == ['pass'], text
    got, text = read(holed(0, 180) + lids, 3, 'in_place')       # several bodies, not said to be cast apart
    assert got == ['fail'], text
    got, text = read(holed(0, 180) + lids, 3, 'one_go', (mesh_of(holed(0, 180) + lids),))
    assert got == ['fail'], text
    got, text = read(holed(0, 180) + lids, 1, 'undeclared')
    assert got == ['fail'], text
    other = m3d.Manifold.cube([3, 3, 3], True).translate([9, 0, 0])
    got, text = read(holed(0, d=0.3) + other, 2, 'pinhole_half')
    assert got == ['fail'], text
    room = m3d.Manifold.sphere(4.5, 128) - m3d.Manifold.sphere(3.2, 96)
    got, text = read(room + other, 2, 'sealed_room')
    assert got == ['fail'], text


def test_pavedome_one_small_hole_under_a_large_hollow_stays_refused(tmp):
    """Expected refusal, do not loosen: designer file pavedome holds 369 mm3 behind one 1.0 mm hole, which does not wash
    out, and on our own pieces the back can always be opened. 91.stl and 20.stl, which the record names, pass."""
    man = (m3d.Manifold.sphere(5.7, 128) - m3d.Manifold.sphere(4.45, 128)
           - m3d.Manifold.cylinder(8, 0.5, 0.5, 48))
    r = fails(gate(deliver(tmp, man, name='pavedome'), expected(man, category='pendant')), 'hollow.drain')
    assert 'no 2 mm way out' in r.text(), r.text()
    assert [x for x in r.results if x.name == 'hollow.drain'][0].value > 100, r.text()


def test_every_kind_of_piece(tmp):
    """The gate runs on what is no ring: no finger size, no band; a chain of links must say how many bodies it is."""
    bangle, drop = band(r=30.0), m3d.Manifold.sphere(4.0, 96)
    for kind, man in (('bracelet', bangle), ('pendant', drop), ('necklace', drop)):
        rep = gate(deliver(tmp, man, name=kind), expected(man, category=kind))
        assert rep.passed, rep.text()
        assert not {'ring.size', 'band.thickness'} & {r.name for r in rep.results}
    links = m3d.Manifold.batch_boolean([drop.translate([10 * k, 0, 0]) for k in range(5)], m3d.OpType.Add)
    files = deliver(tmp, links, name='links')
    assert gate(files, expected(links, category='bracelet', bodies=5)).passed
    fails(gate(files, expected(links, category='bracelet', bodies=6)), 'bodies')
    rep = gate(files, expected(links, category='bracelet', bodies=None))
    fails(rep, 'bodies')
    assert 'nobody declared' in rep.text(), rep.text()


def test_one_earring_of_a_pair_missing(tmp):
    one = m3d.Manifold.sphere(4.0, 96)
    fails(gate(deliver(tmp, one), expected(one, category='earring', bodies=2)), 'bodies')


def test_earring_length(tmp):
    """A drop's height and a hoop's outer diameter, on the delivered files, against the order and what can be worn."""
    def drops(h, second=None):
        return m3d.Manifold.batch_boolean([m3d.Manifold.cube([6, y, 2], True).translate([10 * i, 0, 0])
                                           for i, y in enumerate((h, second or h))], m3d.OpType.Add)

    def hoops(d):
        one = m3d.CrossSection.circle(1.0, 32).translate([d / 2 - 1, 0]).revolve(96)
        return one + one.translate([d + 3, 0, 0])

    cases = ((drops(45), 'earring.drop', None, 'pass', 45), (drops(75), 'earring.drop', None, 'warn', 75),
             (drops(95), 'earring.drop', None, 'fail', 95), (drops(95), None, None, 'fail', 95),
             (drops(45), None, None, 'warn', 45), (drops(8), 'earring.drop', None, 'warn', 8),
             (drops(95), 'earring.drop', 95.0, 'pass', 95), (drops(45), 'earring.drop', 40.0, 'fail', 45),
             (drops(42.5), 'earring.drop', 40.0, 'pass', 42.5), (drops(40, 38), 'earring.drop', 40.0, 'fail', 38),
             (hoops(30), 'earring.hoop', None, 'pass', 30), (hoops(7), 'earring.hoop', None, 'fail', 7),
             (hoops(12), 'earring.huggie', None, 'pass', 12), (hoops(70), 'earring.hoop', None, 'warn', 70),
             (hoops(30), 'earring.hoop', 28.0, 'fail', 30))
    for i, (man, kind, ordered, status, value) in enumerate(cases):
        exp = expected(man, category='earring', bodies=2, piece_type=kind, length_mm=ordered)
        rep = gate(deliver(tmp, man, name=f'earring{i}'), exp)
        r = next(r for r in rep.results if r.name == 'earring.length')
        assert r.status == status and abs(r.value - value) < 0.02 and r.limit and r.source, (kind, ordered, r)
        assert rep.passed == (status != 'fail'), rep.text()
    man = drops(4)
    rep = gate(deliver(tmp, man), expected(man, category='earring', bodies=2, piece_type='earring.stud'))
    assert rep.passed and 'earring.length' not in {r.name for r in rep.results}, rep.text()
    laid_out = drops(20) + drops(20).translate([0, 40, 0])
    rep = gate(deliver(tmp, laid_out), expected(laid_out, category='earring', bodies=4, piece_type='earring.drop'))
    assert 'laid out flat' in next(r.reason for r in rep.results if r.name == 'earring.length'), rep.text()


def wedge(a0, a1, r=40.0):
    """A sector of space round the finger axis, a0..a1 degrees (0 = +X, 90 = the head)."""
    t = np.radians(np.linspace(a0, a1, 9))
    pts = np.array([(0.0, 0.0), *zip(r * np.cos(t), r * np.sin(t))])
    return m3d.CrossSection([pts]).extrude(20).translate([0, 0, -10]).rotate([90, 0, 0])


def thinned(t, a0, a1):
    """The plain band with only t mm of metal left between two angles, cut from outside."""
    full = band()
    ring_cut = turned([(R + t, -5), (R + 5, -5), (R + 5, 5), (R + t, 5)])
    return full - (ring_cut ^ wedge(a0, a1))


def test_thin_side_and_notch(tmp):
    for name, a0, a1 in (('side', -30, 30), ('notch at the bottom', 263, 277)):
        man = thinned(0.30, a0, a1)
        rep = fails(gate(deliver(tmp, man), expected(man)), 'band.thickness')
        r = rep.failing[0]
        assert abs(r.value - 0.30) < 0.01 and r.limit == 0.80 and 'deg from the head' in r.where, r
        turned_man = man.rotate([0, 77, 0])     # the answer does not depend on where the band is thin
        again = {r.name: r for r in FC.check_band(mesh_of(turned_man), expected(man))}
        worst = min(v.value for k, v in again.items() if k.startswith('band.thickness'))
        assert abs(worst - 0.30) < 0.01, worst


def test_narrow_and_open_band(tmp):
    keep = m3d.Manifold.cube([60, 0.4, 60], True)
    man = (band() - wedge(-30, 30)) + (band() ^ wedge(-31, 31) ^ keep)
    fails(gate(deliver(tmp, man), expected(man)), 'band.width')
    gap = band() - wedge(265, 275)
    fails(gate(deliver(tmp, gap), expected(gap)), 'band.closed')
    assert gate(deliver(tmp, gap), expected(gap, open_shank=True)).passed


def test_sealed_void(tmp):
    man = band() - m3d.Manifold.cube([2, 1, 0.8], True).translate([0, 0, -R - 0.85])
    exp = expected(man)
    rep = fails(gate(deliver(tmp, man), exp), 'voids')
    assert abs(rep.failing[0].value - 1.6) < 0.01, rep.text()
    assert gate(deliver(tmp, man), replace(exp, declared_voids_mm3=[1.6])).passed


def test_overlapping_shells():
    a = mesh_of(band())
    b = mesh_of(m3d.Manifold.cube([3, 2, 3], True).translate([0, 0, R + 1.5]))
    both = trimesh.util.concatenate([a, b])
    rep = {r.name: r for r in FC.check_bodies(both, expected(band()))}
    assert rep['overlap'].status == 'fail' and rep['overlap'].value > 1, rep['overlap']
    inside_out = trimesh.Trimesh(a.vertices, a.faces[:, ::-1], process=False)
    assert {r.name: r for r in FC.check_bodies(inside_out, expected(band()))}['overlap'].status == 'fail'


def test_wrong_size(tmp):
    man = band(r=R + 0.05)
    rep = fails(gate(deliver(tmp, man), expected(man)), 'ring.size')
    assert abs(rep.failing[0].value - (ID7 + 0.10)) < 0.01, rep.failing[0]
    oval = band().scale([1.02, 1, 1])       # opened sideways: the finger still meets the narrow way
    assert abs(FC.measure_band(mesh_of(oval)).id_mm - ID7) < 0.01


# ---------------------------------------------------------------- one defect at a time: the stones

def test_a_deep_post_does_not_narrow_the_band():
    """A claw leg running far out of the band at one angle must not be read as the band's whole width there (H6)."""
    leg = m3d.Manifold.cylinder(6.0, 0.25, 0.25, 48).translate([0.0, 0.0, R + 0.1])  # up, at the head
    piece = band() + leg.rotate([0, 12, 0])
    width = FC.measure_band(seats.manifold_to_trimesh(piece)).width
    assert abs(width.min() - 2.6) < 0.15, width.min()


def test_stones(tmp):
    man, gems = solitaire()
    exp = expected(man, SOLITAIRE)
    fails(gate(deliver(tmp, man, []), exp), 'stones.count')                                     # missing
    up = [replace(gems[0], position=tuple(np.add(gems[0].position, (0, 0, 6))))]
    rep = fails(gate(deliver(tmp, man, up), exp), 'stones.seated')                              # not in its seat
    assert 'floating' in rep.failing[0].reason, rep.failing[0]
    plug = m3d.Manifold.cylinder(3.0, 2.4, 2.4, 96).translate([0, 0, R + 1.7])
    solid = man + plug
    rep = fails(gate(deliver(tmp, solid, gems), expected(solid, SOLITAIRE)), 'stones.seated')    # no seat cut: sunk
    assert any('sunk' in r.reason for r in rep.failing), rep.text()
    tip = float(np.asarray(E.gem_mesh(gems[0]).vertices)[:, 2].min())
    peg = man + m3d.Manifold.cylinder(tip + 0.25 - (R + 1.0), 0.5, 0.5, 32).translate([0, 0, R + 1.0])
    rep = fails(gate(deliver(tmp, peg, gems), expected(peg, SOLITAIRE)), 'stones.seated')
    assert any('culet' in r.reason for r in rep.failing), rep.text()


def test_missing_centre_is_seen_among_many_small_stones():
    small = [E.Stone('round', (1.0,), (i, 0, 0)) for i in range(40)]
    reading = [FC.ReadStones('centre', 'round', 1, 0.35), FC.ReadStones('accent', 'round', 40, 0.06)]
    none = trimesh.Trimesh()
    assert [r.status for r in FC._main_stone(small, reading)] == ['fail'], 'the count alone (40 of 41) would pass'
    assert [r.status for r in FC._main_stone(small + [E.Stone('round', (6.0,), (0, 0, 0))], reading)] == ['pass']
    assert FC.check_stones(none, None, reading)[0].reason.startswith('not measured')


def test_count_tolerance_is_the_plans():
    assert [FC.count_tolerance(n) for n in (1, 9, 10, 20, 21, 60)] == [0, 0, 1, 2, 4, 12]


# ---------------------------------------------------------------- one defect at a time: the papers and the files

def test_wrong_alloy_weight(tmp):
    man = band()
    files = deliver(tmp, man)
    yellow = expected(man)
    rep = fails(gate(files, replace(yellow, colour='white')), 'weight.claim')       # quoted in the yellow density
    assert 'white' in rep.failing[0].source, rep.failing[0]
    fails(gate(files, replace(yellow, karat='21k')), 'weight.claim')
    fails(gate(files, replace(yellow, volume_mm3=man.volume() * 1.3)), 'weight.volume')


def test_stl_differs_from_3dm(tmp):
    man, gems = solitaire()
    good = deliver(tmp, man, gems, 'good')
    other = deliver(tmp, band(t=1.75), gems, 'other')
    rep = gate({**good, '3dm': other['3dm']}, expected(man, SOLITAIRE))
    assert {'3dm.volume', '3dm.size'} <= {r.name for r in rep.failing}, rep.text()
    fewer = deliver(tmp, man, [], 'fewer')
    fails(gate({**good, '3dm': fewer['3dm']}, expected(man, SOLITAIRE)), 'stones.files')


def test_a_tilted_gem_is_where_the_manifest_says(tmp):
    """rhino3dm's boxes of a round gem's B-Rep hold its control points: 0.3 mm off on a stone tilted one way, and the
    tight box 0.17 mm off on one tilted two ways."""
    stones = [E.Stone(shape, dims, (1, 2, 3), tilt, 'prong')
              for shape, dims, tilt in (('round', (2.1, 2.1), (0.4187, 0, 0.9081)), ('oval', (6, 4), (0.4187, 0, 0.9081)),
                                        ('round', (2.0, 2.0), (0.35, 0.82, 0.45)), ('round', (2.0, 2.0), (-0.6, 0.6, 0.53)))]
    path = Path(tmp) / 'tilted.3dm'
    E.export_3dm(mesh_of(band()), stones, [], {}, path)
    assert FC._gems_match(FC.read_3dm(path).gems, stones).status == 'pass'
    moved = [replace(stones[0], position=(1.1, 2, 3)), *stones[1:]]
    assert FC._gems_match(FC.read_3dm(path).gems, moved).status == 'fail'


def test_shrink_scaled_stl(tmp):
    man = band()
    files = deliver(tmp, man)
    m = trimesh.load(files['stl'])
    m.apply_scale(1.02)
    m.export(files['stl'])
    assert gate(files, expected(man, scale=1.02)).passed
    assert {'ring.size', '3dm.volume'} <= {r.name for r in gate(files, expected(man)).failing}


def test_missing_input_never_passes(tmp):
    man = band()
    files = deliver(tmp, man)
    rep = gate(files, FC.Expected(category=None, bodies=None))
    assert {'bodies', 'ring.size', 'weight.claim', 'stones.count'} == {r.name for r in rep.failing}, rep.text()
    assert all(r.reason.startswith('not measured') for r in rep.failing)
    assert not gate({**files, '3dm': Path(tmp) / 'none.3dm'}, expected(man)).passed
    assert not gate({**files, 'manifest': Path(tmp) / 'none.json'}, expected(man)).passed
    assert not gate({**files, 'stl': Path(tmp) / 'none.stl'}, expected(man)).passed
    assert not FC.Report([]).passed
    json.dumps(rep.to_dict())


def test_open_stl(tmp):
    files = deliver(tmp, band())
    m = trimesh.load(files['stl'])
    trimesh.Trimesh(m.vertices, m.faces[1:], process=False).export(files['stl'])
    assert 'stl.closed' in {r.name for r in gate(files, expected(band())).failing}


def _counted(module, name, run) -> int:
    """How often run() calls module.name."""
    kept, calls = getattr(module, name), []
    try:
        setattr(module, name, lambda *a, **k: calls.append(1) or kept(*a, **k))
        run()
    finally:
        setattr(module, name, kept)
    return len(calls)


def test_the_delivered_files_are_welded_once_each(tmp):
    """Welding is most of what reading a file of 2 million faces costs: once for the STL, once for the 3DM's metal."""
    files = deliver(tmp, band())
    assert _counted(E, 'snap_weld', lambda: gate(files, expected(band()))) == 2


def test_a_clean_mesh_is_graded_once_before_it_is_written():
    assert _counted(E, 'stl_topology', lambda: E.clean_for_stl(mesh_of(band()))) == 1


def main():
    tests = [(n, f) for n, f in globals().items() if n.startswith('test_') and callable(f)]
    with tempfile.TemporaryDirectory() as tmp:
        for name, fn in tests:
            t = time.time()
            fn(tmp) if fn.__code__.co_argcount else fn()
            print(f'ok {name} ({time.time() - t:.1f} s)', flush=True)


if __name__ == '__main__':
    main()
