"""Run: uv run python engine/test_export.py (offline; synthetic ring + 3 round stones)"""
import json
import sys
import tempfile
from collections import Counter
from pathlib import Path

import numpy as np
import rhino3dm
import trimesh

sys.path.insert(0, str(Path(__file__).parent))
import yaml
import export as X
from export import DENSITY, Stone, deliver, gem_mesh, light_mesh, metal_report, ring_sizes, spec_notes, stl_name


class FakeBrep:
    """Stand-in for a CadQuery Shape: tessellate() + exportStep(), so the B-Rep path runs without CadQuery."""
    def __init__(self, mesh):
        self.m = mesh

    def tessellate(self, tol, ang):
        return [tuple(v) for v in self.m.vertices], [tuple(f) for f in self.m.faces]

    def exportStep(self, path):
        Path(path).write_text('ISO-10303-21;\n')


# US 7 band (ID 17.32), 2.8 W x 1.7 T, finger axis Y, with a 9 x 2.8 x 1.2 bar on top (+Z)
r_in = 17.32 / 2
band = trimesh.creation.annulus(r_min=r_in, r_max=r_in + 1.7, height=2.8, sections=256)
band.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
bar = trimesh.creation.box([9.0, 2.8, 1.2])
bar.apply_translation([0, 0, r_in + 1.5])
ring = trimesh.boolean.union([band, bar], engine='manifold')
assert ring.is_watertight

stones = [Stone('round', (1.5,), (x, 0, r_in + 2.1 + 0.03), (0, 0, 1), 'bead') for x in (-1.9, 0, 1.9)]
loop = trimesh.creation.torus(0.8, 0.25)
loop.apply_translation([0, 0, -r_in - 2.5])
meta = {'design': 'synthetic bar ring', 'metal': 'gold_14k_yellow', 'ring_size_us': 7}

with tempfile.TemporaryDirectory() as d:
    out = deliver(d, ring, stones, meta, findings=[('jump ring 1.6', loop)],
                  brep_parts=[('bar', FakeBrep(bar))])

    # STL
    stl = trimesh.load(out['stl'])
    assert stl.is_watertight and abs(stl.volume - ring.volume) < 1e-3 * ring.volume

    # 3DM read back
    f = rhino3dm.File3dm.Read(str(out['3dm']))
    assert f.Settings.ModelUnitSystem == rhino3dm.UnitSystem.Millimeters
    names = {lay.Index: lay.FullPath for lay in f.Layers}
    assert {'Metal', 'Stones', 'Findings', 'Reference', 'Metal::Exact parts'} <= set(names.values()), names
    count = Counter(names[o.Attributes.LayerIndex] for o in f.Objects)
    assert count == {'Metal': 1, 'Stones': 3, 'Findings': 1, 'Metal::Exact parts': 1}, count
    metal = next(o for o in f.Objects if names[o.Attributes.LayerIndex] == 'Metal')
    assert isinstance(metal.Geometry, rhino3dm.Mesh) and metal.Geometry.Faces.Count == len(ring.faces)
    assert metal.Attributes.GetUserString('ring_size_us') == '7.0'
    w14 = float(metal.Attributes.GetUserString('weight_g_gold_14k_yellow'))
    assert abs(w14 - ring.volume * DENSITY['gold_14k_yellow'] / 1000) < 0.01, w14
    gems = [o for o in f.Objects if names[o.Attributes.LayerIndex] == 'Stones']
    assert all(isinstance(o.Geometry, rhino3dm.Brep) and o.Geometry.IsSolid for o in gems)
    assert {o.Attributes.Name for o in gems} == {'round 1.50 mm'}
    assert gems[0].Attributes.GetUserString('setting') == 'bead'
    assert dict(f.Strings[i] for i in range(len(f.Strings)))['units'] == 'mm'
    assert Path(d, f'{Path(out["3dm"]).stem}_bar.step').exists()

    # PDF: exists, one page, non-empty
    pdf = Path(out['pdf']).read_bytes()
    assert pdf.startswith(b'%PDF') and len(pdf) > 20_000 and pdf.count(b'/Type /Page\n') + pdf.count(
        b'/Type /Page ') == 1, len(pdf)
    assert len(out['previews']) == 4 and all(Path(p).stat().st_size > 2000 for p in out['previews'])
    # 100 % zoom crops (issue #280 item 4): the bar ring has no curved detail under 1 mm radius, so none
    man = json.loads(Path(out['manifest']).read_text())
    assert out['detail_crops'] == [] and man['detail']['finest'] == [] and man['files']['detail_crops'] == []

# 100 % zoom crop at its fixed scale: a Ø0.4 bead is 40 px across at 1 px = 10 um, flat-shaded in the metal's colour
from PIL import Image
with tempfile.TemporaryDirectory() as d:
    bead = trimesh.creation.icosphere(subdivisions=4, radius=0.2)
    spot = {'centre': [0, 0, 0], 'normal': [0, 0, 1], 'radius_mm': 0.2, 'detail_edge_mm': 0.02}
    (p,) = X.detail_crops(bead, [spot], d)
    im = np.asarray(Image.open(p).convert('L'))
    assert im.shape == (X.CROP_PX, X.CROP_PX) and p.name == 'detail_1.png'
    row = im[X.CROP_PX // 2] < 250
    assert abs(row.sum() - 40) <= 2, row.sum()
    # a delivered band with a cluster of Ø0.4 beads: the crop is on the beads, in previews/, and on the spec sheet
    band7 = trimesh.creation.annulus(r_min=r_in, r_max=r_in + 1.4, height=2.0, sections=720)
    band7.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    pins = [trimesh.creation.icosphere(subdivisions=3, radius=0.2).apply_translation((x, y, r_in + 1.45))
            for x in (-0.5, 0, 0.5) for y in (-0.4, 0.4)]
    out = deliver(d, trimesh.boolean.union([band7] + pins, engine='manifold'), [], meta)
    man = json.loads(Path(out['manifest']).read_text())
    sp = man['detail']['finest'][0]
    assert abs(sp['radius_mm'] - 0.2) < 0.05 and abs(sp['centre'][0]) < 1 and sp['normal'][2] > 0.8, sp
    assert out['detail_crops'] and all(Path(c).parent.name == 'previews' for c in out['detail_crops'])
    assert man['files']['detail_crops'][0] == 'previews/detail_1.png'
    assert Path(out['pdf']).stat().st_size > 20_000

# gem solid sanity: 1.5 mm round ≈ 0.013 ct, closed; fancy shapes are closed meshes
g = gem_mesh(stones[0])
ct = g.volume * 3.52 / 1000 / 0.2
assert g.is_watertight and 0.010 < ct < 0.016, ct
for shape in ('oval', 'pear', 'marquise', 'princess', 'emerald', 'baguette', 'cushion'):
    m = gem_mesh(Stone(shape, (6, 4), (0, 0, 0), (0.3, 0.2, 1)))
    assert m.is_watertight and m.volume > 0 and abs(m.extents.max() - 6) < 0.6, (shape, m.extents)
assert abs(ring_sizes({'ring_size_us': 7})['inner_diameter_mm'] - 17.32) < 0.01

# karat-aware weights (issue #33): densities are the YAML's, read here rather than copied
cfg = yaml.safe_load((Path(__file__).parent.parent / 'knowledge/expert/gold_production/engine_defaults.yaml').read_text())
for k, m in cfg['metals'].items():
    assert DENSITY[k] == m['density_g_cm3'], (k, DENSITY[k], m['density_g_cm3'])
assert {'gold_22k_yellow', 'gold_21k_yellow'} <= set(DENSITY) and 'gold_10k' not in DENSITY

rep = metal_report(ring, {})  # no metal given -> 18k yellow, with 22/21/14k yellow for comparison
assert rep['metal'] == 'gold_18k_yellow' and list(rep['weights_g']) == [
    'gold_18k_yellow', 'gold_22k_yellow', 'gold_21k_yellow', 'gold_14k_yellow'], rep['weights_g']
rep21 = metal_report(ring, {'metal': 'gold_21k_yellow'})
assert abs(rep21['weights_g']['gold_21k_yellow'] - ring.volume * 17.06 / 1000) < 0.006, rep21
assert 'gold_24k' not in rep21['weights_g'] and 'silver_925' not in rep21['weights_g']
assert list(metal_report(ring, {'metal': 'silver_925'})['weights_g'])[0] == 'silver_925'  # on request only

# naming, shrink and hallmark notes
assert stl_name({'ring_size_us': 7, 'metal': 'gold_22k_yellow', 'style': 'JC1042'}, 'x') == 'JC1042_ring_US7_22Y_v1_mm.stl'
assert stl_name({}, 'pendant 1').endswith('_18Y_v1_mm.stl')
assert spec_notes({})[0] == 'True size, no shrink compensation applied (scale 1.000)'
assert any('875 is not a legal grade' in n for n in spec_notes({'metal': 'gold_21k_yellow', 'destination': 'EU'}))
assert not any('875' in n for n in spec_notes({'metal': 'gold_21k_yellow', 'destination': 'UAE'}))
assert any('confirm the destination' in n for n in spec_notes({'metal': 'gold_21k_yellow'}))  # nobody said where it goes
assert not any('875' in n for n in spec_notes({'metal': 'gold_18k_yellow'}))
assert any('1250' in n for n in spec_notes({'metal': 'gold_18k_white_pd'}))

with tempfile.TemporaryDirectory() as d:
    stones[0].extra['cast_in_place'] = True
    out = deliver(d, ring, stones, {'design': 'bar', 'ring_size_us': 7})  # default: 18k, true size
    stl = Path(out['stl'])
    assert stl.name == 'bar_ring_US7_18Y_v1_mm.stl' and stl.read_bytes()[:5] != b'solid'  # binary
    assert abs(trimesh.load(stl).volume - ring.volume) < 1e-3 * ring.volume  # scale 1.000
    # ledger #57: no reduced copy among the deliverables, and the manifest carries the detail numbers
    assert 'stl_light' not in out and not list(Path(d).glob('*light*'))
    dm = json.loads(Path(out['manifest']).read_text())['detail']
    assert dm['faces'] == len(ring.faces) and 'printer_ready' in dm and 'designer_floor' in dm, dm
    f = rhino3dm.File3dm.Read(str(out['3dm']))
    metal = next(o for o in f.Objects if o.Attributes.Name == 'metal gold_18k_yellow')
    ut = {k: metal.Attributes.GetUserString(k) for k in ('weight_g_gold_22k_yellow', 'weight_g_gold_21k_yellow',
                                                           'weight_g_gold_14k_yellow', 'stamp', 'scale_applied')}
    assert abs(float(ut['weight_g_gold_22k_yellow']) - ring.volume * 17.8 / 1000) < 0.006, ut
    assert ut['stamp'] == '18K 750' and ut['scale_applied'] == '1.000', ut
    assert not metal.Attributes.GetUserString('weight_g_gold_24k')  # '' when absent
    man = json.loads(Path(out['manifest']).read_text())
    assert man['scale_applied'] == 1.0 and {r['set_in_wax'] for r in man['stones']} == {'yes', 'no'}

    out = deliver(d, ring, stones, {'design': 'bar', 'ring_size_us': 7, 'metal': 'gold_22k_yellow',
                                    'shrink_factor': 1.02})
    stl = Path(out['stl'])
    assert stl.name == 'bar_ring_US7_22Y_v1_shrink1.020_mm.stl', stl.name
    assert abs(trimesh.load(stl).volume - ring.volume * 1.02 ** 3) < 1e-3 * ring.volume
    man = json.loads(Path(out['manifest']).read_text())
    assert man['scale_applied'] == 1.02 and 'scale 1.020' in man['spec_notes'][0]
    assert abs(man['metal']['volume_mm3'] - ring.volume) < 1e-3 * ring.volume  # weights stay true size

# light_mesh: an internal analysis copy (never delivered), <= 100k faces
big = trimesh.creation.icosphere(subdivisions=7, radius=8)  # 327,680 faces
lite = light_mesh(big)
assert len(big.faces) > 300_000 and len(lite.faces) <= 100_000 and abs(lite.volume / big.volume - 1) < 0.01

# two sheets meeting on a bare edge (#209: the gate's H2 after quadric decimation): the STL reads back with that edge
# on 4 faces, not watertight; seal_pinches fuses it with a thin rod, and the STL reads back as one closed solid
a = trimesh.creation.box([1.0, 1.0, 1.0])
b = a.copy()
b.apply_translation([1.0, 1.0, 0.0])
pinched = trimesh.Trimesh(np.r_[a.vertices, b.vertices], np.r_[a.faces, b.faces + len(a.vertices)], process=False)
assert len(X.pinch_edges(pinched)) == 1 and len(X.pinch_edges(a)) == 0
sealed, rods = X.seal_pinches(pinched)
assert rods == 1 and len(X.pinch_edges(sealed)) == 0
with tempfile.TemporaryDirectory() as d:
    sealed.export(Path(d) / 's.stl')
    back = trimesh.load(Path(d) / 's.stl')
    assert back.is_watertight and back.body_count == 1 and 2.0 < back.volume < 2.05, (back.volume, back.body_count)
# a face the weld collapses is not written, so its folded edge is no pinch; and a seam too long for one small ball is
# rodded, never covered with a lump (H3's delivered STL had 63 mm3 more metal than the ring that was graded)
fold = trimesh.Trimesh(np.r_[a.vertices, a.vertices[:1] + 1e-7], np.r_[a.faces, [[0, 8, 1]]], process=False)
assert len(X.pinch_edges(fold)) == 0
b10 = [m.copy().apply_scale([1, 1, 10]) for m in (a, b)]
seam = trimesh.Trimesh(np.r_[b10[0].vertices, b10[1].vertices], np.r_[a.faces, b.faces + 8], process=False)
rodded, n = X.seal_pinches(seam, rod_rounds=0)
assert len(X.pinch_edges(rodded)) == 0 and rodded.volume - 20 < 1.0, rodded.volume  # one ball would add ~500 mm3
real_seal = X.seal_pinches
X.seal_pinches = lambda m, **k: (trimesh.creation.box([2.5, 2.5, 1.0]), 1)
try:
    X.clean_for_stl(pinched)
    raise AssertionError('a seal that adds 4 mm3 to a 2 mm3 piece went through')
except RuntimeError as e:
    assert 'not the graded piece' in str(e), e
finally:
    X.seal_pinches = real_seal
# rods can go on exposing new pinches in a crevice (#209: the gate's CB14, 10 left after 135 rods); the later rounds
# fill each cluster of pinch edges with one ball instead: the same pair, sealed by a ball alone
assert len(X._pinch_clusters(np.r_[X.pinch_edges(pinched), X.pinch_edges(pinched) + 5.0])) == 2
real_cap, X.SEAL_BALL_MAX_R = X.SEAL_BALL_MAX_R, 0.65  # this pair's whole 1 mm edge under one ball
balled, n = X.seal_pinches(pinched, rod_rounds=0)
assert n == 1 and len(X.pinch_edges(balled)) == 0
with tempfile.TemporaryDirectory() as d:
    balled.export(Path(d) / 'b.stl')
    back = trimesh.load(Path(d) / 'b.stl')
    assert back.is_watertight and back.is_winding_consistent and back.body_count == 1, back.body_count
    assert 2.0 < back.volume < 2.6, back.volume  # a ball over the whole 1 mm edge: r 0.62, about +0.5 mm3
# the sealing metal stays out of the finger hole (#209: the gate's CB08, lighten's scoop meets the bore wall on 59
# bare edges; rods and balls there put the delivered ID 0.87 mm under the order). A pinch on the hole's wall is
# opened (the rod is cut out, nothing is added); a ball next to the hole is clipped to stay outside it.
def added_dist(m, hole):
    """Distance from the hole's axis of the metal sealing added (result minus the pinched pair)."""
    add = X._manifold(m) - X._manifold(pinched)
    q = np.asarray(add.to_mesh().vert_properties)[:, :3] - np.asarray(hole['center'])
    return np.linalg.norm(q - np.outer(q @ np.asarray(hole['axis']), hole['axis']), axis=1)


R, u = 3.0, np.array([1.0, -1.0, 0.0]) / np.sqrt(2)  # the hole lies off the pinch edge (x = y = 0.5) on the empty side
wall = {'id_mm': 2 * R, 'center': tuple(np.array([0.5, 0.5, 0.0]) + R * u), 'axis': (0.0, 0.0, 1.0)}
opened, n = X.seal_pinches(pinched, bore=wall)
assert n >= 1 and len(X.pinch_edges(opened)) == 0 and opened.volume < 2.0, (n, opened.volume)  # metal only removed
near = dict(wall, center=tuple(np.array([0.5, 0.5, 0.0]) + (R + 0.4) * u))  # 0.4 off the wall: a ball r 0.62 reaches in
clipped, n = X.seal_pinches(pinched, rod_rounds=0, bore=near)
assert n == 1 and len(X.pinch_edges(clipped)) == 0 and clipped.volume > 2.0
X.SEAL_BALL_MAX_R = real_cap
assert added_dist(clipped, near).min() >= R - 1e-4 and added_dist(balled, near).min() < R - 0.1  # unclipped reaches in
with tempfile.TemporaryDirectory() as d:
    clipped.export(Path(d) / 'c.stl')
    back = trimesh.load(Path(d) / 'c.stl')
    assert back.is_watertight and back.body_count == 1, back.body_count
# a sliver whose corners weld into one point at the STL's float32 (#135: the texture step's output on CB13, 204 of
# them): written as is, its edge reads back on 3+ faces and the file is not watertight; export_stl drops it
box = trimesh.creation.box([1.0, 1.0, 1.0])
f0 = box.faces[0]
V = np.r_[box.vertices, [box.vertices[f0[1]] + 1e-9]]   # a copy of corner b 1e-9 away: one point in float32
n = len(box.vertices)
F = np.r_[box.faces[1:], [[f0[0], n, f0[2]], [f0[0], f0[1], n]]]  # face 0 on the copy, plus the sliver a-b-copy
split = trimesh.Trimesh(V, F, process=False)
assert X.collapsed_faces(split).sum() == 1
with tempfile.TemporaryDirectory() as d:
    raw = Path(d) / 'raw.stl'
    split.export(raw)
    assert not trimesh.load(raw).is_watertight        # the defect: the sliver's edge on 3 faces
    back = trimesh.load(X.export_stl(split, Path(d) / 's.stl'))
    assert back.is_watertight and back.is_winding_consistent and abs(back.volume - 1.0) < 1e-6, back.volume

# Phase 0 step 0.4 (EXPORT_INTEGRITY.md): 011's STL read back with 677 zero-area needles and 24 non-manifold edges
# while the job reported a solid. A needle (three distinct collinear corners) is flipped away, a corner a reader's
# tolerance weld merges (3e-6 mm off: distinct in float32) is welded, and the file read back is the claim.
box = trimesh.creation.box([1.0, 1.0, 1.0])
fa = box.face_adjacency[0]
shared = box.face_adjacency_edges[0]
t1, t2 = box.faces[fa[0]], box.faces[fa[1]]
i1 = list(t1).index(shared[0])
rot = lambda t, a: [int(x) for x in np.roll(t, -list(t).index(a))]  # noqa: E731
# t1 = (a, b, c) with edge c -> a; t2 holds a -> c; m on a-c: needle (a, c, m), t2 split at m
for a_ in shared:
    T1 = rot(t1, a_)
    if T1[2] in shared:
        break
a_, b_, c_ = T1
T2 = rot(t2, a_)
assert T2[1] == c_, (T1, T2)
d_ = T2[2]
V = np.r_[box.vertices, [(box.vertices[a_] + box.vertices[c_]) / 2]]
m_ = len(box.vertices)
keep = [k for k in range(len(box.faces)) if k not in fa]
F = np.r_[box.faces[keep], [[a_, b_, c_], [a_, c_, m_], [a_, m_, d_], [m_, c_, d_]]]
needle = trimesh.Trimesh(V, F, process=False)
topo = X.stl_topology(needle)
assert topo['degenerate'] == 1 and topo['watertight'] and X.stl_ok(topo), topo  # degenerate share over the 0 bar
fixed, flips = X.flip_needles(needle)
assert flips == 1 and X.stl_topology(fixed)['degenerate'] == 0 and abs(fixed.volume - 1.0) < 1e-9
assert X.stl_topology(fixed)['watertight'] and not X.stl_ok(X.stl_topology(fixed))
# two needles back to back, four corners on one straight edge (a pendant's wall after the weld, on a machine without
# AVX-512): flipping their shared long edge must not give up
P1, P2, P3, P4, Q, R = range(6)
pair = trimesh.Trimesh(np.array([(0, 0, 0), (.00625, 0, 0), (.08125, 0, 0), (.0875, 0, 0), (.04, .05, 0), (.04, 0, .05)]),
                       np.array([(P4, P2, Q), (P2, P1, Q), (P1, P3, R), (P3, P4, R), (Q, P1, R), (R, P4, Q),
                                 (P4, P3, P1), (P2, P4, P1)]), process=False)
topo = X.stl_topology(pair)
assert topo['degenerate'] == 2 and topo['watertight'], topo
fixed, flips = X.flip_needles(pair)
after = X.stl_topology(fixed)
assert after['degenerate'] == 0 and after['watertight'] and after['nonmanifold'] == 0, (flips, after)
assert abs(fixed.volume - pair.volume) < 1e-12 and abs(fixed.area - pair.area) < 1e-12
near = trimesh.Trimesh(np.r_[box.vertices, [box.vertices[f0[1]] + 3e-6]], np.r_[box.faces[1:], [[f0[0], n, f0[2]],
                       [f0[0], f0[1], n]]], process=False)
assert X.collapsed_faces(near).sum() == 0  # float32 keeps the two corners apart ...
assert X.stl_ok(X.stl_topology(near)) and len(X.pinch_edges(near)) == 0  # ... the reader's weld does not:
# the folded face is dropped before writing, so there is nothing to seal
with tempfile.TemporaryDirectory() as d:
    clean, rep = X.clean_for_stl(near)
    assert not X.stl_ok(rep['topology']) and abs(clean.volume - 1.0) < 1e-6, rep
    out = deliver(d, needle, [], {'design': 'needle', 'metal': 'gold_18k_yellow', 'ring_size_us': 7})
    man = json.loads(Path(out['manifest']).read_text())
    si = man['stl_integrity']
    assert si['clean'] and si['degenerate'] == 0 and si['nonmanifold'] == 0 and si['bodies'] == 1, si
    assert si['cleaning']['flips'] == 1 and man['metal']['watertight'] is True
    assert X.stl_topology(out['stl']) == {k: si[k] for k in X.stl_topology(out['stl'])}  # the file is the claim
# names, notes and stone kinds come from outside: a picture tag in them is printed, never fetched
tag = '<img src="{}" width="5" height="5"/><b>18K</b> & more'
with tempfile.TemporaryDirectory() as d:
    from PIL import Image
    secret = Path(d) / 'secret.png'
    Image.new('RGB', (40, 40), 'red').save(secret)
    bad = tag.format(secret)
    st_ = [X.Stone('round', (1, 1, .6), (0, 0, 0), setting=bad)]
    sheet = Path(X.spec_sheet({'design': bad, 'metal': 'gold_18k_yellow', 'ring_size_us': 7, 'notes': bad, 'handwork': [bad]},
                              box, st_, Path(d) / 'x.pdf', previews=[])).read_bytes()
    assert sheet.startswith(b'%PDF') and b'/Subtype /Image' not in sheet, 'the sheet fetched a file named in the order'
# CS-16: deliver measures the metal once, on the cleaned mesh it writes (the report has no user before that)
calls, measure = [], X.metal_report
X.metal_report = lambda mesh, meta=None: (calls.append(len(mesh.faces)), measure(mesh, meta))[1]
try:
    with tempfile.TemporaryDirectory() as d:
        out = X.deliver(d, ring, stones, {'design': 'once', 'ring_size_us': 7})
        man = json.loads(Path(out['manifest']).read_text())
        assert man['metal']['watertight'] and abs(man['metal']['volume_mm3'] - ring.volume) < 1e-3 * ring.volume
finally:
    X.metal_report = measure
assert len(calls) == 1, calls
print('ok', count, f'{w14:.2f} g 14k', f'{ct:.4f} ct')
