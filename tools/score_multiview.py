"""Score an AI mesh against a designer STL, with the hidden side scored separately.

usage: uv run python tools/score_multiview.py <ai.glb> <target.stl> <input.png> [--view-from <ref.glb>] [--overlay out.png]

1. Scale candidates: the target/AI ratio of RMS radius, of bounding-box diagonal, and of finger-hole diameter
   (engine/shank.find_finger_hole, when both holes are found and agree with the RMS scale within ±25 %).
2. Align each: tools/score_phase0.align (PCA frames × 24 axis flips, then ICP), on 100k surface samples; the
   candidate with the lowest chamfer is kept (all are reported in scale_tried).
3. Metrics (tools/score_phase0.score): chamfer mm, Hausdorff-95, F@0.2/0.5/1.0, all points.
4. Photo direction: Tripo puts the input view on one axis of the GLB. The axis is found from the mesh alone:
   the ±X/±Y/±Z orthographic silhouette that best matches the preprocessed input's mask (IoU; handedness
   kept, so front and back differ; ties → +Z, glTF's front). With --view-from, the direction found on another
   GLB of the same photo is used (both routes of one photo then share one split). The direction is carried
   into the target frame by the alignment. An axis is an approximation of a 3/4 product shot.
5. Hidden side: target surface samples that are not visible from the photo direction (back-facing, or
   occluded in a z-buffer of the target seen from that direction) → recall@0.5/1.0 and mean target→AI distance there,
   next to the same numbers on the visible part. Also the far half (behind the centre along the view).
"""
import json
import sys
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'engine'))
import score_phase0 as sp  # noqa: E402

N = 100_000
AXES = {'+x': (0, 1), '-x': (0, -1), '+y': (1, 1), '-y': (1, -1), '+z': (2, 1), '-z': (2, -1)}


def load(path):
    m = trimesh.load(path, force='mesh')
    if Path(path).suffix.lower() == '.stl':  # designer files: mm, cm or m
        if m.extents.max() < 0.3:
            m.apply_scale(1000)
        elif m.extents.max() < 8:
            m.apply_scale(10)
    return m


def rms(p):
    return float(np.sqrt(((p - p.mean(0)) ** 2).sum(1).mean()))


def hole(mesh):
    import shank
    try:
        return shank.find_finger_hole(mesh)
    except Exception as e:  # noqa: BLE001 - no hole is a result, not a crash
        print(f'finger hole not found: {e}', file=sys.stderr)
        return None


def mask_of(png, size=128):
    im = Image.open(png)
    a = np.asarray(im.convert('RGBA'))[..., 3] > 127 if im.mode in ('RGBA', 'LA', 'P') else \
        np.asarray(im.convert('L')) < 245
    ys, xs = np.nonzero(a)
    a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    return np.asarray(Image.fromarray(a.astype(np.uint8) * 255).resize((size, size))) > 127


# view from +axis toward the object: (right, up) image axes as (axis index, sign); glTF is Y-up
VIEWS = {'+z': ((0, 1), (1, 1)), '-z': ((0, -1), (1, 1)), '+x': ((2, -1), (1, 1)), '-x': ((2, 1), (1, 1)),
         '+y': ((0, 1), (2, -1)), '-y': ((0, 1), (2, 1))}


def silhouette(pts, view, size=128):
    """Orthographic silhouette of surface samples seen from the named direction, cropped to its bbox."""
    from scipy import ndimage
    (ri, rs), (ui, us) = VIEWS[view]
    u, v = pts[:, ri] * rs, pts[:, ui] * us
    u = (u - u.min()) / (np.ptp(u) + 1e-9)
    v = (v - v.min()) / (np.ptp(v) + 1e-9)
    img = np.zeros((size, size), bool)
    img[((1 - v) * (size - 1)).astype(int), (u * (size - 1)).astype(int)] = True
    img = ndimage.binary_closing(ndimage.binary_dilation(img, iterations=2), iterations=3)
    return img


def view_axis(ai_mesh, input_png):
    """The GLB axis (unit vector, AI frame) the photo was taken from, by silhouette IoU with the input mask."""
    m = mask_of(input_png)
    pts = trimesh.sample.sample_surface(ai_mesh, 60_000, seed=1)[0]
    best = {}
    for name in VIEWS:
        sil = silhouette(pts, name)
        # no mirroring: opposite views are mirror images, so the handedness is what tells front from back
        best[name] = round(float((sil & m).sum() / max(1, (sil | m).sum())), 3)
    name = max(best, key=lambda k: (best[k], k == '+z'))  # ties → +z, glTF's front
    d = np.zeros(3)
    d[AXES[name][0]] = AXES[name][1]
    return d, name, best


def visible(pts, normals, d, buf, px=0.1, tol=0.15):
    """Visible from direction d (orthographic camera at infinity along +d): a z-buffer on a px-mm grid built
    from buf (dense surface samples of the same mesh); a point is visible when it is front-facing and within
    tol mm of the nearest-to-camera surface in its pixel."""
    _, u, v = _basis(d)
    allp = np.vstack([buf, pts])
    ij = np.floor(np.c_[allp @ u, allp @ v] / px).astype(np.int64)
    ij -= ij.min(0)
    key = ij[:, 0] * (ij[:, 1].max() + 1) + ij[:, 1]
    depth = allp @ d
    top = np.full(key.max() + 1, -np.inf)
    np.maximum.at(top, key, depth)
    k, z = key[len(buf):], depth[len(buf):]
    return (normals @ d > 0.05) & (z >= top[k] - tol)


def _basis(d):
    t = np.array([1.0, 0, 0]) if abs(d[0]) < 0.9 else np.array([0, 1.0, 0])
    u = np.cross(d, t)
    u /= np.linalg.norm(u)
    return d, u, np.cross(d, u)


def part(db, sel):
    if not sel.any():
        return {}
    x = db[sel]
    return {'share': round(float(sel.mean()), 3), 'mean_mm': round(float(x.mean()), 3),
            'recall@0.2': round(float((x < 0.2).mean()), 3), 'recall@0.5': round(float((x < 0.5).mean()), 3),
            'recall@1.0': round(float((x < 1.0).mean()), 3)}


def fit(ai, a, b, h_t):
    """Scale candidates for the AI samples a → target samples b, each aligned (PCA × 24 flips + ICP); the
    one with the lowest chamfer wins. Candidates: RMS radius, bounding-box diagonal, and the finger-hole
    diameter ratio when both holes are found (engine/shank) and agree with the RMS scale within ±25 %."""
    s_rms = rms(b) / rms(a)
    cands = {'rms': s_rms, 'bbox': float(np.linalg.norm(np.ptp(b, 0)) / np.linalg.norm(np.ptp(a, 0)))}
    ai_id = None
    if h_t is not None:
        scaled = ai.copy()
        scaled.apply_scale(s_rms)
        h_a = hole(scaled)
        if h_a is not None:
            ai_id = h_a.id_mm
            if 0.8 < h_t.id_mm / h_a.id_mm < 1.25:
                cands['finger hole'] = s_rms * h_t.id_mm / h_a.id_mm
    best, tried = None, {}
    for name, sc in cands.items():
        moved, T = sp.align(a * sc, b)
        ch = sp.score(moved[::4], b[::4])['chamfer_mm']
        tried[name] = {'scale': round(float(sc), 5), 'chamfer_mm': ch}
        if best is None or ch < best[0]:
            best = (ch, moved, T, sc, name)
    _, moved, T, sc, name = best
    if ai_id is not None:  # the AI hole at the chosen scale, in mm
        ai_id = round(ai_id * sc / s_rms, 2)
    return moved, T, sc, name, ai_id, tried


def score(ai_path, target_path, input_png, view_from=None, overlay=None, seed=0):
    ai, tg = load(ai_path), load(target_path)
    a, _ = trimesh.sample.sample_surface(ai, N, seed=seed)
    b, bf = trimesh.sample.sample_surface(tg, N, seed=seed)
    bn = tg.face_normals[bf]
    h_t = hole(tg)
    moved, T, s, scale_by, ai_id, tried = fit(ai, a, b, h_t)
    res = {'scale_by': scale_by, 'scale_tried': tried, 'ai_scale_factor': round(float(s), 5),
           'target_id_mm': None if h_t is None else round(h_t.id_mm, 2), 'ai_id_mm': ai_id,
           'target_extents_mm': np.round(tg.extents, 2).tolist(), 'ai_triangles': len(ai.faces),
           'ai_components': len(ai.split(only_watertight=False)), **sp.score(moved, b)}
    # photo direction in the AI frame (this mesh, or the reference GLB of the same photo), then in the target frame
    if view_from:
        ref = load(view_from)
        d_ai, name, ious = view_axis(ref, input_png)
        ra = trimesh.sample.sample_surface(ref, N, seed=seed)[0]
        R = fit(ref, ra, b, h_t)[1][:3, :3]
    else:
        d_ai, name, ious = view_axis(ai, input_png)
        R = T[:3, :3]
    d = R @ d_ai
    d /= np.linalg.norm(d)
    res.update({'view_axis': name, 'view_iou': ious, 'view_dir_target': np.round(d, 3).tolist()})
    db = cKDTree(moved).query(b)[0]  # target → AI distance at each target sample
    vis = visible(b, bn, d, trimesh.sample.sample_surface(tg, 600_000, seed=seed + 7)[0])
    far = (b - b.mean(0)) @ d < 0
    res.update({'visible': part(db, vis), 'hidden': part(db, ~vis), 'near_half': part(db, ~far),
                'far_half': part(db, far)})
    if overlay:
        sp.overlay(moved, b, overlay, f'{Path(ai_path).stem}: chamfer {res["chamfer_mm"]} mm, F@0.5 {res["f@0.5"]}, '
                                      f'hidden recall@0.5 {res["hidden"].get("recall@0.5")}')
    return res


if __name__ == '__main__':
    args = sys.argv[1:]
    vf = args[args.index('--view-from') + 1] if '--view-from' in args else None
    ov = args[args.index('--overlay') + 1] if '--overlay' in args else None
    print(json.dumps(score(args[0], args[1], args[2], vf, ov)))
