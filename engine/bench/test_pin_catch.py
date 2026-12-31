"""uv run python engine/bench/test_pin_catch.py: the pin and catch of a brooch on flat, domed and hollow backs. A sound one
passes, each way of being wrong fails with the element and the number."""
from __future__ import annotations

import csv
import json
import sys
import tempfile
from dataclasses import asdict, replace
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import export
import seats
from bench import pin_catch
from bench.know import ROOT
from bench.pin_catch import closure
from joints import JointError
from joints.check import escape_offset

NOISE_MM3 = 1e-5


def plate(long: float = 40.0, high: float = 26.0) -> m3d.Manifold:
    """An oval brooch 2 mm thick, its back at z = 0, with a boss on its face."""
    oval = m3d.Manifold.cylinder(2.0, 0.5, 0.5, 128).scale([long, high, 1])
    return oval + m3d.Manifold.sphere(4.0, 48).translate([0, -2, 2]) - m3d.Manifold.cube([99, 99, 9], True).translate([0, 0, -4.5])


def shell(long: float = 42.0, high: float = 34.0, wall: float = 0.6) -> m3d.Manifold:
    """A hollow dome open at the back, as met238030."""
    def dome(less: float) -> m3d.Manifold:
        return m3d.Manifold.sphere(1.0, 128).scale([long / 2 - less, high / 2 - less, 9 - less])
    return (dome(0) - dome(wall)).trim_by_plane((0, 0, 1), 0)


def shared(a, b) -> float:
    return abs((a ^ b).volume())


def refused(make) -> str:
    try:
        make()
    except JointError as err:
        return str(err)
    raise AssertionError('accepted')


def only(bad: list[str], word: str) -> None:
    assert bad and any(word in line for line in bad), (word, bad)


def moved(c, name: str, by):
    """The closure with one bought part soldered on in the wrong place."""
    bodies = tuple(replace(b, solid=b.solid.translate(by)) if b.name.startswith(name) and not b.cast else b
                   for b in c.joint.bodies)
    return replace(c, joint=replace(c.joint, bodies=bodies))


def test_a_plain_record_is_enough_to_check_the_finished_casting():
    """WN-04: sign-off gets the casting and numbers that survived JSON, never the solids of the closure."""
    for name, host, more in (('flat', plate(), {}), ('hollow', shell(), {}), ('22k, heavy', plate(70, 40),
                                                                            {'stem': 1.5, 'karat': 22})):
        c = closure(host, **more)
        record = pin_catch.PinBack(**json.loads(json.dumps(asdict(c.record))))
        assert record == c.record
        cast = seats.manifold_to_trimesh(c.fit(host))
        assert record.failures(cast, more.get('karat', 18)) == [], (name, record.failures(cast, more.get('karat', 18)))


def test_the_record_check_fails_each_way_of_being_wrong():
    host = plate()
    c = closure(host)
    good, metal = c.record, c.fit(host)

    def check(record=good, cast=metal):
        return record.failures(seats.manifold_to_trimesh(cast))

    def shifted(x=0.0, y=0.0, z=0.0):
        return replace(good, at=(good.at[0] + x, good.at[1] + y, good.at[2] + z))

    only(check(cast=host), 'no metal under')            # the pads were never cast
    only(check(shifted(z=-1.0)), 'no metal under')      # the pin said to stand off the back, away from its pads
    only(check(shifted(z=0.4)), 'inside the metal')     # fittings sunk into the piece
    wall = m3d.Manifold.cube([1, 3, abs(good.at[2]) + 1], True).translate([good.at[0] + 10, good.at[1], good.at[2] / 2])
    only(check(cast=metal + wall), 'inside the metal')  # something on the back in the pin's way
    low = closure(host, at=(0.0, -6.0, 0.0), length=26.0)
    only(check(low.record, low.fit(host)), 'tips forward')
    assert 'FCW-111' in refused(lambda: replace(good, length=90.0))


def test_a_sound_brooch_passes():
    for name, host, more in (('flat', plate(), {}), ('hollow', shell(), {}), ('light stem', plate(), {'stem': 0.6}),
                             ('heavy, long', plate(70, 40), {'stem': 1.5}), ('22k', plate(), {'karat': 22})):
        c = closure(host, **more)
        metal = c.fit(host)
        assert c.failures(metal) == [], (name, c.failures(metal))
        assert len(metal.decompose()) == 1
        assert 25.4 <= c.dims['length'] <= 50.8, (name, c.dims)
        print(f'  {name}: {c.dims}')


def test_the_pads_are_cast_on_the_back_and_stay_off_the_front():
    for host in (plate(), shell()):
        metal = closure(host).fit(host)
        added = metal - host
        assert added.volume() > 1
        full = m3d.Manifold.batch_hull([host])
        front = added.trim_by_plane((0, 0, 1), 0.0) - full
        assert abs(front.volume()) < 1e-3, 'a pad came through to the front'


def test_the_stem_swings_by_the_tests_own_turn():
    """Not the module's sweep: the drawn stem itself, turned about the rivet, against metal, joint and open catch."""
    from scipy.spatial.transform import Rotation
    host = plate()
    c = closure(host)
    metal = c.fit(host)
    body = {b.name: b.solid for b in c.joint.bodies}
    pivot, axis = c.frame[:, 3], c.frame[:, 0]
    fixed = metal + body['joint'] + body['joint rivet'] + body['catch'] + c.joint.release.shapes['catch ring']
    assert shared(metal + body['joint'] + body['catch'] + body['catch ring'], body['pin stem']) < NOISE_MM3
    tip = None
    for deg in np.arange(0, 90.1, 1):
        rot = Rotation.from_rotvec(np.radians(deg) * axis).as_matrix()
        stem = body['pin stem'].transform(np.column_stack([rot, pivot - rot @ pivot]))
        assert shared(fixed, stem) < NOISE_MM3, deg
        tip = stem.bounding_box()
    assert tip[2] < -20, 'open, the stem stands out of the back (-Z)'
    for ring in (body['catch ring'], c.joint.release.shapes['catch ring']):
        assert escape_offset(body['catch'], ring) is None, 'the ring falls out of the catch'


def test_the_thumb_piece_turns_the_ring_and_stays_off_the_cloth():
    """Turned from shut to open in small steps the ring meets nothing; its thumb-piece stands out of the catch to be pushed, on
    one side, and no further from the back than the shut stem's catch by more than a millimetre."""
    c = closure(plate())
    body = {b.name: b.solid for b in c.joint.bodies}
    back = np.column_stack([c.frame[:, :3].T, -c.frame[:, :3].T @ c.frame[:, 3]])       # +Z out of the back, the pin along +Y
    shut, open_, catch = (m.transform(back) for m in (body['catch ring'], c.joint.release.shapes['catch ring'], body['catch']))
    for deg in np.arange(0, 2 * pin_catch.THUMB_DEG + .1, 2):
        assert shared(shut.rotate([0, deg, 0]), catch) < NOISE_MM3, deg
    assert shared(shut.rotate([0, 2 * pin_catch.THUMB_DEG, 0]) - open_, open_ + shut) < NOISE_MM3
    x0, _, _, x1, _, z1 = catch.bounding_box()
    for ring, side in ((shut, -1), (open_, 1)):
        low, _, _, high, _, top = ring.bounding_box()
        assert max(x0 - low, high - x1) > .3, 'nothing to push'
        assert (high - x1 > x0 - low) == (side > 0), 'on the wrong side'
        assert top - z1 < 1.0, 'it stands into the cloth'


def test_something_in_the_stems_way_is_named():
    host = plate()
    c = closure(host)
    metal = c.fit(host)
    y = float(c.frame[1, 3])
    post = m3d.Manifold.cylinder(12, 0.6, 0.6, 24).translate([0, y, -11.5])
    only(c.failures(metal + post), 'travel: the stem runs into the casting')
    # met only on the way: a hook that leaves the shut stem alone
    arch = (m3d.Manifold.cylinder(8, 0.6, 0.6, 24).translate([0, y + 3, -7.5])
            + m3d.Manifold.cube([1.2, 4.0, 1.2]).translate([-0.6, y - 1.0, -7.5]))
    bad = c.failures(metal + arch)
    only(bad, 'travel: the stem runs into the casting between')
    assert not any('cloth' in line for line in bad), bad
    # a low boss leaves the swing free but no room for cloth
    only(c.failures(metal + m3d.Manifold.cylinder(1.4, 1, 1, 24).translate([0, y, -1.0])), 'cloth needs')


def test_a_back_too_short_says_what_is_missing():
    bar = m3d.Manifold.cube([22.0, 12.0, 2.0], True)
    said = refused(lambda: closure(bar))
    missing = float(said.split(' mm missing')[0].split()[-1])
    assert abs(missing - (25.4 + 2 * pin_catch.EDGE_MM - 22.0)) <= 2 * pin_catch.RUN_STEP_MM, said
    assert 'FCW-111' in said
    assert 'missing' in refused(lambda: closure(plate(), length=45.0))
    assert closure(m3d.Manifold.cube([27.0, 12.0, 2.0], True)).dims['length'] >= 25.4
    assert 'FCW-110' in refused(lambda: closure(plate(), stem=0.4))
    assert 'FCW-111' in refused(lambda: closure(plate(), length=20.0))
    assert 'no metal' in refused(lambda: closure(plate(), at=(0, 30, 0)))
    assert 'square to back' in refused(lambda: closure(plate(), up=(0, 1, 1)))


def test_a_pad_off_the_metal_fails():
    host = plate()
    c = closure(host)
    metal = c.fit(host)
    # refused while building: a hole where the catch goes
    box = c.joint.body('catch pad').solid.bounding_box()
    hole = m3d.Manifold.cylinder(9, 1, 1, 32, True).translate([(box[0] + box[3]) / 2, (box[1] + box[4]) / 2, 0])
    said = refused(lambda: closure(host - hole))
    assert 'catch pad' in said and 'off the metal' in said, said
    # found on the finished casting: the back is cut away under most of the pad, or the pad was never cast
    pad = c.joint.body('catch pad').solid
    cut = m3d.Manifold.cube([box[3] - box[0] - 0.6, 9, 9]).translate([box[0] + 0.6, box[1] - 1, 0.0]) - pad
    only(c.failures(metal - cut), 'catch pad: only')
    only(c.failures(host), 'joint pad:')
    # a pad that floats leaves two bodies, which fit refuses
    assert 'expected 1' in refused(lambda: c.fit(host.translate([0, 0, 5])))


def test_joint_and_catch_must_line_up():
    host = plate()
    c = closure(host)
    metal = c.fit(host)
    only(moved(c, 'catch', [0, 0.4, 0]).failures(metal), 'catch and pin stem overlap')
    only(moved(c, 'catch', [0, 6.0, 0]).failures(metal), 'does not rest in the catch')
    opened = replace(c, joint=replace(c.joint, bodies=tuple(
        replace(b, solid=c.joint.release.shapes['catch ring']) if b.name == 'catch ring' else b for b in c.joint.bodies)))
    only(opened.failures(metal), 'does not stop the stem from turning open')


def test_it_lies_well():
    host = plate()
    low = closure(host, at=(0, -5, 0))
    only(low.failures(low.fit(host)), 'under the centre of weight')
    c = closure(host)
    cropped = c.fit(host) - m3d.Manifold.cube([9, 99, 9], True).translate([21, 0, 0])
    only(c.failures(cropped), 'pin stem stands past the outline')


def test_without_a_place_the_pin_is_in_the_top_third():
    host = plate()
    low, high = host.bounding_box()[1], host.bounding_box()[4]
    assert closure(host).record.at[1] >= low + 2 / 3 * (high - low) - 0.01


def test_anywhere_on_the_piece():
    """The same brooch lying with its face to -Y and its top to +Z."""
    turn = np.array([[1, 0, 0, 5.0], [0, 0, -1, -3.0], [0, 1, 0, 7.0]])
    host = plate().transform(turn)
    c = closure(host, back=(0, 1, 0), up=(0, 0, 1))
    assert c.failures(c.fit(host)) == []
    joint, catch = (np.array(c.joint.body(n).solid.bounding_box()) for n in ('joint', 'catch'))
    assert joint[0] < catch[0], 'the joint sits on the left as seen from the front'


def test_bought_parts_are_in_the_3dm_and_not_in_the_stl():
    host = plate()
    c = closure(host)
    metal = trimesh.Trimesh(*_arrays(c.fit(host)))
    names = [n for n, _ in c.findings()]
    assert names == ['joint', 'joint rivet', 'catch', 'catch ring', 'pin stem'] and len(c.bought) == 4
    with tempfile.TemporaryDirectory() as out:
        files = export.deliver(out, metal, meta={'design': 'brooch', 'metal': 'gold_18k_yellow'}, findings=c.findings())
        stl = trimesh.load(files['stl'])
        assert abs(stl.volume - metal.volume) < 0.01 * metal.volume
        assert stl.bounds[0][2] > -1.0, 'something bought is in the STL'
        import rhino3dm
        held = [o.Attributes.Name for o in rhino3dm.File3dm.Read(str(files['3dm'])).Objects]
        assert all(any(n in (h or '') for h in held) for n in names), held


def _arrays(solid):
    mesh = solid.to_mesh()
    return np.asarray(mesh.vert_properties)[:, :3], np.asarray(mesh.tri_verts)


def test_the_numbers_are_the_sources():
    with open(ROOT / 'knowledge/expert/sizing_findings/findings.csv', encoding='utf-8') as f:
        rows = {r['id']: r['value'] for r in csv.DictReader(f)}
    for row, built in (('FCW-110', pin_catch.STEM_RANGE_MM), ('FCW-111', pin_catch.LENGTH_RANGE_MM)):
        assert tuple(map(float, rows[row].split('..'))) == built, row


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
