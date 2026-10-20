"""Score an AI mesh against a designer STL, with the hidden side scored separately.

usage: uv run python tools/score_multiview.py <ai.glb> <target.stl> <input.png> [--view-from <ref.glb>] [--overlay out.png]

1. Scale candidates: the target/AI ratio of RMS radius, of bounding-box diagonal, and of finger-hole diameter
   (engine/shank.find_finger_hole, when both holes are found and agree with the RMS scale within ±25 %).
2. Align each: tools/score_phase0.align (PCA frames × 24 axis flips, then ICP), on 100k surface samples; the
   candidate with the lowest chamfer is kept (all are reported in scale_tried).
3. Metrics (tools/score_phase0.score): chamfer mm, Hausdorff-95, F@0.2/0.5/1.0, all points.
4. Photo direction: the direction (400 on a sphere × camera rolls of ±30°) whose orthographic silhouette of
   the AI mesh best matches the preprocessed input's mask (IoU; never mirrored, so front and back differ). With --view-from, the direction found on another
   GLB of the same photo is used (both routes of one photo then share one split). The direction is carried
   into the target frame by the alignment. Orthographic: the photo's perspective is ignored.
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


SIZE = 96


def _square(a, size=SIZE):
    """Crop a boolean image to its content, pad to a square (aspect kept), resize."""
    ys, xs = np.nonzero(a)
    a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    h, w = a.shape
    n = max(h, w)
    sq = np.zeros((n, n), bool)
    sq[(n - h) // 2:(n - h) // 2 + h, (n - w) // 2:(n - w) // 2 + w] = a
    return np.asarray(Image.fromarray(sq.astype(np.uint8) * 255).resize((size, size), Image.BILINEAR)) > 127


def mask_of(png):
    im = Image.open(png)
    a = np.asarray(im.convert('RGBA'))[..., 3] > 127 if im.mode in ('RGBA', 'LA', 'P') else \
        np.asarray(im.convert('L')) < 245
    return _square(a)


def screen(d, angle=0.0):
    """(right, up) of an orthographic camera at +d looking at the object, up = the mesh's +Y (glTF up)
    projected on the image plane (or -Z when looking straight down/up), rolled by angle (rad)."""
    up = np.array([0.0, 1.0, 0.0]) if abs(d[1]) < 0.95 else np.array([0.0, 0.0, -np.sign(d[1])])
    up = up - d * (up @ d)
    up /= np.linalg.norm(up)
    right = np.cross(up, d)  # right × up = d (toward the camera): a right-handed screen, never mirrored
    c, s_ = np.cos(angle), np.sin(angle)
    return c * right + s_ * up, -s_ * right + c * up


def silhouette(pts, d, angle=0.0, size=SIZE):
    from scipy import ndimage
    r, u = screen(d, angle)
    x, y = pts @ r, pts @ u
    n = max(np.ptp(x), np.ptp(y)) + 1e-9
    big = size * 2
    img = np.zeros((big, big), bool)
    img[((y.max() - y) / n * (big - 1)).astype(int), ((x - x.min()) / n * (big - 1)).astype(int)] = True
    img = ndimage.binary_closing(ndimage.binary_dilation(img, iterations=2), iterations=3)
    return _square(img, size)


def iou(a, b):
    return float((a & b).sum() / max(1, (a | b).sum()))


def sphere(n):
    i = np.arange(n) + 0.5
    phi, th = np.arccos(1 - 2 * i / n), np.pi * (1 + 5 ** 0.5) * i
    return np.c_[np.cos(th) * np.sin(phi), np.cos(phi), np.sin(th) * np.sin(phi)]


def view_axis(ai_mesh, input_png, n_dirs=400, rolls=np.radians(np.arange(-30, 31, 10))):
    """The direction (unit vector, AI frame) the photo was taken from: the orthographic silhouette of the AI
    mesh that best matches the input's mask (IoU) over n_dirs directions × small camera rolls (product shots
    are upright; Tripo meshes are Y-up). The silhouette is never mirrored, so a direction and its opposite
    differ unless the piece is mirror-symmetric; the IoU of the opposite direction is reported as a check."""
    m = mask_of(input_png)
    pts = trimesh.sample.sample_surface(ai_mesh, 30_000, seed=1)[0]
    pts = pts - pts.mean(0)
    best = (-1, None, 0.0)
    for d in sphere(n_dirs):
        for a in rolls:
            v = iou(silhouette(pts, d, a), m)
            if v > best[0]:
                best = (v, d, a)
    v, d, a = best
    opp = max(iou(silhouette(pts, -d, r), m) for r in rolls)
    axes = {k: round(max(iou(silhouette(pts, np.eye(3)[i] * sg, r), m) for r in rolls), 3)
            for k, (i, sg) in AXES.items()}
    info = {'view_dir_ai': np.round(d, 3).tolist(), 'view_roll_deg': round(float(np.degrees(a))),
            'view_iou': round(v, 3), 'view_iou_opposite': round(opp, 3), 'axis_iou': axes}
    return d, info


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
        d_ai, vinfo = view_axis(ref, input_png)
        ra = trimesh.sample.sample_surface(ref, N, seed=seed)[0]
        R = fit(ref, ra, b, h_t)[1][:3, :3]
    else:
        d_ai, vinfo = view_axis(ai, input_png)
        R = T[:3, :3]
    d = R @ d_ai
    d /= np.linalg.norm(d)
    # check, independent of the AI mesh: the designer piece seen from that direction vs the photo's mask
    t_iou = max(iou(silhouette(b[::3] - b.mean(0), d, r), mask_of(input_png)) for r in np.radians(np.arange(-180, 180, 10)))
    res.update({**vinfo, 'view_dir_target': np.round(d, 3).tolist(), 'target_view_iou': round(t_iou, 3)})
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
