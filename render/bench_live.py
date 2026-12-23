# SPDX-License-Identifier: GPL-3.0-or-later
"""Blender side of engine/bench/live.py: one process that stays open and holds the piece as named objects.

Started by engine/bench/live.py, never by hand: <python with bpy> render/bench_live.py <channel folder>. It talks by files
alone (no socket: the agent's sandbox and Landlock block TCP): `request.json` in, `reply.json` out. A request names every
part of the scene and its digest, so a new process rebuilds the whole scene from the parts on disk. 1 unit = 1 mm.
"""
import fcntl
import json
import os
import resource
import sys
import time
import traceback
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench_look as L  # noqa: E402  (materials, rooms, lamp and cameras are the same as for every other picture)

IDLE_S = 1800                      # a forgotten process ends itself
POLL_S = 0.02


class Scene:
    def __init__(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        self.sc = bpy.context.scene
        self.cam = bpy.data.objects.new('camera', bpy.data.cameras.new('camera'))
        self.sc.collection.objects.link(self.cam)
        self.sc.camera, self.sc.render.engine = self.cam, 'CYCLES'
        self.sc.render.film_transparent = True
        self.sc.render.use_persistent_data = True          # the unchanged parts are not prepared again for each picture
        self.parts, self.worlds, self.sun = {}, {}, None   # name -> (digest, object)

    def sync(self, parts) -> list[str]:
        """Make the scene hold exactly `parts`; the names that changed, a removed one as -name."""
        wanted = {p['name']: p for p in parts}
        changed = []
        for name in [n for n in self.parts if n not in wanted]:
            self.remove(name)
            changed.append(f'-{name}')
        for name, part in wanted.items():
            if name in self.parts and self.parts[name][0] == part['digest']:
                self.dress(name, part['material'])         # matt or polished: the same part
                continue
            if name in self.parts:
                self.remove(name)
            self.parts[name] = [part['digest'], self.add(name, part), part['material']]
            changed.append(name)
        return changed

    def dress(self, name, material):
        _, obj, worn = self.parts[name]
        if worn != material:
            painted = L.PAINT in obj.data.color_attributes
            obj.data.materials[0] = L.material(material, painted)
            self.parts[name][2] = material

    def remove(self, name):
        obj = self.parts.pop(name)[1]
        mesh = obj.data
        bpy.data.objects.remove(obj)
        bpy.data.meshes.remove(mesh)

    def add(self, name, part):
        with np.load(part['file'], allow_pickle=False) as z:
            v, f = z['v'], z['f']
            colours = z['c'] if 'c' in z.files else None
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(v.tolist(), [], f.tolist())
        mesh.update()
        if colours is not None:
            layer = mesh.color_attributes.new(L.PAINT, 'BYTE_COLOR', 'POINT')
            layer.data.foreach_set('color_srgb', (colours / 255).astype(np.float32).ravel())
        obj = bpy.data.objects.new(name, mesh)
        self.sc.collection.objects.link(obj)
        mesh.materials.append(L.material(part['material'], colours is not None))
        if part['smooth']:
            bpy.ops.object.select_all(action='DESELECT')
            obj.select_set(True)
            bpy.context.view_layer.objects.active = obj
            bpy.ops.object.shade_smooth_by_angle(angle=np.radians(L.SMOOTH_DEG))
            flat = obj.modifiers.new('flat faces stay flat', 'WEIGHTED_NORMAL')
            flat.keep_sharp = True
        return obj

    def world(self, room):
        if room not in self.worlds:
            if room == 'low':
                self.sun = L.low_sun(self.sc, self.light)
            else:
                {'studio': L.studio, 'tent': L.tent}[room](self.sc)
            self.worlds[room] = self.sc.world
        self.sc.world = self.worlds[room]
        if self.sun:
            self.sun.hide_render = room != 'low'

    def shot(self, shot, camera, bounds):
        """One picture. view 'photo' or one of bench_look.FREE; box: photo pixels, drawn at full detail; ids: every part in a
        flat grey of its own number (1, 2, ...), for outlines."""
        render, size, view = self.sc.render, shot['size'], shot['view']
        render.use_border = render.use_crop_to_border = False
        render.resolution_x = render.resolution_y = size
        if view == 'photo':
            w, h, box = camera['width'], camera['height'], shot.get('box')
            k = size / (max(box[2] - box[0], box[3] - box[1]) if box else max(w, h))
            render.resolution_x, render.resolution_y = round(w * k), round(h * k)
            if box:
                render.use_border = render.use_crop_to_border = True
                render.border_min_x, render.border_max_x = box[0] / w, box[2] / w
                render.border_min_y, render.border_max_y = 1 - box[3] / h, 1 - box[1] / h
            L.photo_camera(self.cam, camera)
        else:
            self.cam.data.clip_end = 1e4
            L.free_camera(self.cam, view, bounds)
        ids = shot.get('ids')
        kept = self.number(ids) if ids else None
        self.sc.cycles.samples = 1 if ids else shot['samples']
        self.sc.cycles.use_denoising = not ids
        self.sc.cycles.filter_width = 0.01 if ids else 1.5
        self.sc.view_settings.view_transform = 'Raw' if ids else 'Standard'
        render.dither_intensity = 0 if ids else 1
        if not ids:
            light = shot.get('light')
            if light:
                self.light = light
                self.world('low')
                L.aim(self.sun, self.cam, light)
            else:
                self.world(shot['room'])
        render.filepath = shot['out']
        bpy.ops.render.render(write_still=True)
        if kept:
            for name, material in kept.items():
                self.parts[name][1].data.materials[0] = material

    def number(self, names) -> dict:
        kept = {}
        for i, name in enumerate(names, 1):
            flat = bpy.data.materials.new('id')
            flat.use_nodes = True
            tree = flat.node_tree
            glow = tree.nodes.new('ShaderNodeEmission')
            glow.inputs['Color'].default_value = (i / 255, i / 255, i / 255, 1)
            tree.links.new(glow.outputs[0], tree.nodes['Material Output'].inputs['Surface'])
            kept[name] = self.parts[name][1].data.materials[0]
            self.parts[name][1].data.materials[0] = flat
        return kept


def answer(scene, request) -> dict:
    changed = scene.sync(request['parts'])
    for shot in request['shots']:
        scene.shot(shot, request.get('camera'), request.get('bounds'))
    try:
        now = int(Path('/proc/self/statm').read_text().split()[1]) * resource.getpagesize() // 2**20
    except OSError:
        now = None
    return {'changed': changed, 'rss_mb': now, 'peak_mb': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024}


def main():
    channel = Path(sys.argv[-1])
    lock = open(channel / 'server.lock', 'w')                  # held for life: who can take it knows this process is gone
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return
    scene = Scene()
    (channel / 'server.pid').write_text(str(os.getpid()))
    asked, last = channel / 'request.json', time.monotonic()
    while channel.is_dir() and time.monotonic() - last < IDLE_S:
        if not asked.is_file():
            time.sleep(POLL_S)
            continue
        request = json.loads(asked.read_text())
        asked.unlink()
        if request.get('quit'):
            break
        try:
            reply = answer(scene, request)
        except Exception:                                  # said to the asker, who decides; the scene is rebuilt after it
            reply = {'error': traceback.format_exc()[-1500:]}
            scene = Scene()
        (channel / 'reply.tmp').write_text(json.dumps(reply | {'id': request['id']}))
        os.replace(channel / 'reply.tmp', channel / 'reply.json')
        last = time.monotonic()
    (channel / 'server.pid').unlink(missing_ok=True)


if __name__ == '__main__':
    main()
