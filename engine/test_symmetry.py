"""Run: uv run python engine/test_symmetry.py  (offline, synthetic rings in the canonical frame, about a minute)"""
import manifold3d as m3
import numpy as np
import symmetry as S
import trimesh

Y = (0, 1.0, 0)


def man(t):
    return m3.Manifold(m3.Mesh(vert_properties=np.asarray(t.vertices, np.float32),
                               tri_verts=np.asarray(t.faces, np.uint32)))


def tri(m):
    o = m.to_mesh()
    return trimesh.Trimesh(np.asarray(o.vert_properties)[:, :3], np.asarray(o.tri_verts), process=False)


def ring(head_x=0.0, extra=None):
    """A 19 mm ID band (finger axis Y, head +Z) with a round head at x = head_x; extra: one more knob (x, z)."""
    band = trimesh.creation.torus(major_radius=10.5, minor_radius=1.0, major_sections=96, minor_sections=24)
    band.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    head = trimesh.creation.icosphere(subdivisions=3, radius=2.5)
    head.apply_translation([head_x, 0, 12.0])
    m = man(band) + man(head)
    if extra is not None:
        knob = trimesh.creation.icosphere(subdivisions=3, radius=1.6)
        knob.apply_translation([extra[0], 0, extra[1]])
        m = m + man(knob)
    return tri(m)


def rotated(mesh, deg):
    m = mesh.copy()
    m.apply_transform(trimesh.transformations.rotation_matrix(np.radians(deg), Y))
    return m


sym = ring()
p = S.find_plane(sym, (1.0, 0, 0), axis=Y)
assert p.score > 0.99 and abs(p.normal[0]) > 0.9999 and p.offset == 0.0, p
print('ok symmetric ring: plane x = 0, score', round(p.score, 4))

# a ring turned 4° about its finger axis: the plane follows the turn
p4 = S.find_plane(rotated(sym, 4), (1.0, 0, 0), axis=Y)
ang = np.degrees(np.arctan2(-p4.normal[2], p4.normal[0]))
assert abs(abs(ang) - 4) < 0.3 and p4.score > 0.99, (ang, p4)
print(f'ok turned ring: plane at {ang:.2f}°')

# free plane (non-ring): a box off the origin and tilted 3°: offset and tilt found
box = trimesh.creation.box([8.0, 3.0, 5.0])
box.apply_transform(trimesh.transformations.rotation_matrix(np.radians(3), [0, 0, 1]))
box.apply_translation([1.5, 0, 0])
pb = S.find_plane(box, (1.0, 0, 0))
assert pb.score > 0.99 and abs(pb.normal @ np.array([1.5, 0, 0]) - pb.offset) < 0.02, pb
names = [k for k, q in S.detect(box, ring=False)]
assert len(names) == 3 and all(q.score > 0.99 for _, q in S.detect(box, ring=False))
print('ok free plane: offset', round(pb.offset, 3), 'and three PCA planes')

# an asymmetric (bypass-like) ring scores below the gate; the gate never fires on it
asym = ring(head_x=3.5, extra=(-6.0, 9.5))
pa = S.find_plane(asym, (1.0, 0, 0), axis=Y)
assert pa.match < S.THRESHOLD, pa
assert not S.should_symmetrize('mirror', pa.match) and not S.should_symmetrize(None, pa.match)
out, rep = S.symmetrize(asym, 'mirror')
assert out is asym and rep['applied'] is False
print('ok asymmetric ring: match', round(pa.match, 3), '< gate', S.THRESHOLD, '→ unchanged')

# the gate
assert S.should_symmetrize('mirror', 0.95) and not S.should_symmetrize('none', 1.0)
assert not S.should_symmetrize('polar', 1.0) and not S.should_symmetrize(None, 0.85)
print('ok gate: mirror + score only; none/polar never')

# no harm: the symmetric ring comes back as itself
pitch = 0.1
back = S.mirror_average(sym, p, pitch=pitch)
d = S.surface_distance(back, sym)
assert back.is_watertight and d < 0.25 * pitch, d
assert abs(back.volume / sym.volume - 1) < 0.005, (back.volume, sym.volume)
print(f'ok no harm: moved {d:.4f} mm at pitch {pitch}, volume {back.volume / sym.volume - 1:+.4%}')

# known answer: a lopsided copy (one shoulder fatter, the head shifted sideways) is pulled back to the original
v = np.asarray(sym.vertices, float)
side = np.tanh(v[:, 0] / 1.0)
lop = sym.copy()
lop.vertices = v + (0.12 * side)[:, None] * np.asarray(sym.vertex_normals) + \
    (0.3 * np.clip(v[:, 2] / 12, 0, 1))[:, None] * np.array([1.0, 0, 0])
pl = S.find_plane(lop, (1.0, 0, 0), axis=Y)
fixed, rep = S.symmetrize(lop, 'mirror', pitch=pitch)
before, after = S.surface_distance(lop, sym), S.surface_distance(fixed, sym)
assert pl.match >= S.THRESHOLD > pa.match, (pl, pa)   # lopsided is still the same design; asym is not
assert rep['applied'] and rep['watertight'] and rep['score_after'] > 0.99, rep
assert after < 0.5 * before, (before, after)
print(f'ok lopsided ring: {before:.3f} → {after:.3f} mm from the original; score {pl.score:.3f} → '
      f'{rep["score_after"]}, match {pl.match:.3f}')

# exact halves: keep +X, mirror, union → watertight and symmetric
half = S.mirror_half(asym, pa, keep=+1)
ph = S.find_plane(half, (1.0, 0, 0), axis=Y)
assert half.is_watertight and ph.score > 0.99, ph
print('ok mirror_half: watertight, score', round(ph.score, 4))

# the guard: a thin wire on one side only passes the gate (same motifs, mostly) but the average would erase it
wire = trimesh.creation.cylinder(radius=0.3, height=7.0, sections=24)
wire.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, Y))
wire.apply_translation([3.5, 0, 13.5])
one_sided = tri(man(sym) + man(wire))
pw = S.find_plane(one_sided, (1.0, 0, 0), axis=Y)
kept, rep = S.symmetrize(one_sided, 'mirror', pitch=pitch)
assert S.should_symmetrize('mirror', pw.match), pw
assert kept is one_sided and rep['applied'] is False and not rep['harm']['ok'], rep
print(f"ok guard: a one-sided wire passes the gate (match {pw.match:.3f}) but the average would lose "
      f"{rep['harm']['lost_frac']:.1%} of the surface, so the mesh is kept")
