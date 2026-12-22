"""Blender side of engine/bench/look.py: quick studio pictures of a build, one from the photo's camera and free views.

Run by engine/bench/look.py, never by hand: <python with bpy> render/bench_look.py look.json. Units: 1 = 1 mm.
"""
import json
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

GOLD = {'yellow': (1.0, .72, .33), 'rose': (.93, .62, .48), 'white': (.88, .88, .87)}
FREE = {  # eye direction, up
    'front': ((.35, -1, .55), (0, 0, 1)), 'top': ((0, 0, 1), (0, 1, 0)), 'side': ((0, -1, 0), (0, 0, 1)),
    'back': ((.5, 1, .8), (0, 0, 1)), 'under': ((0, .35, -1), (0, 1, 0)), 'end': ((1, 0, 0), (0, 0, 1))}
STUDIO = 'datafiles/studiolights/world/interior.exr'      # ships with Blender (CC0)
SMOOTH_DEG = 28
LAMP = 0.6


def material(name, **inputs):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    for k, v in inputs.items():
        b.inputs[k.replace('_', ' ')].default_value = v
    return m


def load(path, mat, smooth):
    bpy.ops.wm.stl_import(filepath=path)
    o = bpy.context.selected_objects[0]
    o.data.materials.append(mat)
    if smooth:
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(SMOOTH_DEG))


def studio(scene):
    w = bpy.data.worlds.new('studio')
    scene.world, w.use_nodes = w, True
    tree = w.node_tree
    env = tree.nodes.new('ShaderNodeTexEnvironment')
    env.image = bpy.data.images.load(os.path.join(bpy.utils.resource_path('LOCAL'), STUDIO))
    grey = tree.nodes.new('ShaderNodeHueSaturation')       # neutral light: the room's own colours tint white gold
    grey.inputs['Saturation'].default_value = 0.1
    tree.links.new(env.outputs[0], grey.inputs['Color'])
    cap = tree.nodes.new('ShaderNodeMix')                  # lamps no brighter than paper: a facet that mirrors one would
    cap.data_type, cap.blend_type = 'RGBA', 'DARKEN'       # melt into a white page and look like a missing piece
    cap.inputs['Factor'].default_value = 1
    a, b = (i for i in cap.inputs if i.type == 'RGBA')
    b.default_value = (LAMP, LAMP, LAMP, 1)
    tree.links.new(grey.outputs[0], a)
    tree.links.new(next(o for o in cap.outputs if o.type == 'RGBA'), tree.nodes['Background'].inputs[0])
    tree.nodes['Background'].inputs[1].default_value = 1.6


def photo_camera(obj, c):
    """The fitted pinhole camera (engine/bench/camera.py), pixel for pixel."""
    data, side = obj.data, max(c['width'], c['height'])
    data.type, data.sensor_width, data.clip_end = 'PERSP', 36, 1e4
    data.lens = c['focal'] * 36 / side
    data.shift_x, data.shift_y = (c['width'] / 2 - c['cx']) / side, (c['cy'] - c['height'] / 2) / side
    rows = [Vector(r) for r in c['rot']]
    obj.matrix_world = Matrix.Translation(rows[2] * c['dist']) @ Matrix(rows).transposed().to_4x4()


def free_camera(obj, view, bounds):
    eye, up = (Vector(v) for v in FREE[view])
    lo, hi = (Vector(b) for b in bounds)
    z = eye.normalized()
    x = up.cross(z).normalized()
    y = z.cross(x)
    corners = [Vector((a, b, c)) for a in (lo.x, hi.x) for b in (lo.y, hi.y) for c in (lo.z, hi.z)]
    spans = [[c.dot(a) for c in corners] for a in (x, y)]
    obj.data.type, obj.data.shift_x, obj.data.shift_y = 'ORTHO', 0, 0
    obj.data.ortho_scale = 1.06 * max(max(s) - min(s) for s in spans)
    mid = sum((a * (max(s) + min(s)) / 2 for a, s in zip((x, y), spans)), Vector())
    obj.matrix_world = Matrix.Translation(mid + z * 500) @ Matrix((x, y, z)).transposed().to_4x4()


def main():
    with open(sys.argv[-1], encoding='utf-8') as f:
        job = json.load(f)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    load(job['metal'], material('gold', Base_Color=(*GOLD[job['colour']], 1), Metallic=1, Roughness=.08), True)
    if job['gems']:
        load(job['gems'], material('gem', Roughness=0, IOR=2.417, Transmission_Weight=1), False)
    for i, (path, colour) in enumerate(job.get('parts') or ()):
        load(path, material(f'part {i}', Base_Color=(*GOLD[colour], 1), Metallic=1, Roughness=.08), True)
    studio(sc)
    cam = bpy.data.objects.new('camera', bpy.data.cameras.new('camera'))
    sc.collection.objects.link(cam)
    sc.camera, sc.render.engine = cam, 'CYCLES'
    sc.cycles.samples, sc.cycles.use_denoising = job['samples'], True
    sc.render.film_transparent, sc.view_settings.view_transform = True, 'Standard'
    for v in job['views']:
        c, size = job['camera'], job['size']
        k = size / max(c['width'], c['height'])
        sc.render.resolution_x = round(c['width'] * k) if v == 'photo' else size
        sc.render.resolution_y = round(c['height'] * k) if v == 'photo' else size
        if v == 'photo':
            photo_camera(cam, c)
        else:
            cam.data.clip_end = 1e4
            free_camera(cam, v, job['bounds'])
        sc.render.filepath = os.path.join(job['out'], f'{v}.png')
        bpy.ops.render.render(write_still=True)


main()
