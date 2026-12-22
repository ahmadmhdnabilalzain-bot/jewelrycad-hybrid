"""Self-check for engine/shank.py (offline, plain asserts). Run: uv run python engine/test_shank.py"""
import math
import sys
import warnings
from pathlib import Path

import manifold3d as m3
import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shank as S  # noqa: E402


def bottom_section(m, id_mm):
    """W (along the finger axis Y) and T (radial) of the generated shank at the bottom (-Z)."""
    V = m.vertices
    sl = (np.abs(V[:, 0]) < 0.15) & (V[:, 2] < 0)
    r = np.hypot(V[sl, 0], V[sl, 2])
    return V[sl, 1].max() - V[sl, 1].min(), r.max() - id_mm / 2, r.min() - id_mm / 2


# 1. size conversion (US formula, ISO 8653 circumference, UK BS 6820 letters)
assert abs(S.ring_size_to_id(us=7) - 17.3196) < 1e-9
assert abs(S.ring_size_to_id(eu=54) - 54 / math.pi) < 1e-9
assert abs(S.ring_size_to_id(uk='N') - (37.5 + 13 * 1.25) / math.pi) < 1e-9
assert abs(S.ring_size_to_id(uk='N½') - S.ring_size_to_id(uk='N 1/2')) < 1e-12
assert S.ring_size_to_id(uk='Z+1') > S.ring_size_to_id(uk='Z')
assert abs(S.ring_size_to_id(id_mm=18.0) - 18.0) < 1e-12
assert abs(S.ring_size_to_id(uk='N') - S.ring_size_to_id(us=6.75)) < 0.15  # cross-check of the scales
for bad in (dict(), dict(us=7, eu=54), dict(id_mm=40)):
    try:
        S.ring_size_to_id(**bad)
        raise AssertionError(f'accepted {bad}')
    except ValueError:
        pass

# 2. exact shanks at US 5, 7 and 10: ID +-0.05, bottom W/T +-0.02, watertight
for us, fam, wb, tb, wt, tt, open_deg in ((5, 'classic', 2.5, 1.8, 3.4, 2.2, 0),
                                          (7, 'thin', 1.43, 1.0, 0.9, 1.0, 0),
                                          (10, 'wide', 5.0, 1.58, 9.0, 1.7, 0),
                                          (7, 'classic', 2.07, 1.76, 3.55, 2.3, 104)):  # ADCAD-style open C
    d = S.ring_size_to_id(us=us)
    m = S.make_shank(d, fam, wb, tb, wt, tt, open_deg)
    got = S.measure_id(m)
    w, t, dome = bottom_section(m, d)
    print(f'US{us} {fam:8s} open {open_deg:3d}: ID {got:.4f} (target {d:.4f}, err {got - d:+.4f})  '
          f'W {w:.4f}/{wb}  T {t:.4f}/{tb}  faces {len(m.faces)}  watertight {m.is_watertight}')
    assert abs(got - d) <= 0.05, 'ID'
    assert abs(w - wb) <= 0.02 and abs(t - tb) <= 0.02, 'bottom section'
    assert abs(dome) < 0.002, 'flat inside, starts at r = ID/2'
    assert m.is_watertight and m.volume > 0

# large sizes: the bore chord sag reached 0.052 at US 12+ and the measured ID was 0.10 small (found by engine/synth.py)
for us in (12, 13):
    d = S.ring_size_to_id(us=us)
    err = S.measure_id(S.make_shank(d, 'classic')) - d
    print(f'US{us} classic default: ID err {err:+.4f}')
    assert abs(err) <= 0.01, f'US{us} ID'

# openwork: only the solid sizing segment (~8 mm of arc) at the bottom
d = S.ring_size_to_id(us=7)
m = S.make_shank(d, 'openwork')
arc = np.degrees(np.ptp(np.arctan2(m.vertices[:, 0], -m.vertices[:, 2]))) * math.pi / 180 * d / 2
assert abs(arc - S.OPENWORK_ARC_MM) < 0.1 and m.is_watertight, arc

# designer floor: shank T >= 1.0
try:
    S.make_shank(17.3, 'thin', thickness_bottom=0.8)
    raise AssertionError('accepted a 0.8 shank')
except ValueError:
    pass
with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter('always')
    S.make_shank_solid(17.3, 'classic', width_bottom=4.5)
assert any('outside designer range' in str(c.message) for c in caught)

# 3. resize a shank + rigid head (unioned with manifold3d): head moves rigidly, ID hits the target
d7 = S.ring_size_to_id(us=7)
band = S.make_shank(d7, 'classic', 2.5, 1.8, 2.5, 1.8, 0)
collet = trimesh.creation.cylinder(radius=2.6, height=3.0, sections=64)
collet.apply_translation([0, 0, d7 / 2 + 1.6])  # collet sunk into the band top (0.1 above the bore), axis +Z
claw = trimesh.creation.box([1.0, 1.0, 2.0])
claw.apply_translation([2.6, 0, d7 / 2 + 3.5])
ring = S.union([band, collet, claw])
assert ring.is_watertight
head_before = ring.vertices[ring.vertices[:, 2] > d7 / 2 + 2.2]  # collet top + claw: well inside the head
for us in (5, 12):
    d = S.ring_size_to_id(us=us)
    out = S.resize_ring(ring, d)
    info = out.metadata['resize']
    got = S.measure_id(out)
    mask = info['head_vertex_mask']
    moved = out.vertices[mask] - ring.vertices[mask]
    rigid = np.abs(moved - info['lift'] * info['head_dir']).max()
    w, t, _ = bottom_section(out, d)
    print(f'resize US7 -> US{us}: ID {got:.4f} (err {got - d:+.4f}), head sector ±{info["head_deg"][0]:.0f}°, '
          f'lift {info["lift"]:.3f} (dr {info["dr"]:.3f}), head rigid dev {rigid:.2e}, W {w:.3f} T {t:.3f}')
    assert abs(got - d) <= 0.05, 'resized ID'
    assert rigid < 1e-9 and abs(info['head_dir'] @ [0, 0, 1]) > 0.999, 'head translated only, along the head axis'
    assert np.isin(head_before.round(6), ring.vertices[mask].round(6)).all(), 'head region covers the collet'
    assert abs(w - 2.5) < 0.02 and abs(t - 1.8) < 0.02, 'shank section kept'
    assert out.is_watertight and out.volume > 0

# 4. resize_exact: measured and corrected (a shrinking rigid head leaves its bore corners outside the circle)
for us in (5, 12):
    d = S.ring_size_to_id(us=us)
    out = S.resize_exact(ring, d)
    info = out.metadata['resize']
    got = S.measure_id(out)
    mask = info['head_vertex_mask']
    rigid = np.abs(out.vertices[mask] - ring.vertices[mask] - info['lift'] * info['head_dir']).max()
    print(f'resize_exact US7 -> US{us}: ID err {got - d:+.4f}, aims {info["iterations"]}')
    assert abs(got - d) <= 0.005 and abs(info['id_measured'] - got) < 1e-9 and rigid < 1e-9
    assert info['mode'] == 'rigid_head'

# 5. all-around ornament (a1: blocks over 3/4 of the band): no rigid head, the whole ring bends radially
parts = [band]
for deg in range(-130, 131, 20):
    blk = trimesh.creation.box([1.6, 2.0, 2.2])
    blk.apply_translation([0, 0, d7 / 2 + 1.6 + 1.0])  # sunk 0.1 into the band, 2.1 above it
    blk.apply_transform(trimesh.transformations.rotation_matrix(np.radians(deg), [0, 1, 0]))
    parts.append(blk)
deco = S.union(parts)
for us in (5, 12):
    d = S.ring_size_to_id(us=us)
    out = S.resize_exact(deco, d)
    info = out.metadata['resize']
    got = S.measure_id(out)
    w, t, _ = bottom_section(out, d)
    print(f'all-around US7 -> US{us}: detected ±{info["detected_head_deg"][0]:.0f}°, mode {info["mode"]}, '
          f'ID err {got - d:+.4f}, stretch {info["stretch"]:.3f}')
    assert min(info['detected_head_deg']) > S.ALL_AROUND_DEG and info['mode'] == 'all_around'
    assert not info['head_vertex_mask'].any() and abs(info['lift'] - info['dr']) < 1e-12
    assert abs(got - d) <= 0.005 and abs(w - 2.5) < 0.02 and abs(t - 1.8) < 0.02
    assert out.is_watertight and out.volume > 0

# 6. thin shank (1.0 T x 1.57 W, synth C0028) under a 4.1 mm 4-prong head: one solid at every size (issue #88)
d6 = S.ring_size_to_id(us=6)
thin = S.make_shank(d6, 'thin', 1.57, 1.0, 1.57, 1.0, 0)
top = d6 / 2 + 1.0
post = trimesh.creation.cylinder(radius=0.9, height=1.6, sections=48)
post.apply_translation([0, 0, top + 0.8 - 0.3])  # sunk 0.3 into the 1.0 mm shank top
cup = trimesh.creation.cylinder(radius=2.15, height=0.9, sections=64)
cup.apply_translation([0, 0, top + 1.3 + 0.45])
claws = []
for k in range(4):
    c = trimesh.creation.cylinder(radius=0.38, height=2.2, sections=16)
    c.apply_translation([2.05 * math.cos(math.pi / 4 + k * math.pi / 2), 2.05 * math.sin(math.pi / 4 + k * math.pi / 2),
                         top + 1.3 + 1.1])
    claws.append(c)
solitaire = S.union([thin, post, cup] + claws)
assert solitaire.is_watertight and len(S.solid_bodies(solitaire)) == 1
for us in (3, 9, 13):
    d = S.ring_size_to_id(us=us)
    out = S.resize_exact(solitaire, d)
    info = out.metadata['resize']
    got = S.measure_id(out)
    mask = info['head_vertex_mask']
    rigid = np.abs(out.vertices[mask] - solitaire.vertices[mask] - info['lift'] * info['head_dir']).max()
    w, t, _ = bottom_section(out, d)
    print(f'thin solitaire US6 -> US{us}: ID err {got - d:+.4f}, bodies {info["bodies_before"]} -> '
          f'{info["bodies_after"]}, head ±{info["head_deg"][0]:.0f}°, rigid dev {rigid:.1e}, W {w:.3f} T {t:.3f}')
    assert info['bodies_before'] == info['bodies_after'] == 1, 'head stays joined to the thin shank'
    assert abs(got - d) <= 0.005 and rigid < 1e-9 and info['mode'] == 'rigid_head'
    assert abs(w - 1.57) < 0.02 and abs(t - 1.0) < 0.02 and out.is_watertight

# a head resting ON the shank (0.01 mm clear: synth C0028's sculpted top) is 2 bodies before any resize: reported
floating = cup.copy()
floating.apply_translation([0, 0, top + 0.01 - floating.bounds[0][2]])
loose = trimesh.util.concatenate([thin, floating])
assert len(S.solid_bodies(loose)) == 2
# overlapping shells (not unioned) are one body
assert len(S.solid_bodies(trimesh.util.concatenate([thin, post]))) == 1
# a pad glued face to face (Ring_StarkHouse: 8-vertex pads within 0.002 mm of the solid) prints fused: one body,
# whichever way manifold3d resolves the zero-volume contact; 0.01 clear (above TOUCH_MM) stays its own body
for gap, n in ((0.0, 1), (0.002, 1), (0.01, 2)):
    pad = trimesh.creation.box([0.7, 0.7, 0.24])
    pad.apply_translation([0, 0, cup.bounds[1][2] + gap + 0.12])
    assert len(S.solid_bodies(trimesh.util.concatenate([cup, pad]))) == n, (gap, S.solid_bodies(trimesh.util.concatenate([cup, pad])))

# a resize never changes the faces, so one connected shell cannot come apart; overlapping UN-unioned shells (as Tripo
# delivers sculpted parts) can. The guard refuses a resize that separates them (a deliberately broken resize).
shells = trimesh.util.concatenate([thin, post, cup] + claws)
assert len(S.solid_bodies(shells)) == 1
n_band = len(thin.vertices)
_resize = S.resize_ring
def _tearing(mesh, target, **kw):
    out = _resize(mesh, target, **kw)
    out.vertices[n_band:] += 3.0 * out.metadata['resize']['head_dir']  # head shells lifted off the band
    return out
S.resize_ring = _tearing
try:
    S.resize_exact(shells, S.ring_size_to_id(us=8))
    raise AssertionError('a torn ring was returned')
except S.DetachedError as e:
    print('guard:', e)
finally:
    S.resize_ring = _resize
out = S.resize_exact(shells, S.ring_size_to_id(us=8))  # the real resize keeps the overlapping shells together
assert out.metadata['resize']['bodies_after'] == 1

# 7. bangles and cuffs (#86): the ring window (ID 10-30) finds no hole; BANGLE_ID_RANGE (40-85) and the
#    extent-derived window (None) measure the wrist opening; measure_inner reads an oval's axes, across a cuff's gap
import bracelet as B  # noqa: E402
from pendant import to_trimesh  # noqa: E402

d = 58.0
m = S.make_shank(d, 'wide', 6.0, 1.6, 6.0, 1.6, 0)  # a plain round bangle, built exactly
try:
    S.measure_id(m)
    raise AssertionError('the ring window accepted a 58 mm bangle')
except ValueError:
    pass
got = S.measure_id(m, S.BANGLE_ID_RANGE)
print(f'round bangle {d}: ID {got:.4f} (err {got - d:+.4f})')
assert abs(got - d) <= 0.05, 'bangle ID'
assert S.id_range_for('bangle') == S.BANGLE_ID_RANGE and S.id_range_for('ring') == S.RING_ID_RANGE
assert abs(S.measure_id(band, None) - d7) <= 0.05, 'extent-derived window still finds a ring'
ri = S.measure_inner(band, S.RING_ID_RANGE)
assert abs(ri['major_mm'] - d7) <= 0.05 and abs(ri['minor_mm'] - d7) <= 0.05 and ri['gap_deg'] == 0

for kind in ('solid', 'cuff', 'hinged'):
    b = B.bangle(B.OVAL_M, kind=kind)
    man = b.parts[0][1]
    for _, p in b.parts[1:]:
        man = man + p
    inner = S.measure_inner(to_trimesh(man))
    major, minor = B.OVAL_M
    print(f'oval {kind:6s} {major} x {minor}: inner {inner["major_mm"]:.3f} x {inner["minor_mm"]:.3f}, '
          f'ID {inner["id_mm"]:.3f}, gap {inner["gap_deg"]:.0f}°')
    assert abs(inner['major_mm'] - major) <= 0.15 and abs(inner['minor_mm'] - minor) <= 0.15, 'oval axes'
    assert abs(abs(inner['major_dir'] @ [1, 0, 0]) - 1) < 1e-3, 'major axis along X'
    assert (inner['gap_deg'] > 30) == (kind == 'cuff')
    if kind != 'cuff':
        assert abs(inner['id_mm'] - minor) <= 0.05, 'closed oval: inscribed ID = minor axis'
print('test_shank OK')

# the pave family (#81): designer pave band, exact ID, above the 1.0 floor
pave = S.make_shank(d7, 'pave')
assert abs(S.measure_id(pave) - d7) <= 0.05 and pave.is_watertight
print('pave family ok', round(pave.volume, 1), 'mm3')

# t_knots and inside_round (#241, fivestone's waist and inside edges): a waisted D band stays one closed solid on
# the exact ID, its T follows the knots, and the inside rises at the edges only
wd = S.make_shank(d7, 'classic', width_bottom=2.7, thickness_bottom=1.75, thickness_top=1.8, section='d',
                  d_side=0.6, inside_dome=0.07, inside_round=0.25,
                  t_knots=[(-30, 1.76), (0, 1.75), (30, 1.76), (60, 1.79), (90, 1.8), (135, 0.9), (180, 1.8)])
assert wd.is_watertight and abs(S.measure_id(wd) - d7) <= 0.05, 'waisted D band: solid on the exact ID'
d45 = np.array([np.sin(np.radians(135)), 0.0, -np.cos(np.radians(135))])
loc, _, _ = wd.ray.intersects_location([d45 * 30], [-d45])
assert abs(max(loc @ d45) - d7 / 2 - 0.9) <= 0.03, 'T at the 135 deg knot'
loc, _, _ = wd.ray.intersects_location([[0.0, 1.3, 0.0]], [[0, 0, -1.0]])
rise = (-loc[:, 2]).min() - d7 / 2
assert 0.12 <= rise <= 0.35, f'inside edge rounded: {rise:.3f}'
print('t_knots / inside_round ok')

# 8. split, double and crossover shanks sized exactly at US 5/7/9/12 (#138, #139): the ID within 0.05, every arm at
#    its gauge (shank.arm_gauge: W and T kept to 0.03), the split kept (two strands), one body, a symmetric profile (split, double)
for fam in ('split', 'double', 'bypass'):
    src = S.make_open_shank(S.ring_size_to_id(us=7), fam, width=1.6, thick=1.2)
    h0 = S.find_finger_hole(src)
    g0 = S.arm_gauge(src, h0)
    assert g0['min_t'] >= S.ARM_MIN_T - 1e-6 and g0['min_w'] >= S.ARM_MIN_W, f'{fam}: synthetic arms under gauge'
    for us in (5, 12):  # the extremes (US 7 and 9 measured too, in analysis/SHANK_GATE_RESULTS.md); CI time
        d = S.ring_size_to_id(us=us)
        out = S.resize_shank(src, d, style={'split': 'shank.split', 'double': 'shank.wire_bundle',
                                            'bypass': 'shank.crossover'}[fam])
        h = S.find_finger_hole(out)
        g = S.arm_gauge(out, h)
        sym = S.profile_symmetry(out, h)
        print(f'{fam:6s} US{us:2d}: ID {h.id_mm:.4f} (err {h.id_mm - d:+.4f}), arms {g["strands"]}, '
              f'W {g["min_w"]:.3f}/{g0["min_w"]:.3f} T {g["min_t"]:.3f}/{g0["min_t"]:.3f}, sym p95 {sym["p95"]:.3f}')
        assert abs(h.id_mm - d) <= 0.05, f'{fam} US{us} ID'
        assert g['strands'] == g0['strands'], f'{fam} US{us}: the split / strands changed'
        assert abs(g['min_w'] - g0['min_w']) <= 0.03 and abs(g['min_t'] - g0['min_t']) <= 0.03, f'{fam} US{us} gauge'
        assert out.metadata['resize']['bodies_after'] == 1, f'{fam} US{us} one body'
        # a crossover is not mirror-symmetric by design: its ends pass side by side
        assert fam == 'bypass' or sym['p95'] <= 0.05, f'{fam} US{us} symmetric profile'
print('split / double / crossover at US 5-12 ok')

# 9. a head over an open gallery (H2's marquise cluster, #138): the bore rises under it, so its section T stays under
#    detect_sectors' T threshold on a thick AI band; its outer metal stands far above the finger, so the bore-referenced
#    rule (outer=True, rings) holds the whole head rigid, and resize_open moves it by one exact translation
d7 = S.ring_size_to_id(us=7)
band = S.make_shank(d7, 'classic', 3.0, 1.8, 3.0, 1.8, 60)  # thick band, open 60 deg under the head
a = np.radians(np.linspace(-36, 36, 73))
cap = trimesh.creation.extrude_polygon(trimesh.path.polygons.Polygon(
    np.vstack([np.c_[12.5 * np.sin(a), 12.5 * np.cos(a)], np.c_[10.0 * np.sin(a), 10.0 * np.cos(a)][::-1]])), 3.0)
cap.apply_transform(trimesh.transformations.rotation_matrix(math.pi / 2, [1, 0, 0]))
cap.apply_translation([0, -1.5 - cap.bounds[0, 1], 0])
gallery = S.union([band, cap])
h = S.find_finger_hole(gallery)
t_only = S.detect_sectors(gallery, h, outer=False)[0]
sec = S.detect_sectors(gallery, h)[0]
print('gallery head: T rule', t_only, '| T + outer rule', sec)
assert len(sec) == 1 and sec[0][1] >= 72, 'the whole head is one rigid sector'
assert max(w for _, w in t_only) < 72, 'the T rule alone misses the middle of the head (the case this guards)'
out = S.resize_open(gallery, S.ring_size_to_id(us=12), hole=h, sectors=sec)
top = np.asarray(gallery.vertices)[:, 2] > 10.2  # the head's own metal
move = np.asarray(out.vertices)[top] - np.asarray(gallery.vertices)[top]
assert np.abs(move - move[0]).max() < 1e-9, 'the head moves rigidly'
print('gallery head at US 12: one translation', move[0].round(3))

# 10. speed without changing a result (#138, #139: N4's shank step took 294-810 s an attempt): find_finger_hole is
#     memoised on the exact mesh content, and _touching skips closest_point for vertices provably out of reach
import time  # noqa: E402
ring = S.make_shank(d7, 'classic')
S._HOLES.clear()
t0 = time.time(); h1 = S.find_finger_hole(ring); t1 = time.time() - t0
t0 = time.time(); h2 = S.find_finger_hole(ring); t2 = time.time() - t0
assert h1.id_mm == h2.id_mm and np.array_equal(h1.axis, h2.axis) and np.array_equal(h1.center, h2.center)
assert h1.axis is not h2.axis, 'the cache hands out copies'
assert abs(S._find_finger_hole(ring).id_mm - h1.id_mm) == 0, 'a hit is the measurement itself'
moved = ring.copy()
moved.vertices = moved.vertices * 1.05  # same faces, other vertices: measured again
assert abs(S.find_finger_hole(moved).id_mm - 1.05 * h1.id_mm) < 0.01
print(f'find_finger_hole: {t1:.2f} s, then {t2:.3f} s from the cache')
top = ring.bounds[1][2]
for gap, n in ((1.0, 2), (0.003, 1)):  # a part clear of the band stays its own body; one 3 um off prints fused
    b = trimesh.creation.box((2, 2, 2))
    b.apply_translation([0, 0, top + 1 + gap])
    assert len(S.solid_bodies(trimesh.util.concatenate([ring, b]))) == n, f'touching at {gap} mm'
print('memoised hole and touching prefilter ok')

# 11. the section fit never thins metal below the floor (#138, scrollband: a 0.87 mm `solid shank` under its relief
#     valleys). A 2.9 mm Tripo band fitted to a 1.58 mm section with job.fit_section's own height map
#     (layered_heights) at the kt fit_kt_floor allows: a solid band is fitted all the way (its top is in the rigid
#     skin); grooves down to 1.3 mm hold the fit back so their wall keeps FIT_FLOOR; a relief ledge standing off the
#     bore past the band's sides (scrollband's scrolls) holds it back to keep min(its thickness, FIT_ORNAMENT_FLOOR)
d7 = S.ring_size_to_id(us=7)
R7 = d7 / 2


def _man(t):
    return m3.Manifold(m3.Mesh(vert_properties=np.asarray(t.vertices, np.float32), tri_verts=np.asarray(t.faces, np.uint32)))


def _tri(m):
    g = m.to_mesh()
    return trimesh.Trimesh(g.vert_properties[:, :3], g.tri_verts, process=False)


def _ring(r0, r1, w):  # an annulus about the finger axis Y, w wide along it
    a = trimesh.creation.annulus(r0, r1, w)
    a.apply_transform(trimesh.transformations.rotation_matrix(math.pi / 2, [1, 0, 0]))
    return _man(a)


with warnings.catch_warnings():
    warnings.simplefilter('ignore')  # 2.9 mm is a Tripo band, outside the designer range on purpose
    plain = S.make_shank(d7, 'wide', 6.0, 2.9, 6.0, 2.9)
    narrow = S.make_shank(d7, 'wide', 4.0, 2.9, 4.0, 2.9)
grooved = _tri(_man(plain) - _ring(R7 + 1.3, R7 + 4.0, 1.2))  # a groove ring round the band, its floor 1.3 up
ledged = _tri(_man(narrow) + _ring(R7 + 1.2, R7 + 1.6, 9.0))  # 0.4 mm ledges, in the core, 2.5 mm past each side
centers = -180 + 4.0 * (np.arange(90) + 0.5)
t_rec, t_ai = 1.58, np.full(90, 2.9)
for name, m_, low in (('plain', plain, 2.9), ('grooved', grooved, 1.3), ('ledged', ledged, 0.4)):
    runs = S.layer_runs(m_, R7, centers)
    tops = [max(b for _, b in r) for r in runs if r]
    thin = [min(b - a for a, b in r) for r in runs if r]
    assert len(tops) == 90 and abs(np.median(tops) - 2.9) < 0.05, (name, np.median(tops))
    assert abs(min(thin) - low) < 0.08, (name, min(thin))  # the groove floor / the ledge is read as metal
    kt = S.fit_kt_floor(t_ai, runs)
    tn = t_ai * np.maximum(kt, t_rec / 2.9)
    for j, r in enumerate(runs):
        for a, b in r:
            a0 = max(a, 0.0)
            got = float(S.layered_heights(b, 2.9, tn[j]) - S.layered_heights(a0, 2.9, tn[j]))
            keep = S.FIT_FLOOR if a <= S.BORE_REACH else S.FIT_ORNAMENT_FLOOR
            assert got >= min(b - a0, keep) - 1e-3, (name, j, a, b, got)
    print(f'fit floor {name}: kt {kt.min():.3f}-{kt.max():.3f}, fitted peak {tn.min():.3f}')
    if name == 'plain':
        assert kt.max() <= t_rec / 2.9 + 1e-6, 'a solid band is fitted to the recommended section'
    else:
        assert kt.min() > t_rec / 2.9 + 0.02, f'{name}: the groove / the ledge holds the fit back'
# the fit alone (kt = 1.58 / 2.9) took the groove's 1.3 mm to 1.3 x (1.58 - 0.79) / (2.9 - 0.79) = 0.49 mm
assert float(S.layered_heights(1.3, 2.9, 1.58)) < 0.5
print('section fit floor ok')
# job.step_shank applies the floor only when castability flags the fitted ring (#138: no gold where nothing is thin)
thin_band, sound_band = (_tri(_ring(R7, R7 + t, 5.0)) for t in (0.8, 1.6))  # make_shank refuses 0.8 itself
flag = S.thin_wall_flag(thin_band)
print('thin wall flag: 0.8 mm band ->', flag, '| 1.6 mm band ->', S.thin_wall_flag(sound_band))
assert flag and 'solid shank' in flag, flag
assert S.thin_wall_flag(sound_band) is None
