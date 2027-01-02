"""Self-checks for engine/parts.py (offline, no credits). Issue #68 synthetic acceptance: a 3-link tassel and an
earring pair; every part a separate watertight body; every joint ≥ 0.3; the castability `clearance` check passes
with 0 fusing pairs on the cast-in-place assembly."""
import json
import math
import sys
import tempfile
import types
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import trimesh
from PIL import Image
import manifold3d as m3d

import castability as C
import parts as PT
import seats as S

CL = PT.CL
ROOT = Path(__file__).resolve().parents[1]


HEAD = m3d.Manifold.sphere(1, 96).scale([6.5, 7, 5]).translate([0, -7, 0])


def test_plain_bar_is_closed():
    """SURFACE-26: a bar without inlay is a closed bar (its two eyes are its only holes), 0.8 mm at the front."""
    bar = PT.bar_link(6.0, 2.2, inlay=None)
    assert bar.man.genus() == 2 and len(PT.solid_bodies(bar.man)) == 1 and bar.stones == [], bar.man.genus()
    built = PT.build_part({"id": "b", "shape": "bar_link", "size_mm_est": 6.0, "width_mm": 2.2}, 18)
    assert built.man.genus() == 2 and built.stones == [], built.man.genus()
    mid = bar.man.bounding_box()
    core = m3d.Manifold.cube([0.1, 0.1, 9], True).translate([0, (mid[1] + mid[4]) / 2, 0]) ^ bar.man
    assert abs(core.volume() / 0.01 - PT.BAR_FLOOR) < 0.02, core.volume()  # the metal through the middle of the bar
    assert PT.bar_link(6.0, 2.2, inlay="onyx").man.genus() == 3  # the inlay cell keeps its light opening


def _plate(pts, t=2.0):
    return PT._plate(np.asarray(pts, float), -t / 2, t / 2)


def test_top_eye_on_notched_tops():
    """SURFACE-04, parts.top_eye_xy: on a heart, a V, a crescent and uneven horns the eye is one body with the part,
    over its centre of mass, and a bail still hangs free on its jump ring."""
    a = np.linspace(0, 2 * np.pi, 120, endpoint=False)
    heart = np.c_[16 * np.sin(a) ** 3, 13 * np.cos(a) - 5 * np.cos(2 * a) - 2 * np.cos(3 * a) - np.cos(4 * a)] * 0.5
    v = [[-8, 8], [-5, 8], [0, -3], [5, 8], [8, 8], [1.5, -8], [-1.5, -8]]
    shapes = {'heart': _plate(heart), 'v': _plate(v), 'uneven': _plate([[x, 5 if x > 4 else y] for x, y in v]),
              'shallow': _plate([[x, 7 if x == 0 else y] for x, y in v]),
              'crescent': m3d.Manifold.cylinder(2, 8, 8, 96)
              - m3d.Manifold.cylinder(4, 6.5, 6.5, 96).translate([0, 4, -1])}
    for name, head in shapes.items():
        for karat in (18, 22):
            out, p = PT.top_eye_xy(head, karat)
            assert len(PT.solid_bodies(out)) == 1, (name, len(PT.solid_bodies(out)))
            assert abs(p[0] - S.manifold_to_trimesh(head).center_mass[0]) < 0.05, (name, p)
            bail, ring, _ = PT.bail_above(p, PT.clip_bail(karat=karat), karat)
            assert min(PT.joint_gaps(out, bail.man, ring[1]).values()) >= CL, name
    halves = _plate([[-8, 0], [-5, 0], [-5, 8], [-8, 8]])
    try:  # an eye that touches nothing is refused, not returned
        PT.top_eye_xy(halves, embed=-1.0)
    except ValueError as e:
        assert 'loose' in str(e), e
    else:
        raise AssertionError('a loose eye was accepted')


def recorded_spec(cid, **root):
    """The recorded bench reading with its recorded part graph, as a customer job reads it (DesignSpec keeps no
    layout keys: hang, spacing, segment). root: the root's size, recorded in 'segment', not in the part."""
    import design_spec as D
    reads = json.loads((ROOT / 'analysis' / 'bench_complex' / 'readings.json').read_text())['readings']
    pieces = json.loads((ROOT / 'analysis' / 'multipart' / 'part_readings.json').read_text())['pieces']
    graph = [dict(p) for p in pieces[cid]['parts']]
    graph[0].update(root)
    return D.from_dict(dict(reads[cid]['design_spec'], parts=graph))


CB16 = {"size_mm_est": 20.0, "width_mm": 20.0}  # its segment.scale: 20 mm wide; 160 px high at 0.125 mm/px
CB17 = {"size_mm_est": 14.0, "width_mm": 13.6}


def test_drop_stones_sit_in_their_seats():
    """Every stone of a drop passes the delivered file's seat check (final_check: held all round, not sunk, culet
    free); a cut with no seat is refused, never sunk into solid metal."""
    import final_check as FC
    for shape, length, karat in (("round", 1.5, 18), ("round", 2.4, 22), ("pear", 3.0, 18), ("pear", 6.0, 14),
                                 ("marquise", 4.0, 18), ("oval", 5.0, 18), ("cushion", 4.0, 18),
                                 ("emerald", 5.0, 18), ("cabochon", 4.0, 18), ("trillion", 4.0, 18), ("trillion", 8.0, 18)):
        part = PT.drop(shape, length, karat=karat)
        bad = [x for x in FC._seated(S.manifold_to_trimesh(part.man), part.stones) if x.status != FC.PASS]
        assert not bad and len(PT.solid_bodies(part.man)) == 1, (shape, length, karat, [x.line() for x in bad])
    try:
        PT.drop("kite", 4.0)
    except ValueError as e:
        assert "kite" in str(e) and "4" in str(e), e
    else:
        raise AssertionError("a kite drop was built with no seat")


def plain_pair():
    """A neutral pair of our own: a pavé link on a jump ring and a pavé pear interlocked under it, 1.0 mm stones."""
    import design_spec as D
    graph = [{"id": "head", "role": "head", "build": "sculpted", "size_mm_est": 10.0, "width_mm": 10.0},
             {"id": "a1", "role": "link", "build": "engineered", "shape": "pave_link", "parent": "head",
              "joint": "jump_ring", "size_mm_est": 7.0, "width_mm": 2.6, "stone_mm": 1.0},
             {"id": "a2", "role": "drop", "build": "engineered", "shape": "pave_drop", "parent": "a1",
              "joint": "interlock", "size_mm_est": 7.0, "stone": "pear", "stone_mm": 1.0}]
    spec = D.from_dict({
        "piece": {"category": "earring", "type": "earring.chandelier", "subtypes": []},
        "view": {"angle": "front", "copies": 2, "photo_kind": "product_photo"}, "symmetry": "mirror",
        "stones": [{"role": "melee", "shape": "round", "count": 20, "arrangement": "pave_field", "setting": "pave",
                    "size_mm_est": 1.0, "size_ref": "piece_width"}],
        "metal": {"colour": "yellow", "secondary": None, "finish": ["high_polish"]},
        "findings": [{"type": "post", "detail": "friction"}], "confidence": 1.0, "parts": graph})
    return PT.part_graph(spec), spec


def test_recorded_pair():
    """CB17's recorded reading asks for 0.9 pavé: refused in 22k, with what works instead. The built pair is our own."""
    spec = recorded_spec('CB17', **CB17)
    try:
        PT.build_from_reading(HEAD, PT.part_graph(spec), spec, 22)
    except ValueError as e:
        assert all(w in str(e) for w in ('22k', '1.0 mm and up', '18k')), e
    else:
        raise AssertionError('0.9 pavé built in 22k')
    graph, spec = plain_pair()
    assert PT.build_from_reading(HEAD, graph, spec, 22).report()["min_gap_assembled_mm"] >= CL  # wire scaled once
    piece = PT.build_from_reading(HEAD, graph, spec, 18)
    rep = piece.report()
    assert rep['copies'] == 2 and rep['castings'] == 4 and len(PT.solid_bodies(piece.flat)) == 6, rep
    assert rep['min_gap_assembled_mm'] >= CL and rep['min_gap_flat_mm'] >= 1.0, rep
    assert {b['item']: b['qty'] for b in piece.bought} == {'jump ring': 2, 'ear post (friction, notched)': 2,
                                                          'friction ear back': 2}, piece.bought
    for p in piece.layout:
        bb = np.asarray(p.man.bounding_box())
        for s in p.stones:
            q = np.asarray(s.position)
            assert (q[:2] > bb[:2]).all() and (q[:2] < bb[3:5]).all(), (p.name, s)
    PT.order_part_stones(piece, spec, graph, 'cz', 18)
    rows = PT.stone_rows(piece, [])
    assert sum(r['count'] for r in rows) == len(piece.stones) == 30, rows
    assert {s.material for s in piece.stones} - {'cz'} <= {'onyx', 'red_lacquer'}, {s.material for s in piece.stones}
    marked = sum(bool(s.extra.get('cast_in_place')) for s in piece.stones)  # the delivered stones, not the hanging ones
    assert marked == sum(r['count'] for r in rows if r['cast_in_place']) > 0, (marked, rows)


def _refused(fn, *words):
    try:
        fn()
    except PT.PartsError as e:
        assert all(w in str(e) for w in words), (words, str(e))
        return
    raise AssertionError(f'not refused: {words}')


def cb16_lump():
    """What Tripo returned for CB16, in outline: the collared head with its drops and an oversized bail fused on
    (front +Z, mm); one body."""
    head = m3d.Manifold.sphere(1, 64).scale([9, 9, 7]).translate([0, -9, 0])
    head += m3d.Manifold.cylinder(5, 10, 10, 96).rotate([90, 0, 0]).translate([0, -15, 0]).scale([1, 1, 0.9])
    head += m3d.Manifold.sphere(2.5, 32).translate([0, -10, 7])
    for a in np.radians(np.linspace(-80, 80, 7)):
        x, z = 8.8 * math.sin(a), 7.9 * math.cos(a)
        head += m3d.Manifold.cylinder(4, 0.6, 0.6, 24).rotate([90, 0, 0]).translate([x, -19.5, z])
        head += m3d.Manifold.sphere(1.6, 32).translate([x, -24.4, z])
    return head + PT.ring_solid(8, 1.2).scale([0.6, 1.4, 1]).translate([0, 6.5, 0])


def test_sculpted_head():
    """The head alone comes out of the fused mesh, at the reading's size; a mesh without it is refused."""
    graph = PT.part_graph(recorded_spec('CB16', **CB16))
    lump = cb16_lump()
    assert len(lump.decompose()) == 1
    head, rep = PT.sculpted_head(lump.scale([1.3] * 3), graph)
    bb = head.bounding_box()
    assert len(PT.solid_bodies(head)) == 1 and abs(bb[3] - bb[0] - 20) < 1e-3 and abs(bb[4]) < 1e-3, rep
    assert abs(bb[4] - bb[1] - 20) <= 0.12 * 20, rep
    _refused(lambda: PT.sculpted_head(lump.scale([1, 0.6, 1]), graph), 'sculpted_part', "'head'", 'mm high')
    # the scene's +X is Tripo's front: whatever turn nonring made, it ends on +Z
    for turn in (0, 90, 200):
        T = np.eye(4)
        T[:3] = PT._rot_y(turn)
        assert np.allclose(PT.front_transform(T)[:, :3] @ T[:3, 0], [0, 0, 1])


def _fake(name, **attrs):
    mod = types.ModuleType(name)
    mod.__dict__.update(attrs)
    return mod


def run_customer_job(spec, scene, out):
    """engine/job.py run_job on a fused scene and a recorded reading. Replaced: the photo gate, the preprocessor and
    the renderer (offline); lighten, seat_detect and finish (their own tests; minutes each on this mesh)."""
    import job
    import understand as U

    def preprocess(path, copies=1):
        im = Image.open(path).convert('RGBA')
        return SimpleNamespace(image=im, mask=np.asarray(im)[..., :3].min(2) < 200, info={'method': 'fake', 'copies': {}})

    def check_many(photos, views=None):
        res = [SimpleNamespace(ok=True, reasons=[], pre=preprocess(p)) for p in photos]
        return SimpleNamespace(ok=True, primary=0, extra_views=[], results=res, requests=[], to_json=lambda: {'ok': True})
    out = Path(out)
    im = Image.new('RGB', (256, 256), 'white')
    im.paste((200, 160, 60), (70, 60, 186, 200))
    im.save(out / 'p.png')
    tm = S.manifold_to_trimesh(scene.rotate([0, 90, 0]))  # Tripo's front: +X
    tm.apply_scale(1.0 / tm.extents.max())
    tm.export(out / 's.glb')
    fakes = {'preprocess': _fake('preprocess', preprocess=preprocess, release_models=lambda: None), 'render': None,
             'lighten': None,
             'photo_gate': _fake('photo_gate', check_many=check_many), 'seat_detect': None, 'finish': None}
    before = {k: sys.modules.get(k) for k in fakes}
    sys.modules.update(fakes)
    try:
        job.run_job(out / 'p.png', None, 18, 'recommended', 'cz', out / 'job', glb=out / 's.glb', spec_key='K',
                    understand_provider=U.RecordedProvider({'K': {'spec': spec.to_dict()}}), design='K')
    except PT.PartsError:
        pass  # the job stopped: its report says where
    finally:
        for k, m in before.items():
            sys.modules.pop(k, None)
            if m is not None:
                sys.modules[k] = m
    return json.loads((out / 'job' / 'job_report.json').read_text())


def test_customer_job():
    """NOTESA-01: the recorded CB16 reading through job.run_job delivers head, bail and 7 drops as 9 separate bodies
    in the written STL, with no fusing pair; a hinge no builder makes stops the job and delivers nothing."""
    with tempfile.TemporaryDirectory() as tmp:
        r = run_customer_job(recorded_spec('CB16', **CB16), cb16_lump(), tmp)
        steps = {x['step']: x for x in r['steps']}
        assert [s for s in steps if s in ('part_graph', 'sculpted_part', 'assemble', 'findings')] == \
            ['part_graph', 'sculpted_part', 'assemble'], (list(steps), r.get('error'))
        stl = next((Path(tmp) / 'job').glob('*.stl'))
        bodies = trimesh.load(stl).split(only_watertight=False)
        assert len(bodies) == 9 and all(b.is_watertight for b in bodies), len(bodies)
        cl = steps['castability']['report']['checks']['clearance']
        assert cl['n_fusing_pairs'] == 0 and cl['touching_pairs'] == 0, cl
        assert min(steps['assemble']['report']['joints'][0][k] for k in ('ring_parent', 'ring_child')) >= CL
        took = {k: x['seconds'] for k, x in steps.items()}
        _assert_delivery_expects_the_joints_bodies(r, Path(tmp) / 'job', stl, 9)
    with tempfile.TemporaryDirectory() as tmp:
        spec = recorded_spec('CB16', **CB16)
        spec.parts[2].joint = 'hinge'
        r = run_customer_job(spec, cb16_lump(), tmp)
        assert r['status'] == 'failed' and 'part_graph' in r['error'] and "'drop 1'" in r['error'], r.get('error')
        assert not list((Path(tmp) / 'job').glob('*.stl'))
    print('customer job seconds:', took)


def _assert_delivery_expects_the_joints_bodies(report: dict, job_dir: Path, stl: Path, want: int) -> None:
    """The assembly declares its castings, and the written STL, its read-back and the delivered-file check all hold the
    job to exactly that number."""
    import final_check as FC
    import verify as V
    assert report['output']['solid'], report['output'].get('stl_integrity')
    view = V.JobView(job_dir)
    assert V.cast_bodies(view) == want, V.cast_bodies(view)
    seated = [x for x in view.final_gate.group('stone_seats') if x.name == 'stones.seated']
    assert seated and all(x.status == FC.PASS for x in seated), [x.line() for x in seated]
    status, reason, _ = V.check_watertight(view)
    assert status in (V.PASS, V.WARN), (status, reason)
    manifest = json.loads(view.file('manifest').read_text())
    assert {s['material'] for s in manifest['stone_placements']} == {'cz'}, manifest['stone_placements'][:2]
    cip = any(s.get('cast_in_place') for s in manifest['stone_placements'])
    assert cip == V.stones_cast_in_place(view), (cip, V.stones_cast_in_place(view))
    assert any('clip' in n.lower() for n in manifest['meta']['handwork']), manifest['meta']['handwork']
    got = next(x for x in FC.check_bodies(trimesh.load(stl), V.expected_delivery(view)) if x.name == 'bodies')
    assert got.status == FC.PASS, got


def test_bottom_eyes_on_a_round_part():
    """Seven eyes in an arc under a ball: each one holds, although the lowest point of its sector is further in."""
    ball = m3d.Manifold.sphere(10, 96).translate([0, -10, 0])
    out, eyes, _ = PT.bottom_eyes(ball, 7, 18, "arc", None, 180.0)
    assert len(eyes) == 7 and len(PT.solid_bodies(out)) == 1, len(PT.solid_bodies(out))


def test_drop_stones_leave_the_head_reading():
    """The stones the hanging parts carry are not seated in the sculpted root a second time (CB16's reading counts
    4 pear drops, its graph 7 round ones); the root's own pavé, eyes and accents stay."""
    for cid, size, copies in (('CB16', CB16, 1), ('CB17', CB17, 2)):
        spec = recorded_spec(cid, **size)
        graph = PT.part_graph(spec)
        rules = {'rules': [g.role for g in spec.stones], 'option': {}}
        left, _, stones = PT.head_reading(spec, None, rules, graph, copies)
        assert [g.role for g in left.stones] == stones['rules'] == ['melee', 'eye'], (cid, stones)
        assert len(spec.stones) == len(rules['rules']) > 2, 'the whole reading was changed'
    spec.stones[2].setting_detail = 'on the forehead'
    assert [g.role for g in PT.head_reading(spec, None, None, graph, 2)[0].stones] == ['melee', 'eye', 'accent']


def test_pave_drop_holds_every_stone():
    """A narrow outline keeps the beads of one side only: a border stone still takes metal on its open side."""
    from cad import quality as Q
    for shape in ('pear', 'marquise', 'oval'):
        part = PT.pave_drop(shape, karat=18)
        g = Q.stone_checks(part.man, part.stones, expected=len(part.stones))
        assert g['pass'], (shape, g['problems'])


def main():
    test_pave_drop_holds_every_stone()
    test_plain_bar_is_closed()
    test_top_eye_on_notched_tops()
    test_sculpted_head()
    test_bottom_eyes_on_a_round_part()
    test_drop_stones_leave_the_head_reading()
    test_drop_stones_sit_in_their_seats()
    test_recorded_pair()
    test_customer_job()
    print('parts OK: eyes, drops, pave and the customer job (the rest: test_parts_rules.py)')


if __name__ == '__main__':
    main()
