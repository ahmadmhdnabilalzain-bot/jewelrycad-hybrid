"""Blender side of engine/bench/look.py: quick studio pictures of a build, one from the photo's camera and free views.

Run by engine/bench/look.py, never by hand: <python with bpy> render/bench_look.py look.json. Units: 1 = 1 mm.
"""
import json
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

FREE = {  # eye direction, up
    'front': ((.35, -1, .55), (0, 0, 1)), 'top': ((0, 0, 1), (0, 1, 0)), 'side': ((0, -1, 0), (0, 0, 1)),
    'back': ((.5, 1, .8), (0, 0, 1)), 'under': ((0, .35, -1), (0, 1, 0)), 'end': ((1, 0, 0), (0, 0, 1))}
STUDIO = 'datafiles/studiolights/world/interior.exr'      # ships with Blender (CC0)
SMOOTH_DEG = 28
LAMP = 0.6
TENT = [(-1.0, .30), (-.25, .50), (.10, .74), (.55, .95), (1.0, .86)]   # a light tent, floor to top: how white it is by height
FLAGS = [((-.75, -.45, .48), 9), ((.85, -.2, .5), 7), ((.1, .75, .65), 8)]     # dark cards in it: (towards, half width deg)
FLAG, FLAG_EDGE_DEG = .15, 9
PAINT = 'paint'
LENS_SAMPLES = 4                                           # times as many through a lens: the soft outline is not denoised
SHADE, SUN = 0.12, 2.2                                     # light in the shadows and of the low lamp


def material(inputs, painted=False):
    m = bpy.data.materials.new('look')
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    for k, v in inputs.items():
        b.inputs[k].default_value = v
    if painted:                                            # its own colour at every vertex, smooth from one to the next
        paint = m.node_tree.nodes.new('ShaderNodeVertexColor')
        paint.layer_name = PAINT
        m.node_tree.links.new(paint.outputs['Color'], b.inputs['Base Color'])
    return m


def load(path, mat, smooth):
    if path.endswith('.ply'):
        bpy.ops.wm.ply_import(filepath=path, import_colors='SRGB')
    else:
        bpy.ops.wm.stl_import(filepath=path)
    o = bpy.context.selected_objects[0]
    for layer in o.data.color_attributes:
        layer.name = PAINT
    o.data.materials.append(mat)
    if smooth:
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(SMOOTH_DEG))
        flat = o.modifiers.new('flat faces stay flat', 'WEIGHTED_NORMAL')      # a large facet beside small ones keeps its
        flat.keep_sharp = True                                                 # own normal: no streaks across a flat face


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


def tent(scene):
    """The white box of a shop or auction photo: bright from everywhere, a few black cards to draw the edges."""
    w = bpy.data.worlds.new('tent')
    scene.world, w.use_nodes = w, True
    tree = w.node_tree
    new, link = tree.nodes.new, tree.links.new
    way = new('ShaderNodeTexCoord').outputs['Generated']
    xyz = new('ShaderNodeSeparateXYZ')
    link(way, xyz.inputs[0])
    height = new('ShaderNodeMapRange')
    height.inputs['From Min'].default_value = -1
    link(xyz.outputs['Z'], height.inputs['Value'])
    ramp = new('ShaderNodeValToRGB')
    while len(ramp.color_ramp.elements) < len(TENT):
        ramp.color_ramp.elements.new(.5)
    for stop, (z, white) in zip(ramp.color_ramp.elements, TENT):
        stop.position, stop.color = (z + 1) / 2, (white, white, white, 1)
    link(height.outputs[0], ramp.inputs[0])
    colour = ramp.outputs[0]
    for towards, half in FLAGS:
        dot = new('ShaderNodeVectorMath')
        dot.operation = 'DOT_PRODUCT'
        dot.inputs[1].default_value = Vector(towards).normalized()
        link(way, dot.inputs[0])
        card = new('ShaderNodeMapRange')                   # soft: a hard edge draws specks on every bead
        card.inputs['From Min'].default_value = math.cos(math.radians(half + FLAG_EDGE_DEG))
        card.inputs['From Max'].default_value = math.cos(math.radians(half))
        link(dot.outputs['Value'], card.inputs['Value'])
        mix = new('ShaderNodeMix')
        mix.data_type = 'RGBA'
        link(card.outputs[0], mix.inputs['Factor'])
        a, b = (i for i in mix.inputs if i.type == 'RGBA')
        b.default_value = (FLAG, FLAG, FLAG, 1)
        link(colour, a)
        colour = next(o for o in mix.outputs if o.type == 'RGBA')
    link(colour, tree.nodes['Background'].inputs[0])


def low_sun(scene, light):
    """One hard lamp low over the picture and a little grey light in the shadows. It is turned with each camera."""
    w = bpy.data.worlds.new('dim')
    scene.world, w.use_nodes = w, True
    w.node_tree.nodes['Background'].inputs[0].default_value = (1, 1, 1, 1)
    w.node_tree.nodes['Background'].inputs[1].default_value = SHADE
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
    sun.data.energy, sun.data.angle = SUN / math.sin(math.radians(light['above_deg'])) ** .5, math.radians(1)
    scene.collection.objects.link(sun)
    return sun


def aim(sun, cam, light):
    turn, up = math.radians(90 - 30 * light['clock']), math.radians(light['above_deg'])
    to_lamp = Vector((math.cos(turn) * math.cos(up), math.sin(turn) * math.cos(up), math.sin(up)))
    sun.matrix_world = (cam.matrix_world.to_3x3() @ to_lamp).to_track_quat('Z', 'Y').to_matrix().to_4x4()


def photo_camera(obj, c, lens=None):
    """The fitted pinhole camera (engine/bench/camera.py), pixel for pixel, or with the photo's lens (engine/bench/lens.py)."""
    data, side = obj.data, max(c['width'], c['height'])
    data.type, data.sensor_width, data.clip_end = 'PERSP', 36, 1e4
    data.lens = c['focal'] * 36 / side
    data.shift_x, data.shift_y = (c['width'] / 2 - c['cx']) / side, (c['cy'] - c['height'] / 2) / side
    rows = [Vector(r) for r in c['rot']]
    obj.matrix_world = Matrix.Translation(rows[2] * c['dist']) @ Matrix(rows).transposed().to_4x4()
    if lens:                                               # Blender takes `lens` as mm and the scene as metres
        data.dof.use_dof, data.dof.focus_distance = True, lens['focus_mm']
        data.dof.aperture_fstop = data.lens / 1000 / lens['aperture_mm']


def free_camera(obj, view, bounds):
    eye, up = (Vector(v) for v in FREE[view])
    lo, hi = (Vector(b) for b in bounds)
    z = eye.normalized()
    x = up.cross(z).normalized()
    y = z.cross(x)
    corners = [Vector((a, b, c)) for a in (lo.x, hi.x) for b in (lo.y, hi.y) for c in (lo.z, hi.z)]
    spans = [[c.dot(a) for c in corners] for a in (x, y)]
    obj.data.type, obj.data.shift_x, obj.data.shift_y = 'ORTHO', 0, 0
    obj.data.dof.use_dof = False                           # the lens is the photo's: no other view has it
    obj.data.ortho_scale = 1.06 * max(max(s) - min(s) for s in spans)
    mid = sum((a * (max(s) + min(s)) / 2 for a, s in zip((x, y), spans)), Vector())
    obj.matrix_world = Matrix.Translation(mid + z * 500) @ Matrix((x, y, z)).transposed().to_4x4()


def main():
    with open(sys.argv[-1], encoding='utf-8') as f:
        job = json.load(f)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    for body in job['bodies']:                             # {'stl', 'smooth', 'material': Principled BSDF inputs}
        load(body['stl'], material(body['material'], body.get('painted', False)), body['smooth'])
    light = job.get('light')
    if light:
        sun = low_sun(sc, light)
    else:
        {'studio': studio, 'tent': tent}[job['room']](sc)
    cam = bpy.data.objects.new('camera', bpy.data.cameras.new('camera'))
    sc.collection.objects.link(cam)
    sc.camera, sc.render.engine = cam, 'CYCLES'
    sc.cycles.use_denoising = True
    sc.render.film_transparent, sc.view_settings.view_transform = True, 'Standard'
    for v in job['views']:
        c, size, lens = job['camera'], job['size'], job.get('lens') if v == 'photo' else None
        sc.cycles.samples = job['samples'] * (LENS_SAMPLES if lens else 1)
        k = size / max(c['width'], c['height'])
        sc.render.resolution_x = round(c['width'] * k) if v == 'photo' else size
        sc.render.resolution_y = round(c['height'] * k) if v == 'photo' else size
        if v == 'photo':
            photo_camera(cam, c, lens)
        else:
            cam.data.clip_end = 1e4
            free_camera(cam, v, job['bounds'])
        if light:
            aim(sun, cam, light)
        sc.render.filepath = os.path.join(job['out'], f'{v}.png')
        bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    main()
