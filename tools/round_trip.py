"""The round trip: a picture is drawn from a designer's STL, the agent makes an STL from that picture alone, the two are
compared.

    uv run python tools/round_trip.py picture DESIGNER.stl OUT --keys KEYS --kind ring   # OUT/picture.png is all a builder gets
    cd engine && uv run python -m jeweller ... --out JOB --hide NAME      # the builder, from picture.png alone
    uv run python tools/round_trip.py compare JOB/.../OURS.stl --job JOB --keys KEYS --out SHEETS [--of NAME]

The builder must run with --hide: without it the agent can read about the reserved designer files. `compare` refuses a
build whose run record (JOB/result.json) does not show it.

OUT, KEYS and SHEETS stay outside the repository. KEYS holds the true camera, the file's unit, the measurements and
which side of the blind sheet is which.

The two files are laid on each other in 3D, on their surfaces, from many starting turns, at true size: moved and turned,
never scaled and never mirrored. A size error and a mirrored piece are reported as faults. Distances are from points
spread over one surface to the other surface itself (not to points on it); "seen" is what the picture's camera sees of
the designer's file. A casting strut is found only while it is a loose rod; one joined into the metal is not.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image
from scipy.optimize import minimize
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'engine')]

import castability
import finish_metrics
import head_to_head as H
import preprocess
from bench import look
from bench.camera import Camera
from head_to_head import outside

DRAWN_FACES = 500_000           # a finer file is drawn from a reduced copy: Blender passes its 10 minutes at 3000 px
SAMPLES = 20000                 # points per surface for the distances
BANDS = (0.1, 0.2, 0.3)         # mm
SEEN_CELL, SEEN_DEPTH = 0.08, 0.25
PATCH_MM = 2.0                  # the pass mark's patch: its side
PATCH_LIMIT = 0.25              # mm, the pass mark's worst patch
LOCAL_DEPTH, LOCAL_AREA = 0.12, 0.15    # mm, mm2: the largest patch of the seen side that may lie that far off
DENSE, LOCAL_POINTS = 2_000_000, 200_000
FINE_DEPTH, FINE_AREA = 0.07, 0.05      # line 9: the same, finer; measured to the other surface, not to its samples
FINE_SKIN = 0.05                        # mm: an even skin this thick is the same piece to line 9
KINDS = {'ring': 'finger size: inner diameter', 'bangle': 'inner width across', 'bracelet': 'worn length',
         'station': 'largest outer width of a station', 'pendant': 'largest outer width'}
KEEP, CAP = 0.97, 1.0           # a step ignores the worst 3 %; in the score no miss counts for more than CAP mm


def solid_of(mesh: trimesh.Trimesh) -> tuple[trimesh.Trimesh, list[str]]:
    """Overlapping closed bodies joined, so no buried face counts as surface; where that cannot be done, said."""
    shells = mesh.split(only_watertight=False)
    if len(shells) == 1:
        return mesh, []
    if all(s.is_volume for s in shells):
        return trimesh.boolean.union(list(shells), engine='manifold'), []
    return mesh, ['bodies not joined (not all closed): buried faces counted']


def rods(mesh: trimesh.Trimesh) -> list[float]:
    """Loose thin bodies, the shape of a casting strut or runner: their lengths, mm."""
    out = []
    for shell in mesh.split(only_watertight=False)[:200]:
        if len(shell.faces) >= 12:
            long, mid, _ = sorted(np.ptp(shell.vertices @ np.linalg.svd(shell.vertices - shell.vertices.mean(0),
                                                                          full_matrices=False)[2].T, axis=0), reverse=True)
            if long > 4 * mid and mid < 2.0:
                out.append(round(float(long), 2))
    return out


def _bore(mesh: trimesh.Trimesh) -> tuple[np.ndarray, float]:
    """The surface laid flat along the axis it spreads least, about the centre of the widest circle that stays empty
    (a head or a leaf must not pull it off the bore), and that circle's radius."""
    p = _points(mesh, 100_000, 6)[0]
    flat = (p - p.mean(0)) @ np.linalg.svd(p - p.mean(0), full_matrices=False)[2][:2].T
    empty = minimize(lambda c: -np.percentile(np.linalg.norm(flat - c, axis=1), 0.2), np.zeros(2), method='Nelder-Mead')
    return flat - empty.x, float(-empty.fun)


def finger_mm(mesh: trimesh.Trimesh) -> float:
    """A ring's inner diameter."""
    return 2 * _bore(mesh)[1]


def number_mm(mesh: trimesh.Trimesh, kind: str) -> float:
    """The one length the builder is told: ring, inner diameter; bangle, inner width across; station, the longest
    extent of the largest body; bracelet and pendant, the longest extent of the whole."""
    if kind not in KINDS:
        raise ValueError(f'kind {kind!r}: one of {", ".join(KINDS)}')
    if kind == 'ring':
        return finger_mm(mesh)
    if kind == 'bangle':
        flat = _bore(mesh)[0]
        angle = ((np.arctan2(flat[:, 1], flat[:, 0]) + np.pi) / (2 * np.pi) * 180).astype(int) % 180
        inner = np.full(180, np.inf)
        np.minimum.at(inner, angle, np.linalg.norm(flat, axis=1))
        across = inner[:90] + inner[90:]                                # a gap in an open cuff leaves its pair out
        return float(across[np.isfinite(across)].max())
    if kind == 'station':
        mesh = max(mesh.split(only_watertight=False), key=lambda m: m.area)
    ways = np.random.default_rng(0).normal(size=(2000, 3))
    ways /= np.linalg.norm(ways, axis=1)[:, None]
    hull = mesh.convex_hull.vertices
    return float(np.ptp(hull @ ways.T, axis=0).max())


# ---------------------------------------------------------------- the picture

def drawable(mesh: trimesh.Trimesh) -> trimesh.Trimesh:
    """For pictures only; every number is read from the full file."""
    return mesh.simplify_quadric_decimation(face_count=DRAWN_FACES) if len(mesh.faces) > DRAWN_FACES else mesh


def camera_at(mesh: trimesh.Trimesh, towards, size: int) -> Camera:
    """A camera looking from `towards`, the piece filling 85 % of a square frame."""
    towards = np.asarray(towards, float) / np.linalg.norm(towards)
    upright = (0, 0, 1) if abs(towards[2]) < 0.9 else (0, 1, 0)
    right = np.cross(upright, towards)
    right /= np.linalg.norm(right)
    rot = np.stack([right, np.cross(towards, right), towards])
    at = mesh.vertices @ rot.T
    dist = float(at[:, 2].max() + 20 * np.ptp(at, axis=0).max())
    unit = Camera(rot, dist, dist, 0, 0, size, size).project(mesh.vertices)[0]          # about 1 px a mm
    focal = dist * 0.85 * size / float(np.ptp(unit, axis=0).max())
    middle = (unit.max(0) + unit.min(0)) / 2 * focal / dist
    return Camera(rot, dist, focal, size / 2 - middle[0], size / 2 - middle[1], size, size)


def best_view(mesh: trimesh.Trimesh) -> np.ndarray:
    """Of the 20 angled directions (never dead along one axis: a ring seen down its finger hole hides its design), the
    one that shows the most edges."""
    small = mesh.simplify_quadric_decimation(face_count=8000) if len(mesh.faces) > 8000 else mesh

    def shown(towards) -> float:
        cam = camera_at(small, towards, 300)
        return float(H._edges(H.shade(cam, small, 300))[look.silhouette(cam, small, 300)].sum())

    ways = [np.array((x, y, z), float) for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1) if sum(map(abs, (x, y, z))) > 1]
    return max(ways, key=shown)


def picture(stl, out, keys, size: int = 3000, samples: int = 16, kind: str = 'ring',
            number: float | None = None) -> dict:
    stl, out, keys = Path(stl).resolve(), outside(out), outside(keys)
    if keys.is_relative_to(out):
        raise ValueError('the key folder is inside the picture folder: the builder would see it')
    if stl.stem.lower() in str(out).lower():
        raise ValueError(f'the picture folder carries the name of the design ({stl.stem}): the builder would read it')
    out.mkdir(parents=True, exist_ok=True)
    keys.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    unit = H.file_unit(stl)
    mesh = H.load_mm(stl, unit)
    told = round(number if number is not None else number_mm(mesh, kind), 1)
    towards = best_view(mesh)
    cam = camera_at(mesh, towards, size)
    with tempfile.TemporaryDirectory() as tmp:
        made = look.render(drawable(mesh), [], cam, Path(tmp), 'yellow', views=('photo',), size=size, samples=samples)
        preprocess.open_photo(made['photo']).save(out / 'picture.png')
    record = {'name': stl.stem, 'original': str(stl), 'picture': str(out / 'picture.png'), 'unit_scale': unit,
              'camera': cam.to_dict(), 'towards': towards.tolist(), 'size_mm': np.ptp(mesh.bounds, 0).round(2).tolist(),
              'loose_rods_mm': rods(mesh),
              'kind': kind, 'number_mm': told, 'number_by_hand': number is not None,
              'tell_the_builder': f'{KINDS[kind]} {told} mm'}
    record['picture_minutes'] = round((time.monotonic() - started) / 60, 2)
    (keys / f'{stl.stem}.picture.json').write_text(json.dumps(record, indent=1), encoding='utf-8')
    return record


# ---------------------------------------------------------------- the comparison

def _points(mesh, n: int, seed: int = 0):
    p, face = trimesh.sample.sample_surface(mesh, n, seed=seed)
    return np.asarray(p), mesh.face_normals[face]


def _step(p, q, n, turn: bool = True) -> np.ndarray:
    """One point-to-plane step: the small turn and move (or the move alone) that bring p onto the planes (q, n)."""
    a = np.hstack([np.cross(p, n) * turn, n])
    x = np.linalg.lstsq(a, np.einsum('ij,ij->i', q - p, n), rcond=1e-6)[0]
    m = np.eye(4)
    m[:3, :3], m[:3, 3] = Rotation.from_rotvec(x[:3]).as_matrix(), x[3:]
    return m


def _move(m, p):
    return p @ m[:3, :3].T + m[:3, 3]


def align(ours: trimesh.Trimesh, original: trimesh.Trimesh) -> tuple[float, np.ndarray, bool]:
    """(mean miss mm, the rigid move of ours onto the original, whether another turn fits as well). Never scales the
    piece it moves and never mirrors. The turn is chosen on a copy sized like the original: a ring a few percent too
    big misses everywhere by more than its pattern is deep, and then the pattern no longer says which way round it is."""
    q, n = _points(original, 60000, 1)
    p = _points(ours, 3000, 2)[0]
    middle, about = p.mean(0), q.mean(0)
    size = float(np.sqrt(((q - about) ** 2).sum(1).mean() / ((p - middle) ** 2).sum(1).mean()))
    sized = (p - middle) * size + middle
    tree = cKDTree(q)

    def score(moved) -> float:
        d, i = tree.query(moved)
        miss = np.abs(np.einsum('ij,ij->i', moved - q[i], n[i]))
        return float(np.minimum(np.maximum(miss, d - 0.2), CAP).mean())    # d - 0.2: a plane reaches past its patch

    def icp(m, points, rounds):
        for _ in range(rounds):
            moved = _move(m, points)
            d, i = tree.query(moved)
            keep = d <= np.quantile(d, KEEP)                        # a missing or an extra part must not drag the rest
            m = _step(moved[keep], q[i[keep]], n[i[keep]]) @ m
        return score(_move(m, points)), m

    def best(starts) -> list:
        return sorted((icp(m, sized, 40) for _, m in sorted(starts, key=lambda s: s[0])[:8]), key=lambda f: f[0])

    starts = []
    for turn in [*Rotation.create_group('O'), *Rotation.random(24, random_state=0)]:
        m = np.eye(4)
        m[:3, :3] = turn.as_matrix()
        m[:3, 3] = about - m[:3, :3] @ middle
        starts.append(icp(m, sized[::3], 15))
    found = best(starts)
    round_about = []                       # every 5 degrees round each of the original's own axes, and end for end
    axes = np.linalg.svd(q - about, full_matrices=False)[2]
    for axis in axes:
        for end in (0, 180):
            for deg in range(0, 360, 5):
                turn = (Rotation.from_rotvec(axis * math.radians(deg))
                        * Rotation.from_rotvec(axes[(axis @ axes[0] > 0.9) * 1] * math.radians(end))).as_matrix()
                m = np.eye(4)
                m[:3, :3], m[:3, 3] = turn, about - turn @ about
                m = m @ found[0][1]
                round_about.append((score(_move(m, sized[::3])), m))
    found = sorted(found + best(round_about), key=lambda f: f[0])
    miss, m = found[0]
    unsure = any(f[0] < 1.15 * miss + 0.002 and
                 Rotation.from_matrix(f[1][:3, :3] @ m[:3, :3].T).magnitude() > math.radians(10) for f in found[1:])
    # sizing about the middle leaves the move itself unchanged, so m holds for the true-size piece as well
    same_size = abs(size - 1) < 0.01
    for _ in range(3):                                              # the last steps on the surface itself
        moved = _move(m, p[:1500])
        near, d, face = trimesh.proximity.closest_point(original, moved)
        keep = d <= np.quantile(d, KEEP)
        m = _step(moved[keep], near[keep], original.face_normals[face[keep]], turn=same_size) @ m
    return miss, m, unsure                 # the miss of the sized copy: it says how well the pattern lies


def distances(points, mesh) -> np.ndarray:
    return np.concatenate([trimesh.proximity.closest_point(mesh, points[i:i + 2000])[1] for i in range(0, len(points), 2000)])


def spread(d: np.ndarray) -> dict:
    if not len(d):
        return {'median': None, '95%': None, 'max': None} | {f'within_{b}': None for b in BANDS}
    return {'median': round(float(np.median(d)), 4), '95%': round(float(np.percentile(d, 95)), 4),
            'max': round(float(d.max()), 4)} | {f'within_{b}': round(float((d <= b).mean()), 4) for b in BANDS}


def seen_from(mesh, points, normals, towards) -> np.ndarray:
    """Which surface points a camera far off along `towards` sees: facing it, and nothing of the piece in front."""
    towards = np.asarray(towards, float) / np.linalg.norm(towards)
    frame = np.linalg.svd(towards[None])[2]                          # first row along towards, two across
    frame[0] = towards
    cloud = _points(mesh, 1_500_000, 3)[0] @ frame.T
    at = points @ frame.T
    low = cloud[:, 1:].min(0) - SEEN_CELL
    cells = ((cloud[:, 1:] - low) / SEEN_CELL).astype(int)
    front = np.full(cells.max(0) + 2, -np.inf)
    np.maximum.at(front, (cells[:, 0], cells[:, 1]), cloud[:, 0])
    mine = np.clip(((at[:, 1:] - low) / SEEN_CELL).astype(int), 0, np.array(front.shape) - 1)
    return (normals @ towards > 0) & (at[:, 0] >= front[mine[:, 0], mine[:, 1]] - SEEN_DEPTH)


def worst_patch(points, d) -> float | None:
    """The highest median distance over any patch of PATCH_MM a side with 10 or more samples."""
    if not len(points):
        return None
    near = cKDTree(points).query_ball_point(points, PATCH_MM / 2, p=np.inf)
    medians = [float(np.median(d[n])) for n in near if len(n) >= 10]
    return round(max(medians), 4) if medians else None


def _unsized(ours: trimesh.Trimesh, original: trimesh.Trimesh, skin: float = 0.0) -> trimesh.Trimesh:
    """Ours with its overall size fitted to the original (size is line 1's business, and must not read as a fault of
    shape everywhere). Beyond the 3 % line 1 allows, it stays as it is. With `skin`, an even skin of up to that many mm
    is fitted and taken out too: left to the scale, it would double on every inner face."""
    q, n = _points(original, 100_000, 7)
    tree, middle = cKDTree(q), original.bounds.mean(0)
    out, off = ours.copy(), 0.0
    for _ in range(4):
        p = _points(out, 20_000, 8)[0]
        d, i = tree.query(p)
        keep = d <= np.quantile(d, 0.8)
        a = np.hstack([np.einsum('ij,ij->i', p - middle, n[i])[:, None], n[i], np.full((len(p), 1), float(skin > 0))])[keep]
        grow, *move, grown = np.linalg.lstsq(a, np.einsum('ij,ij->i', q[i] - p, n[i])[keep], rcond=1e-6)[0]
        grown = float(np.clip(off + grown, -skin, skin)) - off
        off += grown
        out.vertices = (out.vertices - middle) * (1 + grow) + middle + move + grown * out.vertex_normals
    return out if abs(np.linalg.norm(out.extents) / np.linalg.norm(ours.extents) - 1) <= 0.03 else ours


def _clusters(points, area_each: float) -> list[np.ndarray]:
    """The points parted into connected patches, the largest first."""
    pairs = cKDTree(points).query_pairs(2.5 * math.sqrt(area_each), output_type='ndarray')
    graph = coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(len(points), len(points)))
    label = connected_components(graph, directed=False)[1]
    return [label == k for k in np.argsort(-np.bincount(label))]


def local_miss(ours: trimesh.Trimesh, original: trimesh.Trimesh, towards) -> dict:
    """Lines 8 and 9: connected patches of the seen side, on either surface, lying off the other (an average hides a
    lost claw; this does not). `ours` is already laid on. Line 8: more than LOCAL_DEPTH off, the largest patch, and
    every one over LOCAL_AREA with whether it is off across the picture or along the line of sight. Line 9 ('fine'):
    more than FINE_DEPTH off, which finds a lost fine line or a softened edge."""
    towards = np.asarray(towards, float) / np.linalg.norm(towards)
    none = {'area_mm2': 0.0, 'depth_mm': 0.0, 'at': None, 'on': None}
    patches = []

    def cloud(mesh):
        points, normals = _points(mesh, DENSE, 10)
        return cKDTree(points), points, normals

    of_original = cloud(original)

    def largest(skin: float, off_by: float, limit: float, listed: list | None) -> dict:
        """The largest patch; every patch over `limit` goes into `listed`. Line 9 (`listed` None) measures to the other
        surface, line 8 to its samples."""
        sized = _unsized(ours, original, skin)
        of_ours, worst = cloud(sized), none
        for on, mesh, (tree, there, facing) in (('original', original, of_ours), ('ours', sized, of_original)):
            p, normals = _points(mesh, LOCAL_POINTS, 9)
            p = p[seen_from(mesh, p, normals, towards)]
            d, i = tree.query(p)                                         # the sample spacing adds about 0.02 mm
            near = there[i]
            if listed is None:
                d = np.where(d < 0.1, np.abs(np.einsum('ij,ij->i', near - p, facing[i])), d)
            far = d > off_by
            if not far.any():
                continue
            off, depth, way = p[far], d[far], near[far] - p[far]
            way /= np.maximum(np.linalg.norm(way, axis=1), 1e-9)[:, None]
            each = mesh.area / LOCAL_POINTS                              # mm2 a point stands for
            for big in _clusters(off, each):                             # the largest first
                area = float(big.sum() * each)
                said = {'area_mm2': round(area, 3), 'depth_mm': round(float(depth[big].max()), 3),
                        'at': off[big].mean(0).round(2).tolist(), 'on': on}
                worst = max(worst, said, key=lambda x: x['area_mm2'])
                if listed is None or area <= limit:
                    break
                along = np.median(np.abs(way[big] @ towards)) > math.cos(math.radians(45))
                listed.append(said | {'off': 'along the line of sight' if along else 'across the picture'})
        return worst

    worst = largest(0.0, LOCAL_DEPTH, LOCAL_AREA, patches)
    return worst | {'patches': patches, 'fine': largest(FINE_SKIN, FINE_DEPTH, FINE_AREA, None)}


def close_small_holes(mesh: trimesh.Trimesh) -> tuple[trimesh.Trimesh, int]:
    """A copy with its open edges closed where that is small: the rim welded within 0.01 mm, then every hole whose
    edge loop is under 1 mm filled. Returns the copy and the number filled."""
    V, F = mesh.vertices.copy(), mesh.faces.copy()

    def solid(F):                                        # a triangle with a corner twice encloses nothing
        return F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]

    def rim(F):                                          # the edges one face alone uses, in that face's direction
        e = F[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2)
        _, at, uses = np.unique(np.sort(e, axis=1), axis=0, return_inverse=True, return_counts=True)
        return e[uses[at.ravel()] == 1]

    F = solid(F)
    edge = np.unique(rim(F))
    if len(edge):
        to = np.arange(len(V))
        for a, b in sorted(cKDTree(V[edge]).query_pairs(0.01)):
            to[to == to[edge[b]]] = to[edge[a]]
        F = solid(to[F])
    follow: dict[int, list[int]] = {}
    for a, b in rim(F).tolist():
        follow.setdefault(a, []).append(b)
    V, fans, filled = list(V), [], 0
    while follow:
        walk = [next(iter(follow))]
        while walk[-1] in follow and walk[-1] not in walk[:-1]:
            at = walk[-1]
            walk.append(follow[at].pop())
            if not follow[at]:
                del follow[at]
        if walk[-1] not in walk[:-1]:
            continue                                     # a rim that does not come back stays open
        start = walk.index(walk[-1])
        loop = walk[start:-1]
        for a, b in zip(walk[:start], walk[1:start + 1]):
            follow.setdefault(a, []).append(b)
        round_ = np.array([V[i] for i in loop])
        if np.linalg.norm(round_ - np.roll(round_, 1, axis=0), axis=1).sum() < 1.0:
            V.append(round_.mean(0))
            fans += [[b, a, len(V) - 1] for a, b in zip(loop, loop[1:] + loop[:1])]
            filled += 1
    F = np.vstack([F, fans]) if fans else F
    return trimesh.Trimesh(np.array(V), F, process=False), filled


def weigh_original(mesh: trimesh.Trimesh) -> tuple[float | None, str]:
    """Line 6 for an original with open edges (the lead's ruling, 2026-12-23): the volume of a closed copy, if it is
    watertight and two ways of closing (ours, and castability's own on the file as it is) agree within 0.5 %.
    Returns (grams of 18k yellow or None, what the sheet says)."""
    copy, filled = close_small_holes(mesh)
    found = []
    if copy.is_volume:
        for one in (copy, mesh):
            report, _ = castability.analyse(one.triangles, kind='ring', karat=18, scale=1.0, designer_file=True)
            weight = report['checks'].get('weight') or {}
            open_ = (report.get('repair') or {}).get('open_shells')
            found.append({} if open_ else weight)
    if not (found and all(found)) or abs(found[0]['volume_mm3'] / found[1]['volume_mm3'] - 1) > 0.005:
        return None, 'original not measurable'
    return found[0]['grams']['gold_18k_yellow'], f'original repaired for weighing ({filled} holes filled)'


def facts(mesh: trimesh.Trimesh, ring: bool = True) -> dict:
    """Volume, weight, openings, stone seats and walls of one file."""
    closed = mesh.is_volume
    out = H.solid_numbers(mesh, ring=ring)
    out['openings'] = len(mesh.split(only_watertight=False)) - mesh.euler_number // 2 if closed else None
    out['volume_mm3'] = round(float(mesh.volume), 2) if closed else None
    seats = finish_metrics.seats(finish_metrics.samples(mesh)[0])
    out['seats'], out['seat_d_mm'] = seats['count'], seats.get('median_d_mm')
    return out


def compare_solids(ours_stl, original_stl, *, towards, unit: float | None = None, kind: str = 'ring',
                   told: float | None = None) -> dict:
    as_filed = H.load_mm(original_stl, unit or H.file_unit(original_stl))
    original, notes_o = solid_of(as_filed)
    ours, notes_u = solid_of(H.load_mm(ours_stl, 1.0))                  # our builds are mm
    miss, move, unsure = align(ours, original)
    mirror = ours.copy().apply_transform(np.diag((-1.0, 1, 1, 1)))
    mirrored = miss > 0.02 and align(mirror, original)[0] < 0.5 * miss
    centre = ours.bounds.mean(0)
    moved_mm = float(np.linalg.norm(_move(move, centre[None])[0] - centre))
    ours.apply_transform(move)
    p, normals = _points(original, SAMPLES, 4)
    to_ours = distances(p, ours)
    seen = seen_from(original, p, normals, towards)
    axes = np.linalg.svd(p - p.mean(0), full_matrices=False)[2]          # the original's own axes
    size = 100 * (np.ptp(ours.vertices @ axes.T, axis=0) / np.ptp(original.vertices @ axes.T, axis=0) - 1)
    a, b = facts(ours, kind == 'ring'), facts(original, kind == 'ring')
    weighed = {}
    if b['grams_18k'] is None:
        b['grams_18k'], weighed['original_weight'] = weigh_original(as_filed)
    return weighed | {
        'faults': [name for name, is_so in (('mirrored', mirrored), ('turn not certain', unsure)) if is_so],
        'moved_mm': round(moved_mm, 3),
        'turned_deg': round(math.degrees(Rotation.from_matrix(move[:3, :3]).magnitude()), 2),
        'size_error_pct': [round(float(x), 3) for x in size],
        'original_to_ours': spread(to_ours),
        'ours_to_original': spread(distances(_points(ours, SAMPLES, 5)[0], original)),
        'seen': spread(to_ours[seen]) | {'share_of_surface': round(float(seen.mean()), 3)},
        'hidden': spread(to_ours[~seen]),
        'worst_patch_mm': worst_patch(p[seen], to_ours[seen]),
        'number': {'kind': kind, 'ours': round(number_mm(ours, kind), 3), 'by_hand': told is not None,
                   'told': told if told is not None else round(number_mm(original, kind), 1)},
        'local': local_miss(ours, original, towards),
        'volume_mm3': {'ours': a['volume_mm3'], 'original': b['volume_mm3']},
        'ours': a | {'notes': a['notes'] + notes_u}, 'original': b | {'notes': b['notes'] + notes_o},
        'align': move.tolist(),
    }


def judge(record: dict) -> list[tuple[str, bool | None, str]]:
    """The agreed pass mark (analysis/audit_2026-12-23/round_trip_pass_mark.md), the lines a file can answer; the
    motif count and the two readers are a person's. What is not measured fails, but for one: where the original itself
    cannot be weighed, line 6 neither passes nor fails (None)."""
    ours, his, seen = record['ours'], record['original'], record['seen']
    told, outline, patch = record['number'], record.get('outline_overlap'), record['worst_patch_mm']
    grams = None if ours['grams_18k'] is None or not his['grams_18k'] else 100 * (ours['grams_18k'] / his['grams_18k'] - 1)
    size = max(abs(x) for x in record['size_error_pct'])
    allowed = 0.10 if told['kind'] == 'ring' else told['told'] / 100
    measured = all(ours[k] is not None for k in ('castable', 'thinnest_mm', 'grams_18k'))
    return [
        ('not mirrored', 'mirrored' not in record['faults'], ''),
        ('told number', abs(told['ours'] - told['told']) <= allowed,
         f"{KINDS[told['kind']]} {told['ours']:.2f} mm, told {told['told']} mm{' (given by hand)' if told['by_hand'] else ''}"),
        ('size', size <= 3.0, f'worst axis {size:.1f} % (3 or less)'),
        ('outline', outline is not None and outline >= 0.92, f'{outline} (0.92 or more)'),
        ('seen side', seen['median'] is not None and seen['median'] <= 0.20 and seen['95%'] <= 0.60 and patch is not None
         and patch <= PATCH_LIMIT, f"median {seen['median']} mm, 95 % {seen['95%']} mm, worst 2 mm patch {patch} mm"),
        ('local miss', record['local']['area_mm2'] <= LOCAL_AREA,
         f"largest patch {record['local']['area_mm2']} mm2 more than {LOCAL_DEPTH} mm off (on {record['local']['on']}, "
         f"depth {record['local']['depth_mm']} mm, at {record['local']['at']}; {LOCAL_AREA} mm2 or less)"),
        ('fine miss', record['local']['fine']['area_mm2'] <= FINE_AREA,
         f"largest patch {record['local']['fine']['area_mm2']} mm2 more than {FINE_DEPTH} mm off (on "
         f"{record['local']['fine']['on']}, at {record['local']['fine']['at']}; {FINE_AREA} mm2 or less)"),
        ('castable', measured and ours['castable'] == 'pass', str(ours['castable'] if measured else 'not measured')),
        ('weight', None if ours['grams_18k'] is not None and record.get('original_weight') == 'original not measurable'
         else grams is not None and abs(grams) <= 15.0,
         record.get('original_weight', 'unmeasured') if grams is None else
         f"{grams:+.0f} % (within 15{', give the reason' if abs(grams) > 10 else ''}) {record.get('original_weight', '')}"),
    ]


def words(record: dict) -> list[str]:
    """The record in plain words. What a picture cannot show is kept apart: it is judged for being a good jeweller's
    answer, not for being equal."""
    def far(name: str, s: dict) -> str:
        if s['median'] is None:
            return f'{name}: unmeasured'
        return f"{name}: median {s['median']:.3f} mm, 95 % within {s['95%']:.3f} mm, worst {s['max']:.2f} mm"

    def both(name: str, key: str, unit: str = '') -> str:
        a, b = (record[who].get(key) for who in ('ours', 'original'))
        return f"{name}: ours {'unmeasured' if a is None else a}, designer's {'unmeasured' if b is None else b} {unit}".rstrip()
    lines = {what: f"{'NOT JUDGED' if ok is None else 'PASS' if ok else 'FAIL'} {what} {why}".rstrip()
             for what, ok, why in judge(record)}
    local = [lines.pop('local miss'), lines.pop('fine miss')]
    patches = sorted(record['local']['patches'], key=lambda p: -p['area_mm2'])
    local += [f"  patch {p['area_mm2']} mm2, up to {p['depth_mm']} mm off, {p['off']}, at {p['at']} (on {p['on']})"
              for p in patches[:40]]
    local += [f'  and {len(patches) - 40} more in the record'] * (len(patches) > 40)
    took = record.get('minutes', {})
    verdict = ['lines 1 to 7 (by eye, not here: every stone, opening and motif; two readers name no difference):',
               *lines.values(), 'lines 8 and 9, local:', *local]
    if record.get('original_weight') == 'original not measurable':
        verdict.insert(0, 'line 6: original not measurable, so it neither passes nor fails; lines 1-5 and 7-9 decide')
    return verdict + [
            f"faults: {', '.join(record['faults']) or 'none'}",
            f"outline from the picture's camera: {record.get('outline_overlap', 'unmeasured')}",
            f"size error along the designer's three axes: {record['size_error_pct']} %",
            far('whole piece', record['original_to_ours']),
            far('side the picture shows', record['seen']),
            far('side the picture hides (not to be equal, to be sound)', record['hidden']),
            both('weight, 18k', 'grams_18k', 'g'), both('thinnest wall', 'thinnest_mm', 'mm'),
            both('stone seats found', 'seats'), both('seat size', 'seat_d_mm', 'mm'),
            both('edge crispness (1 is a knife edge)', 'crispness'), both('openings', 'openings'),
            f"time: picture {took.get('picture', 'not recorded')} minutes, builder {took.get('builder', 'not recorded')} minutes"]


# planted on practice files, each of these passes every line a file can answer: the readers must look for them
LOOK_FOR = '''
Also look for these by name, and say which side (A or B) has one that the other has not:
- a leaf or other motif moved aside (about 1 mm)
- a claw or bead missing from a stone seat
- relief shallower (flatter)
- an engraved line that is not there, however fine
- edges softer (more rounded) than on the other
'''


def compare(ours_stl, keys, out, name: str | None = None, size: int = 900, samples: int = 24, seed=None,
            builder_minutes: float | None = None) -> dict:
    keys, out = outside(keys), outside(out)
    if keys.is_relative_to(out):
        raise ValueError('the key folder is inside the sheet folder: a reader would see it')
    if name is None:
        one, = keys.glob('*.picture.json')                              # more than one: say which (--of)
        name = one.name.removesuffix('.picture.json')
    shot = json.loads((keys / f'{name}.picture.json').read_text(encoding='utf-8'))
    record = compare_solids(ours_stl, shot['original'], towards=shot['towards'], unit=shot['unit_scale'], kind=shot['kind'],
                            told=shot['number_mm'] if shot['number_by_hand'] else None)
    out.mkdir(parents=True, exist_ok=True)
    photo = Path(shot['picture'])
    cam = Camera(**{**shot['camera'], 'rot': np.array(shot['camera']['rot'])})
    meshes = {'ours': H.load_mm(ours_stl, 1.0).apply_transform(np.array(record['align'])),
              'original': H.load_mm(shot['original'], shot['unit_scale'])}
    record['minutes'] = {'picture': shot['picture_minutes'], 'builder': builder_minutes}
    record['outline_overlap'] = look.outline(preprocess.open_photo(photo), cam, meshes['ours'])['overlap']
    box = trimesh.util.concatenate([trimesh.primitives.Box(bounds=m.bounds) for m in meshes.values()]).bounds
    pictures = {who: H.draw(drawable(mesh), preprocess.open_photo(photo), cam, keys / f'{name}.work' / who, box, size, samples)
                for who, mesh in meshes.items()}                        # one after another: memory
    key = H.sides(seed, tuple(meshes))
    H.sheet(photo, pictures, key, cam).save(out / 'sheet.jpg', quality=92)
    (out / 'reader.txt').write_text(H.reader(out / 'sheet.jpg', key) + LOOK_FOR, encoding='utf-8')
    (keys / f'{name}.key.json').write_text(json.dumps(key), encoding='utf-8')
    (keys / f'{name}.compare.json').write_text(json.dumps(record, indent=1), encoding='utf-8')
    (keys / f'{name}.compare.txt').write_text('\n'.join(words(record)) + '\n', encoding='utf-8')
    return record


def hidden_run(ours, job) -> float | None:
    """Refuses a build that did not come out of a run that had the reserved designer files shut (--hide). Returns the minutes the run took, as its record says."""
    record = Path(job) / 'result.json'
    if not record.is_file():
        raise ValueError(f'{record}: no run record')
    if not Path(ours).resolve().is_relative_to(Path(job).resolve()):
        raise ValueError(f'{ours} is not from the run in {job}')
    run = json.loads(record.read_text(encoding='utf-8'))
    if not run.get('hide'):
        raise ValueError(f'{record} shows no --hide: the builder could read about the reserved files')
    return run.get('minutes')


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='do', required=True)
    p = sub.add_parser('picture')
    p.add_argument('stl'), p.add_argument('out'), p.add_argument('--keys', required=True)
    p.add_argument('--kind', required=True, choices=tuple(KINDS))
    p.add_argument('--number', type=float, help='the told length, by hand, where the file cannot be read (struts)')
    c = sub.add_parser('compare')
    c.add_argument('ours'), c.add_argument('--keys', required=True), c.add_argument('--out', required=True)
    c.add_argument('--of')
    c.add_argument('--job', required=True, help="the builder's job folder")
    a = ap.parse_args(argv)
    if a.do == 'picture':
        record = picture(a.stl, a.out, a.keys, kind=a.kind, number=a.number)
        print(json.dumps({k: record[k] for k in ('name', 'unit_scale', 'size_mm', 'loose_rods_mm', 'tell_the_builder')}))
    else:
        record = compare(a.ours, a.keys, a.out, a.of, builder_minutes=hidden_run(a.ours, a.job))
        print(json.dumps({k: v for k, v in record.items() if k != 'align'}, indent=1))


if __name__ == '__main__':
    main()
