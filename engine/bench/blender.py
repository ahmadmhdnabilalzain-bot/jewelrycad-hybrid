"""Blender's modelling tools on a solid: trimesh (or manifold3d) in mm in, one closed trimesh in mm out.

    leaf = blender.thicken(sheet, 0.8)                             # a surface of yours becomes a wall
    leaf = blender.bend(leaf, 70, along='x', toward='z')           # curl it
    vein = blender.drape(vein, leaf, sink_mm=0.1)                  # lay a part on a curved surface
    cord = blender.sweep(path, section, scale=taper, twist_deg=turn)
    skin = blender.remesh([head, neck], voxel_mm=0.1, smooth_iterations=3)      # organic blend

Blender runs as a program of its own (render/blender_ops.py; bpy is GPL and is never imported here). Every call checks
its input, is stopped after `timeout_s`, and raises BlenderError with words when it cannot give a closed solid; the
same call gives the same bytes. Page: agent/skills/blender.md.
"""
from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh
from PIL import Image

WORKER = Path(__file__).resolve().parents[2] / 'render' / 'blender_ops.py'
TIMEOUT_S = 180
EDGE_MM = 0.3                    # a part is cut this fine before it is deformed: a long flat triangle cannot bend
MAX_TRIANGLES = 3_000_000
MAX_VOXELS = 60_000_000
AXES = {'x': (1.0, 0.0, 0.0), 'y': (0.0, 1.0, 0.0), 'z': (0.0, 0.0, 1.0)}


class BlenderError(Exception):
    """What could not be done and why, in words the agent can act on."""


# ---- checks ----

def _number(name: str, value, low: float, high: float) -> float:
    try:
        value = float(value)
    except (TypeError, ValueError):
        raise BlenderError(f'{name}: a number, not {value!r}') from None
    if not np.isfinite(value):
        raise BlenderError(f'{name} is not finite')
    if not low <= value <= high:
        raise BlenderError(f'{name} is {value}: it must be from {low} to {high}')
    return value


def _array(name: str, value, columns: int, least: int) -> np.ndarray:
    a = np.asarray(value, float)
    if a.ndim != 2 or a.shape[1] != columns or len(a) < least:
        raise BlenderError(f'{name}: at least {least} points of {columns} numbers (mm), got shape {a.shape}')
    if not np.isfinite(a).all():
        raise BlenderError(f'{name} is not finite')
    return a


def _manifold(v, f) -> m3d.Manifold:
    s = m3d.Manifold(m3d.Mesh64(np.array(v, np.float64), np.array(f, np.uint64)))       # copies: theirs may be read-only
    if s.status() != m3d.Error.NoError or s.is_empty() or s.volume() <= 0:
        raise BlenderError(f'not a closed solid ({s.status().name}, volume {s.volume():.4g} mm3)')
    return s


def _solid(part) -> m3d.Manifold:
    """The part as manifold3d holds it, if it is one closed solid."""
    if isinstance(part, m3d.Manifold):
        if part.status() != m3d.Error.NoError or part.is_empty():
            raise BlenderError(f'not a closed solid ({part.status().name})')
        return part
    if not isinstance(part, trimesh.Trimesh):
        raise BlenderError(f'{type(part).__name__} is not a trimesh or manifold3d solid')
    if not len(part.faces) or not np.isfinite(part.vertices).all():
        raise BlenderError('not a closed solid: no triangles, or vertices that are not finite')
    if not part.is_watertight:
        part = trimesh.Trimesh(part.vertices, part.faces)            # an STL's loose corners are welded
    return _manifold(part.vertices, part.faces)


def _arrays(solid: m3d.Manifold, edge: float | None = None) -> tuple[np.ndarray, np.ndarray]:
    if edge is not None:
        if 4 * solid.surface_area() / edge**2 > MAX_TRIANGLES:
            raise BlenderError(f'edge_mm {edge} cuts this part into over {MAX_TRIANGLES} triangles; make it larger')
        solid = solid.refine_to_length(edge)
    mesh = solid.to_mesh64()
    return np.asarray(mesh.vert_properties, np.float64)[:, :3], np.asarray(mesh.tri_verts, np.int64)


def _run(op: str, meshes, timeout_s: float, arrays: dict | None = None, **job) -> trimesh.Trimesh:
    """One operation in Blender's process; its result, checked."""
    from render import SCENE_SCRIPT, find_blender
    command = find_blender()
    if not command:
        raise BlenderError('Blender not found: run render/setup.sh, or set BLENDER or JEWELRY_BPY_PYTHON')
    command = [str(WORKER) if a == str(SCENE_SCRIPT) else a for a in command]
    data = dict(arrays or {})
    for i, (v, f) in enumerate(meshes):
        data |= {f'v{i}': v, f'f{i}': f}
    with tempfile.TemporaryDirectory() as tmp:
        source, target = Path(tmp) / 'job.npz', Path(tmp) / 'out.npz'
        np.savez(source, job=json.dumps(job | {'op': op}), **data)
        try:
            r = subprocess.run([*command, str(source), str(target)], capture_output=True, text=True, errors='replace',
                               timeout=timeout_s, check=False)
        except subprocess.TimeoutExpired:
            raise BlenderError(f'{op}: stopped at its time limit of {timeout_s} s') from None
        if r.returncode or not target.is_file():
            said = [x.removeprefix('BLENDER_OPS: ') for x in r.stdout.splitlines() if x.startswith('BLENDER_OPS: ')]
            raise BlenderError(f'{op}: {said[-1] if said else (r.stderr or r.stdout)[-800:]}')
        with np.load(target) as z:
            v, f = z['v'], z['f']
    try:
        _manifold(v, f)
    except BlenderError as e:
        raise BlenderError(f'{op}: the result is {e}') from None
    return trimesh.Trimesh(v, f, process=False)


# ---- bend, twist, taper, lattice, curve ----

def _frame(along: str, toward: str) -> list:
    for name, axis in (('along', along), ('toward', toward)):
        if axis not in AXES:
            raise BlenderError(f"{name}: 'x', 'y' or 'z', not {axis!r}")
    if along == toward:
        raise BlenderError('along and toward must differ')
    a, t = np.array(AXES[along]), np.array(AXES[toward])
    return [a.tolist(), t.tolist(), np.cross(a, t).tolist()]


def _deform(method, part, amount, frame, edge_mm, timeout_s):
    edge = _number('edge_mm', edge_mm, 0.02, 5)
    return _run('deform', [_arrays(_solid(part), edge)], timeout_s, method=method, amount=amount, frame=frame)


def bend(part, angle_deg, along: str = 'x', toward: str = 'z', edge_mm: float = EDGE_MM, timeout_s: float = TIMEOUT_S):
    """Curl the part's length: the axis `along` turns through angle_deg, both ends towards +`toward` (negative: away),
    about the part's middle."""
    return _deform('BEND', part, _number('angle_deg', angle_deg, -360, 360), _frame(along, toward), edge_mm, timeout_s)


def twist(part, angle_deg, along: str = 'x', edge_mm: float = EDGE_MM, timeout_s: float = TIMEOUT_S):
    """Turn one end against the other by angle_deg about the line `along` through the part's middle."""
    frame = _frame(along, 'z' if along != 'z' else 'x')
    return _deform('TWIST', part, _number('angle_deg', angle_deg, -1440, 1440), frame, edge_mm, timeout_s)


def taper(part, factor, along: str = 'x', edge_mm: float = EDGE_MM, timeout_s: float = TIMEOUT_S):
    """Widen one end along `along` and narrow the other: 0 is none, 1 a strong taper; the sign says which end."""
    frame = _frame(along, 'z' if along != 'z' else 'x')
    return _deform('TAPER', part, _number('factor', factor, -1.8, 1.8), frame, edge_mm, timeout_s)


def lattice(part, divisions, moves: dict, edge_mm: float = EDGE_MM, timeout_s: float = TIMEOUT_S):
    """Free-form deformation: a cage of divisions=(nx, ny, nz) points on the part's box; moves {(i, j, k): (dx, dy, dz)}
    in mm shifts points, and the part follows smoothly (i, j, k from the low corner)."""
    n = [int(k) for k in divisions]
    if len(n) != 3 or min(n) < 2 or max(n) > 16:
        raise BlenderError(f'divisions: three counts from 2 to 16, not {divisions}')
    rows = []
    for at, by in moves.items():
        if len(at) != 3 or not all(0 <= i < k for i, k in zip(at, n)):
            raise BlenderError(f'{at} is not a point of the lattice {tuple(n)}')
        rows.append([*map(int, at), *_array('moves', [by], 3, 1)[0].tolist()])
    edge = _number('edge_mm', edge_mm, 0.02, 5)
    return _run('lattice', [_arrays(_solid(part), edge)], timeout_s, divisions=n, moves=rows)


def along_curve(part, path, edge_mm: float = EDGE_MM, timeout_s: float = TIMEOUT_S):
    """Wrap a straight part round a path: model it along +x (its line y = z = 0 lands on the path, +z stays up); its
    low x end goes to the path's first point."""
    path = _array('path', path, 3, 2)
    solid = _solid(part)
    box = solid.bounding_box()
    long, length = box[3] - box[0], float(np.linalg.norm(np.diff(path, axis=0), axis=1).sum())
    if long > length + 1e-6:
        raise BlenderError(f'the part ({long:.2f} mm along x) is longer than the path ({length:.2f} mm)')
    edge = _number('edge_mm', edge_mm, 0.02, 5)
    return _run('along_curve', [_arrays(solid, edge)], timeout_s, arrays={'path': path})


# ---- sweep ----

def sweep(path, section, scale=1.0, twist_deg=0.0, steps: int = 12, timeout_s: float = TIMEOUT_S):
    """A closed `section` [(across, up) mm] carried along a smooth curve through `path` [(x, y, z) mm], capped at both
    ends. scale and twist_deg: one number, or one per point of the path; `up` stays towards +z (a path straight up has
    no up: lay it flat and turn the result)."""
    path = _array('path', path, 3, 2)
    section = _array('section', section, 2, 3)
    per = {}
    for name, value, low, high in (('scale', scale, 0.02, 50), ('twist_deg', twist_deg, -1440, 1440)):
        a = np.asarray(value, float)
        a = np.full(len(path), float(a)) if a.ndim == 0 else a
        if a.shape != (len(path),) or not np.isfinite(a).all() or a.min() < low or a.max() > high:
            raise BlenderError(f'{name}: one number or one per point of the path ({len(path)}), from {low} to {high}')
        per[name] = a
    if (np.linalg.norm(np.diff(path, axis=0), axis=1) < 1e-4).any():
        raise BlenderError('path: two points in the same place')
    steps = int(_number('steps', steps, 1, 64))
    return _run('sweep', [], timeout_s, steps=steps,
                arrays={'path': path, 'section': section, 'scale': per['scale'], 'twist': per['twist_deg']})


# ---- surface ----

def _picture(picture) -> np.ndarray:
    if isinstance(picture, (str, Path)):
        try:
            with Image.open(picture) as im:
                picture = np.asarray(im.convert('L'), float) / 255
        except (OSError, Image.DecompressionBombError) as e:
            raise BlenderError(f'picture {picture}: {e}') from None
    a = np.asarray(picture, float)
    if a.ndim != 2 or min(a.shape) < 2 or max(a.shape) > 4096 or not np.isfinite(a).all() or a.min() < 0 or a.max() > 1:
        raise BlenderError(f'picture: a grey picture file, or a 2-D array from 0 to 1 up to 4096 wide; got {a.shape}')
    return a


def displace(part, picture, box, depth_mm, edge_mm: float = 0.15, timeout_s: float = TIMEOUT_S):
    """Raise the faces that look up (+z) by depth_mm × the grey of `picture` (white = full, black = none; negative depth
    cuts in). box = (x0, y0, x1, y1) mm where the picture lies, its top towards +y. Only inside the box."""
    a = _picture(picture)
    b = np.asarray(box, float)
    if b.shape != (4,) or not np.isfinite(b).all() or b[0] >= b[2] or b[1] >= b[3]:
        raise BlenderError(f'box: (x0, y0, x1, y1) with x0 < x1 and y0 < y1, not {box}')
    depth = _number('depth_mm', depth_mm, -5, 5)
    edge = _number('edge_mm', edge_mm, 0.02, 2)
    return _run('displace', [_arrays(_solid(part), edge)], timeout_s, arrays={'picture': a}, box=b.tolist(), depth=depth)


def drape(part, target, sink_mm: float = 0.1, edge_mm: float = 0.2, timeout_s: float = TIMEOUT_S):
    """Lay a part on a curved surface, seen from +z: every point keeps its height over the part's lowest one, now counted
    from the target's skin, `sink_mm` into it (so the two unite). The part must lie wholly over the target."""
    sink = _number('sink_mm', sink_mm, -5, 5)
    edge = _number('edge_mm', edge_mm, 0.02, 2)
    return _run('drape', [_arrays(_solid(part), edge), _arrays(_solid(target))], timeout_s, sink=sink)


def smooth(part, strength: float = 0.5, iterations: int = 5, keep_edges_deg: float | None = None,
           timeout_s: float = TIMEOUT_S):
    """Laplacian smoothing that keeps the volume. strength 0.1 to 2; keep_edges_deg: edges turning more than this stay
    exactly (CAD edges, seats)."""
    keep = None if keep_edges_deg is None else _number('keep_edges_deg', keep_edges_deg, 1, 179)
    return _run('smooth', [_arrays(_solid(part))], timeout_s, strength=_number('strength', strength, 0.01, 4),
                iterations=int(_number('iterations', iterations, 1, 200)), keep_deg=keep)


def _voxels(extents, voxel: float) -> None:
    n = float(np.prod(np.asarray(extents) / voxel + 4))
    if n > MAX_VOXELS:
        raise BlenderError(f'voxel {voxel} mm makes {n:.2g} cells (limit {MAX_VOXELS:.2g}); use a larger voxel')


def remesh(parts, voxel_mm: float = 0.1, smooth_iterations: int = 0, timeout_s: float = TIMEOUT_S):
    """One even skin round one part or a list of overlapping parts (their union), in cells of voxel_mm; with
    smooth_iterations the joints melt into each other. Detail and edges under 2 to 3 cells are lost."""
    parts = parts if isinstance(parts, (list, tuple)) else [parts]
    if not parts:
        raise BlenderError('parts: at least one')
    voxel = _number('voxel_mm', voxel_mm, 0.02, 2)
    solids = [_solid(p) for p in parts]
    whole = solids[0]
    for s in solids[1:]:
        whole += s
    box = whole.bounding_box()
    _voxels(np.subtract(box[3:], box[:3]), voxel)
    return _run('remesh', [_arrays(whole)], timeout_s, voxel=voxel,
                smooth=int(_number('smooth_iterations', smooth_iterations, 0, 200)))


def thicken(surface, thickness_mm, timeout_s: float = TIMEOUT_S):
    """An open surface (trimesh: a petal, leaf or fold as a grid) becomes a wall of thickness_mm, half on each side."""
    if not isinstance(surface, trimesh.Trimesh) or not len(surface.faces) or not np.isfinite(surface.vertices).all():
        raise BlenderError('surface: a trimesh with triangles and finite vertices')
    if surface.is_watertight:
        raise BlenderError('the surface is closed already; thicken takes an open one')
    wall = _number('thickness_mm', thickness_mm, 0.1, 10)
    mesh = trimesh.Trimesh(surface.vertices, surface.faces)
    return _run('thicken', [(np.asarray(mesh.vertices, float), np.asarray(mesh.faces, np.int64))], timeout_s,
                thickness=wall)


def bevel(part, width_mm, segments: int = 3, angle_deg: float = 30.0, timeout_s: float = TIMEOUT_S):
    """Round (segments ≥ 2) or chamfer (1) every edge that turns more than angle_deg, width_mm into each face."""
    return _run('bevel', [_arrays(_solid(part))], timeout_s, width=_number('width_mm', width_mm, 0.01, 5),
                segments=int(_number('segments', segments, 1, 16)), angle=_number('angle_deg', angle_deg, 1, 179))


def cloth(over, size_mm, thickness_mm, centre=None, frames: int = 40, voxel_mm: float = 0.12,
          spacing_mm: float | None = None, stiffness: float = 0.5, timeout_s: float = TIMEOUT_S):
    """Folds: a cloth of size_mm (w, h), let fall from just above `over` (centred on it, or at `centre` (x, y)), then
    thickness_mm thick as one solid. Returns the cloth alone. More `frames` hang further; more `stiffness` folds wider."""
    w, h = (_number('size_mm', s, 1, 200) for s in size_mm)
    wall = _number('thickness_mm', thickness_mm, 0.3, 3)
    voxel = _number('voxel_mm', voxel_mm, 0.05, 1)
    spacing = max(w, h) / 60 if spacing_mm is None else _number('spacing_mm', spacing_mm, 0.1, 10)
    solid = _solid(over)
    box = solid.bounding_box()
    centre = [(box[0] + box[3]) / 2, (box[1] + box[4]) / 2] if centre is None else _array('centre', [centre], 2, 1)[0].tolist()
    _voxels((w, h, max(w, h)), voxel)
    return _run('cloth', [_arrays(solid)], timeout_s, size=[w, h], centre=centre, thickness=wall, voxel=voxel,
                spacing=spacing, frames=int(_number('frames', frames, 2, 250)),
                stiffness=_number('stiffness', stiffness, 0.01, 50))
