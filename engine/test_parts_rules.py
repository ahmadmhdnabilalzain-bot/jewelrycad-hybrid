"""The rest of test_parts.py's tests, in a second process: together they take longer than a CI shard may.

    cd engine && ../.venv/bin/python test_parts_rules.py
"""
import json
from pathlib import Path
import numpy as np
from PIL import Image
import manifold3d as m3d
import castability as C
import parts as PT
import seats as S

from test_parts import CB16, CB17, CL, HEAD, ROOT, _refused, recorded_spec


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


def main():
    test_refusals_name_step_and_part()
    test_finding_when_the_graph_has_none()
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
