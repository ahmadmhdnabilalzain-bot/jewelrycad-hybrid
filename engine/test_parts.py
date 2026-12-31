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


def _blob(mask, cx, cy, rx, ry):
    yy, xx = np.mgrid[:mask.shape[0], :mask.shape[1]]
    mask |= ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2 <= 1


def test_copies():
    m = np.zeros((200, 300), bool)
    _blob(m, 80, 100, 40, 80)
    _blob(m, 220, 100, 38, 78)
    c = PT.find_copies(m, expected=2)
    assert c['n'] == 2 and c['method'] == 'components', c
    # touching pair: one component, cut at the emptiest middle column
    t = np.zeros((200, 300), bool)
    _blob(t, 100, 100, 55, 80)
    _blob(t, 200, 100, 55, 80)
    c = PT.find_copies(t, expected=2)
    assert c['n'] == 2 and c['method'] == 'column_gap' and abs(c['cut_x'] - 150) <= 3, c
    assert PT.find_copies(t, expected=1)['n'] == 1
    # one copy is cropped, the larger one
    img = Image.fromarray((m * 255).astype(np.uint8)).convert('RGB')
    crop, box = PT.crop_one_copy(img, m, PT.find_copies(m, expected=2))
    assert box[0] < 100 and crop.size[0] < 120, (box, crop.size)


def test_joint_rule():
    for k in (14, 18, 21, 22):
        j = PT.joint_sizes(k)
        assert (j['eye_id'] - j['ring_wire']) / 2 >= CL, j  # ring wire through the eye hole
        assert j['pitch'] - j['eye_od'] >= CL, j  # the two eyes on one ring
        assert j['ring_wire'] >= 0.6 and j['eye_wire'] >= 0.6, j


def test_segment_and_copies():
    a = m3d.Manifold.sphere(4, 64)
    b = m3d.Manifold.sphere(2, 64).translate([0, -7, 0])
    neck = m3d.Manifold.cylinder(4, 0.4, 0.4, 24).rotate([90, 0, 0]).translate([0, -4.5, 0])
    man = a + b + neck  # a drop fused to its head by a 0.8 stem, as Tripo does
    segs = PT.segment(man)
    assert len(segs) == 2, [s['volume'] for s in segs]
    assert abs(segs[0]['volume'] - a.volume()) < 0.03 * a.volume(), segs[0]['volume']
    assert abs(sum(s['volume'] for s in segs) - man.volume()) < 0.02 * man.volume()
    fused = man + man.translate([10.5, 0, 0])  # a pair Tripo fused at a touching point
    cps = PT.split_copies(fused, 2, axis=0)
    assert len(cps) == 2 and all(abs(c.volume() - man.volume()) < 0.2 * man.volume() for c in cps)
    r = PT.reframe(m3d.Manifold.cube([1, 2, 3]), '+x')  # x → z, z → −x
    assert np.allclose(np.ptp(np.asarray(r.bounding_box()).reshape(2, 3), 0), [3, 2, 1])


HEAD = m3d.Manifold.sphere(1, 96).scale([6.5, 7, 5]).translate([0, -7, 0])
EARRING = [
    {"id": "head", "role": "head", "build": "sculpted", "hang": "row", "spacing": 3.6},
    {"id": "post", "role": "post", "build": "bought", "parent": "head", "joint": "post", "clip": "clip back"},
    # the 3-link tassel: bar link (inlay), pavé link, pavé pear drop; jump ring at the head, interlocked below
    {"id": "a1", "role": "link", "build": "engineered", "shape": "bar_link", "parent": "head", "joint": "jump_ring",
     "size_mm_est": 6.0, "width_mm": 2.2, "inlay": "onyx"},
    {"id": "a2", "role": "link", "build": "engineered", "shape": "pave_link", "parent": "a1", "joint": "interlock",
     "size_mm_est": 4.2, "width_mm": 2.6, "stone_mm": 0.9},
    {"id": "a3", "role": "drop", "build": "engineered", "shape": "pave_drop", "parent": "a2", "joint": "interlock",
     "size_mm_est": 5.0, "stone": "pear", "stone_mm": 0.9},
    # a jump-ring strand and a single bezel drop
    {"id": "b1", "role": "link", "build": "engineered", "shape": "bar_link", "parent": "head", "joint": "jump_ring",
     "size_mm_est": 5.0, "width_mm": 2.2},
    {"id": "b2", "role": "drop", "build": "engineered", "shape": "drop", "parent": "b1", "joint": "jump_ring",
     "stone": "pear", "stone_mm": 4.0},
    {"id": "c1", "role": "drop", "build": "engineered", "shape": "drop", "parent": "head", "joint": "jump_ring",
     "stone": "round", "stone_mm": 2.4},
]


def test_earring_pair():
    asm = PT.assemble_piece(HEAD, EARRING, 18)
    assert asm.missing == [] and [p.name for p in asm.parts] == ['head', 'a1', 'a2', 'a3', 'b1', 'b2', 'c1']
    for p in asm.parts:  # every part a separate watertight body
        bodies = p.man.decompose()
        assert len(bodies) == 1 and p.man.status() == m3d.Error.NoError, (p.name, len(bodies))
    kinds = {j['kind'] for j in asm.joints}
    assert kinds == {'jump_ring', 'interlock'}, kinds
    for j in asm.joints:
        gaps = [j[k] for k in ('ring_parent', 'ring_child', 'parent_child') if k in j]
        assert min(gaps) >= CL, j
    assert len(asm.rings) == 4 and asm.bought[0]['qty'] == 4
    assert any(b['item'].startswith('ear post') for b in asm.bought)
    assert len(asm.stones) > 10  # pavé melee, the onyx inlay, the bezel drops
    groups = asm.cast_groups()
    assert len(groups) == 5 and any('interlocked' in g.name for g in groups), [g.name for g in groups]
    lay = PT.layout_flat(groups)
    assert PT.sibling_gaps([m for _, m in lay], 3.0) >= 1.0
    assert all(abs(m.bounding_box()[2]) < 1e-6 for _, m in lay)  # every casting on the build plate
    # castability on the strictest case: parts AND jump rings cast in place
    tm = S.manifold_to_trimesh(asm.cast_in_place())
    rep, _ = C.analyse(np.asarray(tm.triangles), kind='earring', scale=1.0, max_points=600_000)
    cl = rep['checks']['clearance']
    assert cl['verdict'] == 'pass' and cl['n_fusing_pairs'] == 0 and cl['touching_pairs'] == 0, cl
    assert rep['repair']['bodies'] == 7 + 4, rep['repair']['bodies']
    # the pair: mirrored, one generation
    other = PT.mirror_pair(asm)
    a, b = asm.parts[1].man.bounding_box(), other.parts[1].man.bounding_box()
    assert abs(a[0] + b[3]) < 1e-6 and abs(a[3] + b[0]) < 1e-6
    return rep


def test_part_readings_are_valid_specs():
    """The recorded bench part graphs are valid DesignSpec.parts (and the schema carries the field)."""
    import json
    from pathlib import Path
    import design_spec as D
    root = Path(__file__).resolve().parents[1]
    reads = json.loads((root / 'analysis' / 'bench_complex' / 'readings.json').read_text())['readings']
    pieces = json.loads((root / 'analysis' / 'multipart' / 'part_readings.json').read_text())['pieces']
    for cid, pr in pieces.items():
        spec = D.from_dict(dict(reads[cid]['design_spec'], parts=pr['parts']))
        assert D.validate(spec) == [], (cid, D.validate(spec))
        n_sculpted = sum(p.build == 'sculpted' for p in spec.parts)
        assert spec.parts and n_sculpted == (0 if 'line' in pr else 1), (cid, n_sculpted)  # CB23: nothing to sculpt
    assert 'parts' in D.json_schema()['properties']
    bad = D.from_dict({'piece': {'category': 'earring', 'type': 'earring.drop'},
                       'parts': [{'id': 'a', 'role': 'head', 'build': 'sculpted'},
                                 {'id': 'b', 'role': 'link', 'parent': 'zz', 'joint': 'rope'}]})
    errs = D.validate(bad)
    assert any('parent' in e for e in errs) and any('joint' in e for e in errs) and any('shape' in e for e in errs), errs


def test_hinged_line():
    """CB23's hinged cluster links: one watertight link, repeated (never scaled) to the ordered length, every
    hinge ≥ 0.3 between neighbours, a box clasp, the pins bought."""
    st = [{"shape": "round", "L": 3.0, "W": 3.0, "x": 0.0, "y": 0.0},
          {"shape": "marquise", "L": 5.0, "W": 2.5, "x": 0.0, "y": 3.7, "rot": 75},
          {"shape": "pear", "L": 4.0, "W": 2.5, "x": 0.0, "y": -4.0, "rot": 90}]
    link = PT.cluster_link(st, 11.0)
    assert len(link['man'].decompose()) == 1 and link['man'].status() == m3d.Error.NoError
    line = PT.hinged_line(link, 177.8)
    assert abs(line['length_mm'] - 177.8) <= 11.0 / 2 + 1e-6, line['length_mm']
    assert line['preview_gap_mm'] >= CL, line['preview_gap_mm']
    assert line['pins']['qty'] == line['n'] - 1 and line['parts'][-1].name == 'clasp tongue'
    assert len(link['stones']) == 3


def test_open_back():
    """A solid sculpted head becomes a shell open at the back: one body, walls ≥ the rule, no sealed cavity."""
    head = m3d.Manifold.sphere(1, 128).scale([6.0, 6.5, 5.5])
    h, r = PT.open_back(head, 1.2)
    assert r['hollowed'] and len(h.decompose()) == 1 and h.volume() < 0.6 * head.volume(), r
    tm = S.manifold_to_trimesh(h)
    rep, _ = C.analyse(np.asarray(tm.triangles), kind='pendant', scale=1.0, max_points=300_000)
    assert rep['checks']['print'].get('n_sealed_cavities', 0) == 0 and rep['checks']['thickness']['verdict'] != 'fail', \
        rep['checks']['thickness']['verdict']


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


def test_refusals_name_step_and_part():
    """What cannot be built as separate parts is refused by name; a one-piece reading does not come here."""
    assert not PT.jointed(recorded_spec('CB18')) and not PT.jointed(recorded_spec('CB10'))
    assert all(PT.jointed(recorded_spec(c)) for c in ('CB16', 'CB17', 'CB23'))
    _refused(lambda: PT.part_graph(recorded_spec('CB23')), 'part_graph', "'next link'", 'bracelet')
    _refused(lambda: PT.part_graph(recorded_spec('CB16')), 'part_graph', "'head'", 'size_mm_est')
    hinged = recorded_spec('CB17', **CB17)
    hinged.parts[3].joint = 'hinge'
    _refused(lambda: PT.part_graph(hinged), 'part_graph', "'s1 pavé link'", 'hinge')
    welded = recorded_spec('CB17', **CB17)
    welded.parts[3].joint = 'weld'
    _refused(lambda: PT.part_graph(welded), 'part_graph', "'s1 pavé link'", 'weld')
    # a head too narrow for its strands: the assembly is refused, not fused
    spec = recorded_spec('CB16', **CB16)
    _refused(lambda: PT.build_piece(m3d.Manifold.sphere(3, 48).translate([0, -3, 0]), PT.part_graph(spec), 18),
             'assemble', 'part ')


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


def test_finding_when_the_graph_has_none():
    """A graph without bail or post still gets what the piece is worn on: the category's own finding, bought parts
    counted for every copy."""
    for cid, size, gone, item in (('CB16', CB16, 'bail', 'chain'), ('CB17', CB17, 'post', 'ear post')):
        spec = recorded_spec(cid, **size)
        spec.parts = [p for p in spec.parts if p.joint != gone]
        spec.findings = [f for f in spec.findings if not f.type.startswith('bail.')]
        graph = PT.part_graph(spec)
        head = m3d.Manifold.cylinder(18, 10, 10, 96).rotate([90, 0, 0])  # round from above, like CB16's collar
        bare = len(head.decompose())
        worn, _, bought, _ = PT.attach_to_wear(head, graph, spec, 18)
        assert len(PT.solid_bodies(worn)) == bare == 1 and worn.volume() != head.volume(), cid
        assert any(b['item'].startswith(item) for b in bought), (cid, bought)
        piece = PT.build_from_reading(head, graph, spec, 18)
        copies = 2 if cid == 'CB17' else 1
        got = {b['item']: b['qty'] for b in piece.bought}
        assert next(q for i, q in got.items() if i.startswith(item)) == copies, (cid, got)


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
    test_refusals_name_step_and_part()
    test_sculpted_head()
    test_bottom_eyes_on_a_round_part()
    test_finding_when_the_graph_has_none()
    test_drop_stones_leave_the_head_reading()
    test_drop_stones_sit_in_their_seats()
    test_recorded_pair()
    test_customer_job()
    test_open_back()
    test_hinged_line()
    test_part_readings_are_valid_specs()
    test_copies()
    test_joint_rule()
    test_segment_and_copies()
    rep = test_earring_pair()
    print(f"parts OK: copies, joint rule 14–22k, segmentation, earring pair (castability {rep['verdict']}, "
          f"clearance pass, 0 fusing pairs)")


if __name__ == '__main__':
    main()
