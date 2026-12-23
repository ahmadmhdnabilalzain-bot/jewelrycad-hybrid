"""The live bench: the piece stays open in Blender as named parts; change one and see it beside the photo in seconds.

    # build.py, beside build(photo):
    def parts(photo):      return [Part('band', band, WIDTH_MM), Part('head', head, material='white'), Part('stones', stones)]
    def camera_of(photo):  return camera.facing(...)

    python -m bench.live look build.py photo.png [--view over] [--matt] [--box x0 y0 x1 y1]      # from the job folder
    python -m bench.live stop

A part is computed again only when its code (with what it uses of the job folder) or its inputs changed. A part function
returns a trimesh or manifold3d solid in mm, or a list of export.Stone. Without parts(), build(photo) runs as ever and is
shown as metal, stones, fills and bought parts. Page: agent/skills/live_bench.md.

Blender runs as a program of its own (render/bench_live.py, GPL) and is reached by files in the channel folder, never by a
socket. manifest.json and parts/ are the whole scene: a Blender that died is started again and builds it from them.
"""
from __future__ import annotations

import argparse
import fcntl
import functools
import hashlib
import importlib.util
import inspect
import json
import linecache
import os
import pickle
import re
import signal
import subprocess
import sys
import time
import types
import uuid
from dataclasses import fields, is_dataclass
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image, ImageDraw
from scipy.ndimage import binary_erosion

from . import finish, fit_photo, look
from .camera import Camera, photo_mask

SCRIPT = Path(__file__).resolve().parents[2] / 'render' / 'bench_live.py'
SIZE, SAMPLES = 800, 12
START_S, DRAW_S = 60, 300
VIEWS = ('photo', 'over', 'front', 'top', 'side', 'back', 'under')
LIGHT = {'clock': 10.5, 'above_deg': look.RAKING_DEG}
COLOURS = [(220, 0, 0), (0, 130, 0), (0, 60, 230), (200, 0, 200), (0, 150, 170), (230, 120, 0), (110, 60, 200), (90, 90, 0)]
NAME = re.compile(r'[A-Za-z0-9_.:-]{1,60}')


class LiveError(Exception):
    """What went wrong, in words the agent can act on."""


class Part:
    def __init__(self, name: str, make, *args, material: str = 'yellow', smooth: bool = True):
        self.name, self.make, self.args, self.material, self.smooth = name, make, args, material, smooth


# ---- what a part depends on ----

def _feed(h, tag: str, data: bytes = b'') -> None:
    """One value into the hash, with its kind and length, so that no two different inputs spell the same bytes."""
    h.update(f'{tag}:{len(data)}:'.encode() + data)


def _digest(value, root: Path, h, seen: dict) -> None:
    """Feed h with everything of `value` that can change what a part comes out as. Code outside the job folder (the engine,
    libraries) does not change during a job and counts by name. What cannot be read counts as new every time."""
    value = inspect.unwrap(value) if callable(value) else value
    if isinstance(value, (str, bytes, int, float, bool, type(None))):
        _feed(h, type(value).__name__, repr(value).encode())
        return
    if id(value) in seen:                                   # met before: which one it was still counts
        _feed(h, 'again', str(seen[id(value)][0]).encode())
        return
    seen[id(value)] = len(seen), value                      # held, so that no later object gets the same id
    mine = lambda file: file is not None and Path(file).resolve().is_relative_to(root)
    if isinstance(value, types.FunctionType):
        _feed(h, 'function', value.__qualname__.encode())
        if not mine(value.__code__.co_filename):
            return
        _feed(h, 'source', inspect.getsource(value).encode())
        codes, names = [value.__code__], set()
        while codes:
            code = codes.pop()
            names |= set(code.co_names)
            codes += [c for c in code.co_consts if isinstance(c, types.CodeType)]
        used = {n: value.__globals__[n] for n in sorted(names) if n in value.__globals__}
        cells = tuple(c.cell_contents for c in value.__closure__ or ())
        _digest((used, cells, value.__defaults__, value.__kwdefaults__), root, h, seen)
    elif isinstance(value, types.ModuleType):
        _feed(h, 'module', value.__name__.encode())
        if mine(getattr(value, '__file__', None)):
            _feed(h, 'source', Path(value.__file__).read_bytes())
    elif isinstance(value, type):
        _feed(h, 'class', value.__qualname__.encode())
        module = sys.modules.get(value.__module__)
        if mine(getattr(module, '__file__', None)):
            _feed(h, 'source', inspect.getsource(value).encode())
    elif isinstance(value, np.ndarray):
        _feed(h, 'array', f'{value.shape}{value.dtype}'.encode())
        _feed(h, 'data', value.tobytes())
    elif isinstance(value, trimesh.Trimesh):
        _feed(h, 'mesh')
        _digest((np.asarray(value.vertices), np.asarray(value.faces)), root, h, seen)
    elif isinstance(value, dict):
        _feed(h, f'dict-{len(value)}')
        for k, v in value.items():
            _feed(h, 'entry')
            _digest(k, root, h, seen)
            _digest(v, root, h, seen)
    elif isinstance(value, (list, tuple, set, frozenset)):
        _feed(h, f'{type(value).__name__}-{len(value)}')
        for v in sorted(value, key=repr) if isinstance(value, (set, frozenset)) else value:
            _digest(v, root, h, seen)
    elif isinstance(value, Path):
        if value.is_file():
            _feed(h, 'file', value.read_bytes())
        else:
            _feed(h, 'path', str(value).encode())
    elif is_dataclass(value):
        _feed(h, 'dataclass')
        _digest((type(value), {f.name: getattr(value, f.name) for f in fields(value)}), root, h, seen)
    elif isinstance(value, functools.partial):
        _feed(h, 'partial')
        _digest((value.func, value.args, value.keywords), root, h, seen)
    else:
        try:
            _feed(h, 'pickled', pickle.dumps(value))
        except (pickle.PicklingError, TypeError, AttributeError):
            _feed(h, 'unreadable', os.urandom(16))


def digest(*values, root: Path) -> str:
    h, seen = hashlib.sha256(), {}
    _digest(values, root.resolve(), h, seen)
    return h.hexdigest()[:20]


# ---- long steps inside a part ----

_kept: tuple[Path, Path] | None = None        # (where results are kept, the job's code folder), while build() runs
KEEP = 4                                      # results of one function kept: a few values tried in turn, not every one


def kept(make, *args):
    """make(*args), or what it gave before for the same code and inputs: for a long step inside a part, so that a change
    after the step does not compute it again. Outside a bench build it just runs. The files are pickles the job's own
    code wrote; only that code's build reads them."""
    if _kept is None:
        return make(*args)
    folder, root = _kept
    file = folder / f'{make.__name__}-{digest(make, args, root=root)}.pkl'
    if file.is_file():
        os.utime(file)
        return pickle.loads(file.read_bytes())
    made = make(*args)
    folder.mkdir(parents=True, exist_ok=True)
    tmp = file.with_suffix('.tmp')
    tmp.write_bytes(pickle.dumps(made))
    tmp.replace(file)
    for old in sorted(folder.glob(f'{make.__name__}-*.pkl'), key=lambda f: f.stat().st_mtime_ns)[:-KEEP]:
        old.unlink()
    return made


# ---- the scene on disk ----

def _read(folder: Path) -> dict:
    f = folder / 'manifest.json'
    return json.loads(f.read_text(encoding='utf-8')) if f.is_file() else {'parts': {}, 'camera': None, 'source': None}


def _write(path: Path, data: dict) -> None:
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data), encoding='utf-8')
    tmp.replace(path)


def repair_mesh(solid) -> trimesh.Trimesh:
    """A part's solid as a trimesh, whichever it came as."""
    if isinstance(solid, trimesh.Trimesh):
        return solid
    import repair
    return repair.from_manifold(solid)


def _save(folder: Path, name: str, key: str, mesh, material: str, smooth: bool, by: str) -> dict:
    """One part's mesh on disk, and its entry. key names the content: the same key, the same file."""
    if not NAME.fullmatch(name):
        raise LiveError(f'part name {name!r}: letters, digits, _ . : - and at most 60')
    finish.material(material)                                      # a wrong name fails here, with the list
    mesh = repair_mesh(mesh)
    if not len(mesh.faces):
        raise LiveError(f'part {name}: no triangles')
    (folder / 'parts').mkdir(parents=True, exist_ok=True)
    file = f'{name.replace(":", "_")}-{key}.npz'
    data = {'v': np.asarray(mesh.vertices, np.float32), 'f': np.asarray(mesh.faces, np.int32)}
    if mesh.visual.kind == 'vertex':
        data['c'] = np.asarray(mesh.visual.vertex_colors, np.uint8)
    np.savez(folder / 'parts' / file, **data)
    for old in (folder / 'parts').glob(f'{name.replace(":", "_")}-*.npz'):
        if old.name != file:
            old.unlink()
    return {'file': file, 'digest': key, 'material': material, 'smooth': smooth, 'by': by,
            'bounds': np.asarray(mesh.bounds).tolist()}


def _stone_parts(folder: Path, name: str, stones, key: str) -> dict:
    """One part per stone material: look.gems draws them as cut."""
    out, by_material = {}, {}
    for mesh, stone in zip(look.gems(stones), stones):
        by_material.setdefault(stone.material, []).append(mesh)
    for material, meshes in by_material.items():
        label = name if len(by_material) == 1 else f'{name}:{material}'
        out[label] = _save(folder, label, key, trimesh.util.concatenate(meshes), material, False, 'build')
    return out


def _part(folder: Path, part: Part, key: str) -> dict:
    made = part.make(*part.args)
    if isinstance(made, (list, tuple)):
        return _stone_parts(folder, part.name, made, key)
    return {part.name: _save(folder, part.name, key, made, part.material, part.smooth, 'build')}


def _piece_parts(folder: Path, piece) -> dict:
    """A finished Piece as parts, dressed as look._draw draws it, lying as the photo shows it."""
    from .piece import as_photographed
    p = as_photographed(piece.shown())
    plain, plated = finish.areas(p.metal, p.plated)
    colour = p.order.colour
    named = [('metal', plain, colour), *((f'plated:{i}', m, n) for i, (n, m) in enumerate(plated)),
             *((f'fill:{i}:{n}', m, n) for i, (n, m) in enumerate(p.fills)),
             *((f'bought:{i}', m, colour) for i, (_, m) in enumerate(p.findings))]
    out = {}
    for name, mesh, material in named:
        key = digest(mesh, material, mesh.visual.vertex_colors if mesh.visual.kind == 'vertex' else None, root=folder)
        out[name] = _save(folder, name, key, mesh, material, True, 'build')
    if p.stones:
        out |= _stone_parts(folder, 'stones', p.stones, digest(list(p.stones), root=folder))
    return out


def _load(build_py: Path):
    spec = importlib.util.spec_from_file_location('piece_build', build_py)
    module = importlib.util.module_from_spec(spec)
    if str(build_py.parent) not in sys.path:
        sys.path.insert(0, str(build_py.parent))
    sys.modules[spec.name] = module      # dataclasses look a module up by name while it runs
    sys.dont_write_bytecode = True       # a cached .pyc is keyed on the second and the size: 4.0 made 4.5 would run as 4.0
    exec(compile(build_py.read_bytes(), str(build_py), 'exec'), module.__dict__)
    return module


def build(build_py, photo, folder) -> dict:
    """Bring the scene on disk up to date with build.py: {'changed': names, 'seconds': s}. Runs the job's code."""
    global _kept
    start = time.monotonic()
    build_py, photo, folder = Path(build_py).resolve(), Path(photo).resolve(), Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    linecache.checkcache()
    root = build_py.parent
    module = _load(build_py)
    had = _read(folder)
    old = had['parts']
    new = {n: e for n, e in old.items() if e['by'] == 'put'}
    source, cam = None, None
    if hasattr(module, 'parts'):
        if not hasattr(module, 'camera_of'):
            raise LiveError('build.py has parts(photo) but no camera_of(photo): the photo\'s camera, a bench.camera.Camera')
        cam = module.camera_of(photo)
        _kept = folder / 'kept', root
        try:
            for part in module.parts(photo):
                key = digest(part.make, part.args, part.material, part.smooth, root=root)
                same = {n: e for n, e in old.items() if e['digest'] == key and e['by'] == 'build'
                        and (n == part.name or n.startswith(f'{part.name}:')) and (folder / 'parts' / e['file']).is_file()}
                new |= same or _part(folder, part, key)
        finally:
            _kept = None
    else:
        source = digest(*sorted(root.rglob('*.py')), photo, root=root)
        if source == had['source']:
            new, cam = old, had['camera']
        else:
            piece = module.build(photo)
            new |= _piece_parts(folder, piece)
            cam = piece.camera
    if isinstance(cam, Camera):
        cam = cam.to_dict()
    _write(folder / 'manifest.json', {'parts': new, 'camera': cam, 'source': source})
    changed = [n for n, e in new.items() if old.get(n, {}).get('digest') != e['digest']]
    return {'changed': changed + [f'-{n}' for n in old if n not in new], 'seconds': round(time.monotonic() - start, 2)}


# ---- the pictures ----

def _captioned(panels: list, text: str) -> Image.Image:
    width = sum(p.width for p in panels) + 10 * (len(panels) - 1)
    out = Image.new('RGB', (width, max(p.height for p in panels) + 30), 'white')
    at = 0
    for p in panels:
        out.paste(p, (at, 30))
        at += p.width + 10
    ImageDraw.Draw(out).text((8, 6), text, fill=(20, 20, 20), font_size=17)
    return out


def _outlines(picture: Image.Image, ids: np.ndarray, names: list) -> list[str]:
    """Each part's outline and name in its own colour; the names that are seen."""
    d, seen = ImageDraw.Draw(picture), []
    pixels = np.asarray(picture).copy()
    for i, name in enumerate(names, 1):
        mask = ids == i
        if not mask.any():
            continue
        seen.append(name)
        pixels[mask & ~binary_erosion(mask, iterations=2)] = COLOURS[(i - 1) % len(COLOURS)]
    picture.paste(Image.fromarray(pixels))
    for i, name in enumerate(names, 1):
        if name in seen:
            y, x = np.nonzero(ids == i)
            d.text((int(x.mean()), int(y.min()) - 2), name, fill=COLOURS[(i - 1) % len(COLOURS)], font_size=15,
                   anchor='mb', stroke_width=2, stroke_fill='white')
    return seen


class Bench:
    """The open Blender of one job. folder: the scene (manifest.json, parts/); channel: where Blender is talked to and the
    pictures are written, a folder the job's own code cannot write when it is not to be trusted."""

    def __init__(self, folder, channel=None):
        self.folder = Path(folder).resolve()
        self.channel = Path(channel).resolve() if channel else self.folder / 'blender'
        self.channel.mkdir(parents=True, exist_ok=True)
        self.process = None

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    # ---- the scene ----
    def put(self, name: str, solid, material: str = 'yellow') -> None:
        manifest = _read(self.folder)
        key = digest(solid, material, root=self.folder)
        manifest['parts'][name] = _save(self.folder, name, key, solid, material, True, 'put')
        _write(self.folder / 'manifest.json', manifest)

    def drop(self, name: str) -> None:
        manifest = _read(self.folder)
        if name not in manifest['parts']:
            raise LiveError(f'no part {name!r}; there are: {", ".join(manifest["parts"]) or "none"}')
        del manifest['parts'][name]
        manifest['source'] = None
        _write(self.folder / 'manifest.json', manifest)

    # ---- the process ----
    def alive(self) -> bool:
        with open(self.channel / 'server.lock', 'a') as f:
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return True
            fcntl.flock(f, fcntl.LOCK_UN)
        return False

    def pid(self) -> int | None:
        f = self.channel / 'server.pid'
        return int(f.read_text()) if f.is_file() else None

    def _start(self) -> None:
        from render import SCENE_SCRIPT, find_blender
        command = find_blender()
        if not command:
            raise LiveError('Blender not found: run render/setup.sh, or set BLENDER or JEWELRY_BPY_PYTHON')
        command = [str(SCRIPT) if a == str(SCENE_SCRIPT) else a for a in command]
        for name in ('server.pid', 'request.json', 'reply.json'):
            (self.channel / name).unlink(missing_ok=True)
        with open(self.channel / 'blender.log', 'w') as log:
            self.process = subprocess.Popen([*command, str(self.channel)], stdin=subprocess.DEVNULL, stdout=log,
                                            stderr=subprocess.STDOUT, start_new_session=True)
        end = time.monotonic() + START_S
        while not (self.channel / 'server.pid').is_file():
            if self.process.poll() is not None or time.monotonic() > end:
                raise LiveError(f'Blender did not start: {self._last_words()}')
            time.sleep(0.02)

    def _last_words(self) -> str:
        log = self.channel / 'blender.log'
        return log.read_text(errors='replace')[-800:] if log.is_file() else '(nothing said)'

    def _ask(self, request: dict) -> dict | None:
        """Blender's reply, or None when it stopped before giving one."""
        request['id'] = uuid.uuid4().hex
        (self.channel / 'reply.json').unlink(missing_ok=True)
        _write(self.channel / 'request.json', request)
        reply, end = self.channel / 'reply.json', time.monotonic() + DRAW_S
        while True:
            if reply.is_file():
                said = json.loads(reply.read_text())
                if said.get('id') == request['id']:
                    return said
            if not self.alive():
                return None
            if time.monotonic() > end:
                os.kill(self.pid(), signal.SIGKILL)
                raise LiveError(f'no picture after {DRAW_S} s; Blender was stopped')
            time.sleep(0.02)

    def _draw(self, request: dict) -> tuple[dict, str]:
        """(reply, what happened to Blender). A Blender that died is started once more; the request holds the whole scene."""
        note = ''
        if not self.alive():
            if (self.channel / 'server.pid').is_file():
                note = 'Blender stopped since the last picture; started again and the scene built from the parts on disk.'
            self._start()
        said = self._ask(dict(request))
        if said is None:
            note = f'Blender stopped while drawing; started again. Its last words: {self._last_words()}'
            self._start()
            said = self._ask(dict(request))
            if said is None:
                raise LiveError(f'Blender stopped twice on this picture: {self._last_words()}')
        if 'error' in said:
            raise LiveError(f'Blender could not draw: {said["error"]}')
        return said, note

    def close(self) -> None:
        if self.alive():
            _write(self.channel / 'request.json', {'quit': True, 'id': 'quit'})
            end = time.monotonic() + 10
            while self.alive() and time.monotonic() < end:
                time.sleep(0.02)
            if self.alive():
                os.kill(self.pid(), signal.SIGKILL)
        if self.process:
            self.process.wait(timeout=10)
            self.process = None

    # ---- the look ----
    def look(self, photo, view: str = 'photo', matt: bool = False, box=None, size: int = SIZE) -> dict:
        """One picture: 'photo' = photo and build side by side from the photo's camera (box: that part of the photo at full
        detail), 'over' = part outlines on the photo beside the outline error, or a free view. matt: matt metal under one low
        light, so depth shows. Returns path, words, seconds, changed, and for the photo's camera regions."""
        start = time.monotonic()
        if view not in VIEWS:
            raise LiveError(f'view {view!r}: one of {", ".join(VIEWS)}')
        manifest = _read(self.folder)
        if not manifest['parts']:
            raise LiveError('there are no parts: build first')
        parts = []
        for name, e in manifest['parts'].items():
            file = (self.folder / 'parts' / Path(e['file']).name).resolve()
            material = finish.material(e['material'])
            if matt and material.get('Metallic'):
                material = material | {'Roughness': look.MATT}
            parts.append({'name': name, 'file': str(file), 'digest': f'{e["digest"]}{e["material"]}',
                          'material': material, 'smooth': bool(e['smooth'])})
        bounds = np.array([e['bounds'] for e in manifest['parts'].values()], float)
        photo = Image.open(photo) if not isinstance(photo, Image.Image) else photo
        from_camera = view in ('photo', 'over')
        cam = manifest['camera']
        if from_camera and not cam:
            raise LiveError('there is no camera: camera_of(photo) in build.py')
        if box is not None:
            if view != 'photo':
                raise LiveError('a box belongs to the photo view')
            box = [max(0, box[0]), max(0, box[1]), min(cam['width'], box[2]), min(cam['height'], box[3])]
            box = [round(v) for v in box]
            if box[0] >= box[2] or box[1] >= box[3]:
                raise LiveError(f'box is left, top, right, bottom inside the photo, {cam["width"]} x {cam["height"]}')
        shot = {'view': 'photo' if from_camera else view, 'size': size, 'samples': SAMPLES, 'box': box,
                'light': LIGHT if matt else None, 'room': look.photo_room(photo), 'out': str(self.channel / 'build.png')}
        names = list(manifest['parts'])
        shots = [shot] if view != 'over' else []
        if from_camera:
            shots.append(shot | {'ids': names, 'out': str(self.channel / 'ids.png'), 'box': None, 'size': SIZE})
        said, note = self._draw({'parts': parts, 'shots': shots, 'camera': cam,
                                 'bounds': [bounds[:, 0].min(0).tolist(), bounds[:, 1].max(0).tolist()]})
        changed = said['changed']
        out = {'changed': changed, 'note': note}
        lines = [note] if note else []
        panels = []
        if view != 'over':
            built = look.on_white(self.channel / 'build.png')
        if from_camera:
            ids = np.asarray(Image.open(self.channel / 'ids.png').convert('RGBA'))
            ids = np.where(ids[..., 3] > 127, ids[..., 0], 0)
            h, w = ids.shape
            shown = look.on_white(photo).resize((w, h), Image.LANCZOS)
            if 'A' in photo.getbands():
                mask = np.asarray(Image.fromarray(photo_mask(photo)).resize((w, h)))
                mm = 1 / (cam['focal'] / cam['dist'] * w / cam['width'])
                measured = fit_photo.regions(mask, ids > 0, mm)
                out |= {k: measured[k] for k in ('regions', 'overlap', 'covered', 'inside')}
                lines.append(f'covered {100 * out["covered"]:.0f} % of the photo, inside it {100 * out["inside"]:.0f} % of '
                             f'the build (the checker refuses under {100 * fit_photo.MIN_COVERED:.0f} and '
                             f'{100 * fit_photo.MIN_INSIDE:.0f}, measured on the finished casting)')
                lines.append(f'outline against the photo, mm (98th percentile), overlap {out["overlap"]}, '
                             f'worst {measured["worst"]}:')
                lines += [f'  {name}: wider {v["wider_mm"]}, narrower {v["narrower_mm"]}'
                          for name, v in out['regions'].items() if max(v.values()) > 0]
            else:
                lines.append('outline error not measured: the photo is not cut out (bench.cutout)')
        if view == 'over':
            faded = Image.blend(shown, Image.new('RGB', shown.size, 'white'), 0.35)
            out['outlined'] = _outlines(faded, ids, names)
            panels = [faded]
            if 'A' in photo.getbands():
                diff = np.full((h, w, 3), 255, np.uint8)
                a, b = mask, ids > 0
                diff[a & b], diff[a & ~b], diff[b & ~a] = (205, 205, 205), (230, 40, 40), (40, 80, 230)
                panels.append(Image.fromarray(diff))
        elif view == 'photo':
            if box:
                scale = photo.width / cam['width']
                crop = look.on_white(photo).crop(tuple(round(v * scale) for v in box))
                shown = crop.resize((built.width, built.height), Image.LANCZOS)
            else:
                shown = shown.resize(built.size, Image.LANCZOS)
            panels = [shown, built]
        else:
            panels = [built]
        out['seconds'] = round(time.monotonic() - start, 1)
        said_changed = ', '.join(changed) or 'nothing'
        title = f'{view}{" matt, low light" if matt else ""}{f" box {box}" if box else ""} | {out["seconds"]} s | changed: {said_changed}'
        path = self.channel / f'look-{view}{"-matt" if matt else ""}{"-box" if box else ""}.png'
        _captioned(panels, title).save(path)
        out['path'] = str(path)
        out['rss_mb'], out['peak_mb'] = said['rss_mb'], said['peak_mb']
        out['words'] = '\n'.join([title, *lines, f'Blender {said["rss_mb"]} MB, peak {said["peak_mb"]} MB'])
        return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog='bench.live', description=__doc__.splitlines()[0])
    ap.add_argument('do', choices=('look', 'build', 'drop', 'stop'))
    ap.add_argument('arguments', nargs='*', help='look, build: build.py photo; drop: part name')
    ap.add_argument('--folder', default='live')
    ap.add_argument('--view', default='photo', choices=VIEWS)
    ap.add_argument('--matt', action='store_true')
    ap.add_argument('--box', type=int, nargs=4)
    ap.add_argument('--size', type=int, default=SIZE)
    a = ap.parse_args(argv)
    need = {'look': 2, 'build': 2, 'drop': 1, 'stop': 0}[a.do]
    if len(a.arguments) != need:
        ap.error(f'{a.do} takes {need} arguments')
    try:
        if a.do == 'build':
            print(json.dumps(build(*a.arguments, a.folder)))
            return 0
        bench = Bench(a.folder)
        if a.do == 'stop':
            bench.close()
        elif a.do == 'drop':
            bench.drop(a.arguments[0])
        else:
            made = build(*a.arguments, a.folder)
            shot = bench.look(a.arguments[1], a.view, a.matt, a.box, a.size)
            print(f'parts computed in {made["seconds"]} s\n{shot["words"]}\n{shot["path"]}')
    except (LiveError, ValueError) as e:
        print(e, file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    from bench import live      # under -m this file is __main__: build.py's `from bench.live import kept` is this other one
    sys.exit(live.main())
