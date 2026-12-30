# SPDX-License-Identifier: GPL-3.0-or-later
"""Blender's modelling tools for engine/bench/blender.py, in Blender's own process (bpy is GPL: the engine never imports
it).  python blender_ops.py job.npz out.npz

job.npz: `job` (JSON: op and its numbers), v0/f0, v1/f1 ... (meshes in mm), other arrays of the op. out.npz: v, f.
A request that cannot be met ends with a line `BLENDER_OPS: <words>` and code 1. One Blender unit is one mm.
"""
import json
import sys

import bpy                  # first: the wheel brings bmesh and mathutils with it
import bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree


CLOTH_SCALE = 0.1
TOUCH_MM = 1e-4


class Refused(Exception):
    pass


def new(name, data):
    o = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(o)
    return o


def mesh_object(v, f, name='m'):
    me = bpy.data.meshes.new(name)
    me.from_pydata(v.tolist(), [], f.tolist())
    me.update()
    return new(name, me)


def evaluated(o):
    """The object with its modifiers, as (vertices, triangles)."""
    graph = bpy.context.evaluated_depsgraph_get()
    seen = o.evaluated_get(graph)
    bm = bmesh.new()
    bm.from_mesh(seen.to_mesh())
    if o.type == 'CURVE':                                          # the caps of a bevelled curve are its own vertices
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.verts.index_update()
    v = np.array([p.co[:] for p in bm.verts], np.float64).reshape(-1, 3)
    f = np.array([[p.index for p in t.verts] for t in bm.faces], np.int64).reshape(-1, 3)
    bm.free()
    seen.to_mesh_clear()
    return v, f


def set_vertices(o, v):
    o.data.vertices.foreach_set('co', np.asarray(v, np.float32).ravel())
    o.data.update()


def group(o, weights):
    g = o.vertex_groups.new(name='w')
    for i, w in enumerate(weights):
        if w > 0:
            g.add([i], float(w), 'REPLACE')
    return g.name


def normals(o):
    n = np.empty(len(o.data.vertices) * 3, np.float32)
    o.data.vertex_normals.foreach_get('vector', n)
    return n.reshape(-1, 3)


def curve(name, points, kind='POLY', cyclic=False, radius=None, tilt=None):
    data = bpy.data.curves.new(name, 'CURVE')
    data.dimensions = '3D'
    data.twist_mode = 'Z_UP'
    s = data.splines.new(kind)
    pts = s.bezier_points if kind == 'BEZIER' else s.points
    pts.add(len(points) - len(pts))
    for i, (p, q) in enumerate(zip(pts, points)):
        if kind == 'BEZIER':
            p.co = q
            p.handle_left_type = p.handle_right_type = 'AUTO'
        else:
            p.co = (*q, 1)
        p.radius = 1.0 if radius is None else float(radius[i])
        p.tilt = 0.0 if tilt is None else float(tilt[i])
    s.use_cyclic_u = cyclic
    return new(name, data)


# ---- the operations: each takes the job and its arrays, gives (vertices, triangles) ----

def deform(job, a):
    """Bend, twist or taper (SimpleDeform). `frame` rows: the part's `along`, `toward` and third axes."""
    r = np.array(job['frame'], float)
    v = a['v0']
    middle = (v.min(0) + v.max(0)) / 2
    o = mesh_object((v - middle) @ r.T, a['f0'])
    m = o.modifiers.new('d', 'SIMPLE_DEFORM')
    m.deform_method = job['method']
    m.deform_axis = 'Z' if job['method'] == 'BEND' else 'X'      # Blender's bend turns x towards y, about z
    if job['method'] == 'TAPER':
        m.factor = job['amount']
    else:
        m.angle = np.radians(job['amount'])
    got, f = evaluated(o)
    return got @ r + middle, f


def lattice(job, a):
    v = a['v0']
    lo, hi = v.min(0), v.max(0)
    size = np.maximum(hi - lo, 1e-9)
    n = job['divisions']
    data = bpy.data.lattices.new('l')
    data.points_u, data.points_v, data.points_w = n
    for axis, k in zip('uvw', n):
        setattr(data, f'interpolation_type_{axis}', 'KEY_LINEAR' if k == 2 else 'KEY_BSPLINE')
    cage = new('l', data)
    cage.location = tuple((lo + hi) / 2)
    cage.scale = tuple(size)
    for i, j, k, dx, dy, dz in job['moves']:
        p = data.points[i + j * n[0] + k * n[0] * n[1]]
        p.co_deform = Vector(p.co) + Vector((dx / size[0], dy / size[1], dz / size[2]))
    o = mesh_object(v, a['f0'])
    o.modifiers.new('l', 'LATTICE').object = cage
    return evaluated(o)


def along_curve(job, a):
    v = a['v0'].copy()
    v[:, 0] -= v[:, 0].min()
    o = mesh_object(v, a['f0'])
    path = curve('p', a['path'].tolist())
    m = o.modifiers.new('c', 'CURVE')
    m.object, m.deform_axis = path, 'POS_X'
    return evaluated(o)


def sweep(job, a):
    path, section = a['path'], a['section']
    shape = curve('s', [(x, y, 0) for x, y in section.tolist()], cyclic=True)
    line = curve('p', path.tolist(), kind='BEZIER', radius=a['scale'], tilt=np.radians(a['twist']))
    line.data.bevel_mode, line.data.bevel_object = 'OBJECT', shape
    line.data.use_fill_caps = True
    line.data.resolution_u = job['steps']
    return evaluated(line)


def displace(job, a):
    v = a['v0']
    x0, y0, x1, y1 = job['box']
    o = mesh_object(v, a['f0'])
    pic = a['picture']
    img = bpy.data.images.new('h', pic.shape[1], pic.shape[0], alpha=True, float_buffer=True)
    img.colorspace_settings.name = 'Non-Color'
    rgba = np.ones((*pic.shape, 4), np.float32)
    rgba[..., :3] = pic[::-1, :, None]                              # Blender counts rows from the bottom
    img.pixels.foreach_set(rgba.ravel())
    tex = bpy.data.textures.new('h', 'IMAGE')
    tex.image, tex.extension = img, 'EXTEND'
    uv = o.data.uv_layers.new(name='uv')
    at = np.array([loop.vertex_index for loop in o.data.loops])
    uv.data.foreach_set('uv', ((v[at, :2] - (x0, y0)) / (x1 - x0, y1 - y0)).astype(np.float32).ravel())
    inside = (v[:, 0] >= x0) & (v[:, 0] <= x1) & (v[:, 1] >= y0) & (v[:, 1] <= y1)
    m = o.modifiers.new('d', 'DISPLACE')
    m.texture, m.texture_coords, m.uv_layer = tex, 'UV', 'uv'
    m.direction, m.mid_level, m.strength = 'Z', 0.0, job['depth']
    m.vertex_group = group(o, np.clip((normals(o)[:, 2] - 0.2) / 0.3, 0, 1) * inside)     # the face the eye sees
    return evaluated(o)


def drape(job, a):
    v = a['v0'].copy()
    target = BVHTree.FromPolygons(a['v1'].tolist(), a['f1'].tolist())
    height = v[:, 2] - v[:, 2].min() - job['sink']
    top = float(a['v1'][:, 2].max()) + 1
    for i, (x, y, _) in enumerate(v):
        hit = target.ray_cast((x, y, top), (0, 0, -1))[0]
        if hit is None:
            raise Refused(f'the part misses the target below ({x:.2f}, {y:.2f}); move or shorten it')
        v[i, 2] = hit.z + height[i]
    return v, a['f0']


def smooth(job, a):
    o = mesh_object(a['v0'], a['f0'])
    free = np.ones(len(a['v0']))
    if job['keep_deg'] is not None:
        bm = bmesh.new()
        bm.from_mesh(o.data)
        limit = np.radians(job['keep_deg'])
        for e in bm.edges:
            if len(e.link_faces) == 2 and e.calc_face_angle(0) > limit:
                free[[p.index for p in e.verts]] = 0
        bm.free()
    m = o.modifiers.new('s', 'LAPLACIANSMOOTH')
    m.lambda_factor, m.iterations = job['strength'], job['iterations']
    m.use_volume_preserve, m.use_normalized = True, True
    m.vertex_group = group(o, free)
    return evaluated(o)


def voxel(o, size, smooth_iterations=0):
    o.modifiers.clear()
    m = o.modifiers.new('r', 'REMESH')
    m.mode, m.voxel_size, m.adaptivity = 'VOXEL', size, 0.0
    if smooth_iterations:
        s = o.modifiers.new('s', 'LAPLACIANSMOOTH')
        s.lambda_factor, s.iterations = 0.5, smooth_iterations
        s.use_volume_preserve, s.use_normalized = True, True
    return evaluated(o)


def remesh(job, a):
    o, size = mesh_object(a['v0'], a['f0']), job['voxel']
    v, f = voxel(o, size)
    inside = a['v0'].min(0), a['v0'].max(0)
    lost = max((v.min(0) - inside[0]).max(), (inside[1] - v.max(0)).max()) if len(v) else np.inf
    if lost > 2 * size:                                # a tip or pin the cells did not catch is gone without a trace
        raise Refused(f'a part thinner than the voxel was lost ({lost:.2f} mm of the outline); use a smaller voxel_mm '
                      'or unite that part afterwards')
    return voxel(o, size, job['smooth']) if job['smooth'] else (v, f)


def thicken(job, a):
    o = mesh_object(a['v0'], a['f0'])
    m = o.modifiers.new('t', 'SOLIDIFY')
    m.thickness, m.offset, m.use_even_offset = job['thickness'], 0.0, True
    return evaluated(o)


def bevel(job, a):
    o = mesh_object(a['v0'], a['f0'])
    m = o.modifiers.new('b', 'BEVEL')
    m.width, m.segments = job['width'], job['segments']
    m.limit_method, m.angle_limit, m.use_clamp_overlap = 'ANGLE', np.radians(job['angle']), False
    return evaluated(o)


def cloth(job, a):
    """A square cloth dropped on the form, then given its thickness and made one clean skin. Blender's cloth is tuned
    for metres, so it falls at a tenth of the size (a 12 mm square as a 1.2 m one) and is scaled back."""
    scene, k = bpy.context.scene, CLOTH_SCALE
    wall = job['thickness'] * k
    form = mesh_object(a['v0'] * k, a['f0'], 'form')
    form.modifiers.new('c', 'COLLISION')
    form.collision.thickness_outer = wall / 2
    (w, h), (cx, cy) = job['size'], job['centre']
    nx, ny = (int(np.ceil(s / job['spacing'])) + 1 for s in (w, h))
    z = float(a['v0'][:, 2].max()) + job['thickness']
    v = k * np.array([(cx + x, cy + y, z) for y in np.linspace(-h / 2, h / 2, ny) for x in np.linspace(-w / 2, w / 2, nx)])
    f = np.array([(p, p + 1, p + nx + 1, p + nx) for j in range(ny - 1) for p in range(j * nx, j * nx + nx - 1)])
    o = mesh_object(v, f, 'cloth')
    m = o.modifiers.new('cl', 'CLOTH')
    m.settings.bending_stiffness = job['stiffness']
    m.collision_settings.distance_min = wall / 2
    m.collision_settings.use_self_collision = True
    m.collision_settings.self_distance_min = min(wall / 2, 0.4 * job['spacing'] * k)     # nearer points blow it apart
    m.point_cache.frame_end = job['frames']
    for frame in range(1, job['frames'] + 1):
        scene.frame_set(frame)
    got, tris = evaluated(o)
    fallen = mesh_object(got / k, tris, 'fallen')
    s = fallen.modifiers.new('t', 'SOLIDIFY')
    s.thickness, s.offset = job['thickness'], 0.0
    return voxel(mesh_object(*evaluated(fallen), 'cloth_solid'), job['voxel'])      # voxel() clears the modifiers


def crossings(v, f) -> list:
    """Triangles that cut another one they share no corner with: each has corners on both sides of the other's plane.
    (Blender's overlap alone also reports slivers that only lie in one plane.)"""
    tree = BVHTree.FromPolygons(v.tolist(), f.tolist())
    pairs = np.array([(i, j) for i, j in tree.overlap(tree) if i < j and not set(f[i]) & set(f[j])], int).reshape(-1, 2)
    if not len(pairs):
        return []
    a, b = v[f[pairs[:, 0]]], v[f[pairs[:, 1]]]

    def straddles(of, by):
        n = np.cross(by[:, 1] - by[:, 0], by[:, 2] - by[:, 0])
        n /= np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
        side = np.einsum('kij,kj->ki', of - by[:, :1], n)
        return (side.max(1) > TOUCH_MM) & (side.min(1) < -TOUCH_MM)

    return pairs[straddles(a, b) & straddles(b, a), 0].tolist()


OPS = {op.__name__: op for op in (deform, lattice, along_curve, sweep, displace, drape, smooth, remesh, thicken, bevel, cloth)}


def main(argv):
    source, target = argv
    with np.load(source) as z:
        a = {k: z[k] for k in z.files}
    job = json.loads(str(a.pop('job')))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    v, f = OPS[job['op']](job, a)
    if not len(f):
        raise Refused('nothing is left of the part')
    if bad := crossings(v, f):
        x, y, z = v[f[bad[0]]].mean(0)
        raise Refused(f'the result crosses itself in {len(bad)} places, the first at ({x:.2f}, {y:.2f}, {z:.2f}); use a '
                      'smaller angle, width, depth or thickness')
    np.savez(target, v=v, f=f)


if __name__ == '__main__':
    try:
        main(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:])
    except Refused as e:
        print(f'BLENDER_OPS: {e}', flush=True)
        sys.exit(1)
