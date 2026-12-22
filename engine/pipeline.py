"""Phase 1 pipeline: head mesh + ring size + metal + settings → watertight metal STL, 3DM and spec sheet.

usage (library):
    out = build_ring('ring.stl', 7, 'gold_18k_yellow', settings_spec, job_dir='jobs/x')
    out['mesh'], out['stones'], out['report'], out['files']   # job_dir/job_report.json holds out['report']

Steps (PLAN.md §2 steps 5–7, issue #27), each recorded in job_report.json as
{step, status: ok | skipped | failed, seconds, report}:
    1 repair         repair.repair                     (engine/repair.py)
    2 canonicalise   mm, finger axis = Y, head = +Z    (finger hole from shank.find_finger_hole)
    3 resize         shank.resize_ring to the target ID (engine/shank.py)
    4 seats          seats.apply_settings              (engine/seats.py)
    5 repair_union   repair.repair on the result
    6 castability    castability.analyze               (engine/castability.py)
    7 export         export.deliver                    (engine/export.py)

Modules that are not merged yet are looked up at call time: their step is recorded as
`skipped: module not merged` and the mesh passes through unchanged. Nothing here re-implements another
module; the only local geometry is the rough canonical frame (refined by shank.find_finger_hole when merged).
"""
import importlib
import json
import math
import sys
import time
import traceback
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).parent))

STEPS = ('repair', 'canonicalise', 'resize', 'seats', 'repair_union', 'castability', 'export')
CM_MAX_EXTENT = 8.0  # CONVENTIONS §1: files whose largest extent is under 8 units are in cm


def module(name):
    """engine/<name>.py, or None while it isn't merged. Errors inside an existing module still raise."""
    try:
        return importlib.import_module(name)
    except ModuleNotFoundError as e:
        if e.name == name:
            return None
        raise


class Skip(Exception):
    """A step that cannot run (a missing module or nothing to do); the mesh passes through."""


# ---------------------------------------------------------------- sizes and loading

def target_id_mm(size):
    """US size number, or {'us'|'eu'|'uk'|'id_mm': v} → inner diameter in mm (shank.ring_size_to_id when merged)."""
    spec = size if isinstance(size, dict) else {'us': size}
    shank = module('shank')
    if shank is not None:
        return float(shank.ring_size_to_id(**spec))
    if 'id_mm' in spec:
        return float(spec['id_mm'])
    if 'us' in spec:
        return 11.63 + 0.8128 * float(spec['us'])  # same formula as export.ring_sizes
    if 'eu' in spec:
        return float(spec['eu']) / math.pi
    raise ValueError(f'UK sizes need engine/shank.py: {spec}')


def load(head):
    """Path or trimesh → trimesh in mm (repair.load_mesh when merged, which applies the same cm rule)."""
    if isinstance(head, trimesh.Trimesh):
        return head.copy()
    repair = module('repair')
    if repair is not None:
        return repair.load_mesh(head)
    m = trimesh.load(head, force='mesh')
    if m.extents.max() < CM_MAX_EXTENT:
        m.apply_scale(10.0)
    return m


# ---------------------------------------------------------------- canonical frame

def _circle_fit(p):
    """Least-squares (Kasa) circle through 2D points → centre, radius."""
    A = np.c_[2 * p, np.ones(len(p))]
    (cx, cy, c), *_ = np.linalg.lstsq(A, (p ** 2).sum(1), rcond=None)
    return np.array([cx, cy]), math.sqrt(c + cx * cx + cy * cy)


def _enclosed_disc(p, px):
    """The largest empty disc enclosed by 2D points (a projection's hole): (radius, centre); (0, None) if none."""
    from scipy import ndimage
    lo = p.min(0) - 2 * px
    ij = ((p - lo) / px).astype(int)
    img = np.zeros(ij.max(0) + 3, bool)
    img[ij[:, 0], ij[:, 1]] = True
    img = ndimage.binary_closing(img, iterations=1) | img
    inside = ndimage.binary_fill_holes(img) & ~img
    if not inside.any():
        return 0.0, None
    dt = ndimage.distance_transform_edt(inside)
    i, j = np.unravel_index(int(np.argmax(dt)), dt.shape)
    return float(dt[i, j] * px), lo + np.array([i, j]) * px


def rough_frame(mesh):
    """(centre, axis, head_dir, id_mm): the finger axis, a circle fitted to the innermost vertices and the head towards
    the centre of mass. Cheap; good to a few degrees on rings. The finger axis is the bounding-box axis whose
    projection encloses the largest empty disc (the bore); the smallest extent when none encloses one. (The smallest
    extent alone fails on a piece longer along the finger than across it: W1's coiled wrap, 22 mm along the finger,
    read a 0.018 mm bore.)"""
    to_box, ext = trimesh.bounds.oriented_bounds(mesh)
    R = np.linalg.inv(to_box)
    V = np.asarray(mesh.vertices, float)
    Vs = V[:: max(1, len(V) // 200_000)]
    k, c0, best = int(np.argmin(ext)), None, 0.0
    for ax in range(3):
        a_, u_ = R[:3, ax], R[:3, (ax + 1) % 3]
        v_ = np.cross(a_, u_)
        q = np.c_[Vs @ u_, Vs @ v_]
        rad, cen = _enclosed_disc(q, 0.02 * float(np.ptp(q, axis=0).max()))
        if rad > best:
            k, c0, best = ax, cen, rad
    axis = R[:3, k]
    u = R[:3, (k + 1) % 3]
    v = np.cross(axis, u)
    p = np.c_[V @ u, V @ v]
    c = c0 if c0 is not None else (p.min(0) + p.max(0)) / 2
    for _ in range(5):
        r = np.linalg.norm(p - c, axis=1)
        c, _ = _circle_fit(p[r <= np.quantile(r, 0.15)])
    r = np.linalg.norm(p - c, axis=1)
    cm = mesh.center_mass if mesh.is_watertight else V.mean(0)  # the head is the extra mass off the bore
    d = np.array([cm @ u, cm @ v]) - c
    head = (d[0] * u + d[1] * v) / np.linalg.norm(d)
    centre = c[0] * u + c[1] * v + axis * float(np.mean(V @ axis))
    return centre, axis, head, 2 * float(r.min())


def to_canonical(centre, axis, head):
    """4x4 world → canonical: centre to the origin, axis to Y, head (made perpendicular) to +Z."""
    head = head - axis * np.dot(head, axis)
    head = head / np.linalg.norm(head)
    T = np.eye(4)
    T[:3, :3] = np.vstack([np.cross(axis, head), axis, head])
    T[:3, 3] = -T[:3, :3] @ centre
    return T


NOMINAL_ID_FRAC = (0.3, 0.95)  # bore / largest extent: a plain band ≈ 0.9, the bench's flower and figure rings ≈ 0.45


def nominal_id_range(mesh):
    """The finger-hole window for a mesh not yet in mm, as fractions of its largest extent."""
    ext = float(np.max(mesh.extents))
    return NOMINAL_ID_FRAC[0] * ext, NOMINAL_ID_FRAC[1] * ext


BORE_CLEAR_MAX = 0.02  # at most this fraction of the volume may lie inside the band's inner cylinder
SPLIT_BORE_GAIN = 1.1  # a cleared bore this much larger than the hole found uncleared: that hole was half a split bore


def clear_bore(mesh, max_frac=BORE_CLEAR_MAX):
    """Remove metal standing inside the finger hole: the band's inner cylinder from its inner-surface fit
    (envelope.bore_frame, which reads the band's own wall, not the projected outline) is subtracted along the
    finger axis. Returns (mesh, report), or None when there is no band to fit, the cut would take more than
    `max_frac` of the volume (a mis-fit would carve the band) or would split the piece."""
    E, seats = module('envelope'), module('seats')
    if E is None or seats is None:
        return None
    try:
        T, info = E.bore_frame(mesh)
    except Exception:  # no ring-like inner wall
        return None
    # bore_frame's radius fits every axis-facing sample, the intruding part's own included, which pulls it in;
    # the band's wall is the outermost inward-facing surface under the band's outer radius, so samples well
    # inside the current radius are trimmed until it settles
    pts, idx = trimesh.sample.sample_surface_even(mesh, 200_000, seed=0)
    p = trimesh.transform_points(pts, T)
    n = mesh.face_normals[idx] @ T[:3, :3].T
    rr = np.hypot(p[:, 0], p[:, 1])
    inward = (np.einsum('ij,ij->i', n[:, :2], -p[:, :2] / np.maximum(rr, 1e-9)[:, None]) > 0.7) & \
        (np.abs(n[:, 2]) < 0.3) & (rr < float(info['band_outer_mm']))
    c, r = np.zeros(2), float(info['bore_radius_mm'])
    for _ in range(20):
        keep = inward & (np.hypot(p[:, 0] - c[0], p[:, 1] - c[1]) > r - 0.25)
        if keep.sum() < 100:
            return None
        x, y = p[keep, 0], p[keep, 1]  # algebraic circle fit, as bore_frame
        sol = np.linalg.lstsq(np.c_[x, y, np.ones_like(x)], x ** 2 + y ** 2, rcond=None)[0]
        c_new = sol[:2] / 2
        r_new = float(np.sqrt(sol[2] + c_new @ c_new))
        done = abs(r_new - r) < 1e-3 and np.linalg.norm(c_new - c) < 1e-3
        c, r = c_new, r_new
        if done:
            break
    # cut to the wall's innermost extent, not its mean circle: a sculpted band (CB05's tiger) is lumpy, and only
    # what stands inside every part of the wall is in the finger's way
    r = float(np.percentile(np.hypot(p[keep, 0] - c[0], p[keep, 1] - c[1]), 5))
    cyl = trimesh.creation.cylinder(radius=r, height=4 * float(np.max(mesh.extents)), sections=256)
    cyl.apply_translation([c[0], c[1], 0.0])
    cyl.apply_transform(np.linalg.inv(T))  # the bore frame's z is the finger axis
    man = seats.trimesh_to_manifold(mesh)
    cut = man - seats.trimesh_to_manifold(cyl)
    removed = man.volume() - cut.volume()
    if removed > max_frac * man.volume() or len(cut.decompose()) > len(man.decompose()):
        return None
    return seats.manifold_to_trimesh(cut), {'radius': round(r, 4), 'removed_mm3': round(removed, 3)}


def canonicalise(mesh):
    """Move the finger-hole centre to the origin, the finger axis to Y and the head to +Z.
    The rough frame goes first, so shank.find_finger_hole (when merged) starts on a near-world-axis ring,
    where its axis candidates are fast; its exact frame then refines the transform."""
    centre, axis, head, id_mm = rough_frame(mesh)
    T = to_canonical(centre, axis, head)
    out = mesh.copy()
    out.apply_transform(T)
    source = 'rough'
    shank = module('shank')
    try:
        h = shank.find_finger_hole(out) if shank is not None else None
    except ValueError:
        # A Tripo mesh arrives at a nominal size (job.NOMINAL_MM across), not in mm: a ring whose figure or flower
        # dwarfs its band puts the bore under RING_ID_RANGE's 10 mm there (the launch gate's CB09: 10.37 at
        # 22 mm), so the hole window is retried relative to the piece's extent (#209)
        try:
            h, source = shank.find_finger_hole(out, id_range=nominal_id_range(out)), 'shank (nominal window)'
        except ValueError:
            h, source = None, 'rough (no finger hole)'
        # an AI part curled into the finger hole splits it in projection (the gate's CB05 tiger: its tail), and
        # the nominal window can take one half of the split bore: clear the band's inner cylinder and keep the
        # cleared bore when there was none, or when it is clearly the larger hole
        cleared = clear_bore(out)
        if cleared is not None:
            try:
                hc = shank.find_finger_hole(cleared[0], id_range=nominal_id_range(cleared[0]))
                if h is None or hc.id_mm > SPLIT_BORE_GAIN * h.id_mm:
                    h, out, source, bore_rep = hc, cleared[0], 'shank (bore cleared)', cleared[1]
            except ValueError:  # pendants, earrings: no finger hole; the rough frame stays
                pass
    if h is not None:
        _, _, _, head = shank.detect_head(out, h)
        T1 = to_canonical(np.asarray(h.center, float), np.asarray(h.axis, float), np.asarray(head, float))
        out.apply_transform(T1)
        T, id_mm = T1 @ T, h.id_mm
        source = 'shank' if source == 'rough' else source
    R = T[:3, :3]
    rep = {'source': source, 'id_mm': round(float(id_mm), 4), 'axis_in': np.round(R[1], 4).tolist(),
           'head_in': np.round(R[2], 4).tolist(), 'extents_mm': np.round(out.extents, 3).tolist()}
    if source == 'shank (bore cleared)':
        rep['bore_cleared'] = bore_rep
    return out, rep


# ---------------------------------------------------------------- settings → seats and stones

def make_settings(settings_spec):
    """settings_spec: seats.Setting objects, or dicts {'kind': 'prong'|'collet'|'seat', 'stone_d',
    'point', 'normal', optional 'u_dir', 'n_prongs', 'depth'} in canonical coordinates."""
    seats = module('seats')
    out = []
    for s in settings_spec or ():
        if isinstance(s, seats.Setting):
            out.append(s)
            continue
        d = seats.snap_stone(float(s['stone_d']))
        f = seats.frame_at(np.asarray(s['point'], float), np.asarray(s['normal'], float), s.get('u_dir'))
        kind = s.get('kind', 'prong')
        if kind == 'prong':
            out.append(seats.prong_head(d, f, n_prongs=int(s.get('n_prongs', 4))))
        elif kind == 'collet':
            out.append(seats.collet_setting(d, f))
        elif kind == 'seat':
            out.append(seats.seat_only(d, f, float(s.get('depth', seats.girdle_height(d)))))
        else:
            raise ValueError(f'unknown setting kind {kind!r}')
    return out


def stones_for_export(settings):
    """seats.Setting.stones (stone_d, seat frame, kind) → export.Stone at the girdle centre."""
    seats, export = module('seats'), module('export')
    out = []
    for s in settings:
        for d, seat, kind in s.stones:
            z = seat[:3, 2]
            pos = seat[:3, 3] + z * seats.girdle_level('round', d, kind=kind)
            out.append(export.Stone('round', (d,), tuple(pos), tuple(z), s.kind, tuple(seat[:3, 0])))
    return out


# ---------------------------------------------------------------- the pipeline

def _jsonable(o):
    if isinstance(o, np.ndarray):
        return o.tolist() if o.size <= 64 else f'<array {o.shape}>'
    if isinstance(o, (np.floating, np.integer, np.bool_)):
        return o.item()
    if isinstance(o, Path):
        return str(o)
    return repr(o)


class Job:
    def __init__(self):
        self.steps = []

    def run(self, name, fn, *args):
        t = time.time()
        rec = {'step': name}
        try:
            result, rep = fn(*args)
            rec.update(status='ok', report=rep)
        except Skip as e:
            result, rec['status'], rec['report'] = None, 'skipped', str(e)
        except Exception as e:  # recorded, then re-raised by build_ring
            rec.update(status='failed', report=f'{type(e).__name__}: {e}', traceback=traceback.format_exc(limit=5))
            self.steps.append(rec | {'seconds': round(time.time() - t, 2)})
            raise
        self.steps.append(rec | {'seconds': round(time.time() - t, 2)})
        return result


def _repair(mesh, floor):
    repair = module('repair')
    if repair is None:
        raise Skip('skipped: module not merged (engine/repair.py, PR #25)')
    return repair.repair(mesh, floor=floor)


def resize(mesh, target_id):
    """The resize step on a canonical mesh: shank.resize_exact (resize_ring + measured correction), the ID and the head rigidity."""
    shank = module('shank')
    if shank is None:
        raise Skip('skipped: module not merged (engine/shank.py, PR #18)')
    if hasattr(shank, 'resize_exact'):  # measured and corrected toward the target
        out = shank.resize_exact(mesh, target_id)
        r = out.metadata['resize']
        measured = r['id_measured']
    else:
        out = shank.resize_ring(mesh, target_id)
        r = out.metadata['resize']
        measured = shank.measure_id(out)
    head = r['head_vertex_mask']
    moved = np.asarray(out.vertices)[head] - np.asarray(mesh.vertices)[head]
    head_dev = float(np.linalg.norm(moved - r['lift'] * np.asarray(r['head_dir']), axis=1).max()) if head.any() else 0.0
    return out, {'id_before_mm': round(r['id_before'], 4), 'id_target_mm': round(target_id, 4),
                 'id_measured_mm': round(measured, 4), 'id_error_mm': round(measured - target_id, 4),
                 'lift_mm': round(r['lift'], 4), 'head_deg': r['head_deg'], 'blend_deg': r['blend_deg'],
                 'mode': r.get('mode', 'rigid_head'), 'stretch': round(r.get('stretch', 1.0), 4),
                 'iterations': r.get('iterations'),
                 'bodies_before': r.get('bodies_before'), 'bodies_after': r.get('bodies_after'),
                 'head_vertices': int(head.sum()),
                 'head_max_dev_mm': head_dev}  # head vertices vs a pure translation by lift (rigid head)


def _seats(mesh, settings):
    if not settings:
        raise Skip('skipped: no settings in the spec')
    out = module('seats').apply_settings(mesh, settings)
    return out, {'settings': [{'kind': s.kind, 'stone_d': s.stone_d} for s in settings],
                 'volume_mm3': round(float(out.volume), 3), 'watertight': bool(out.is_watertight)}


def _castability(mesh, max_points, wanted=True):
    if not wanted:
        raise Skip('skipped: not requested')
    castability = module('castability')
    if castability is None:
        raise Skip('skipped: module not merged (engine/castability.py)')
    rep, _ = castability.analyse(np.asarray(mesh.triangles), kind=None, scale=1.0, max_points=max_points)
    checks = rep.get('checks', {})
    reasons = [rep['reason']] if rep.get('reason') else []
    reasons += [f"{k}: {v['verdict']}" + (f" ({'; '.join(map(str, v['reasons'][:3]))})" if v.get('reasons') else '')
                for k, v in checks.items() if v.get('verdict') != 'pass']
    wall = rep.get('min_wall_mm')  # castability's own figure when it reports one, else the thickness p1
    if wall is None:
        wall = checks.get('thickness', {}).get('thickness_mm', {}).get('p1')
    summary = {'verdict': rep['verdict'].upper(), 'reason': '; '.join(reasons), 'min_wall_mm': wall,
               'checks': {k: v.get('verdict') for k, v in checks.items()}, 'seconds': rep.get('seconds')}
    return summary, summary | {'full': rep}


def _export(job_dir, mesh, stones, meta):
    out = module('export').deliver(job_dir, mesh, stones, meta)
    return out, {k: [Path(p).name for p in v] if isinstance(v, list) else Path(v).name for k, v in out.items()}


def build_ring(head_mesh_or_stl, target_size, metal='gold_18k_yellow', settings_spec=None, job_dir=None,
               design=None, floor=False, deliver=True, cast_points=3_000_000,
               castability=True):
    """Run the Phase 1 steps. target_size: US number or {'us'|'eu'|'uk'|'id_mm': v}; None keeps the size.
    floor: remove photo-floor sheets in repair (on for Tripo meshes, off for designer STLs).
    cast_points: surface samples for castability.analyse (its default; tests pass fewer).
    castability=False skips that step (e.g. resize sweeps that only measure the ID).
    Returns {'mesh', 'stones', 'report', 'files'}; job_dir/job_report.json is written even when a step fails."""
    job = Job()
    target_id = None if target_size is None else target_id_mm(target_size)
    report = {'design': design or (Path(head_mesh_or_stl).stem if not isinstance(head_mesh_or_stl, trimesh.Trimesh)
                                   else 'mesh'),
              'metal': metal, 'target_size': target_size, 'target_id_mm': target_id, 'steps': job.steps}
    files = {}
    job_dir = Path(job_dir) if job_dir else None
    try:
        mesh = load(head_mesh_or_stl)
        report['input'] = {'faces': len(mesh.faces), 'watertight': bool(mesh.is_watertight),
                           'extents_mm': np.round(mesh.extents, 3).tolist()}
        mesh = job.run('repair', _repair, mesh, floor) or mesh
        mesh = job.run('canonicalise', canonicalise, mesh)
        if target_id is not None:
            mesh = job.run('resize', resize, mesh, target_id) or mesh
        settings = make_settings(settings_spec)
        seated = job.run('seats', _seats, mesh, settings)
        if seated is not None:
            mesh = job.run('repair_union', _repair, seated, False) or seated
        cast = job.run('castability', _castability, mesh, cast_points, castability)
        stones = stones_for_export(settings)
        if deliver and job_dir is not None:
            meta = {'design': report['design'], 'metal': metal}
            if target_id is not None:
                meta['inner_diameter_mm'] = target_id
            if cast and cast.get('min_wall_mm') is not None:
                meta['min_wall_mm'] = cast['min_wall_mm']
            files = job.run('export', _export, job_dir, mesh, stones, meta)
        report['output'] = {'faces': len(mesh.faces), 'watertight': bool(mesh.is_watertight),
                            'volume_mm3': round(float(mesh.volume), 3) if mesh.is_watertight else None,
                            'extents_mm': np.round(mesh.extents, 3).tolist()}
        report['status'] = summarise(job.steps)
        return {'mesh': mesh, 'stones': stones, 'report': report, 'files': files}
    except Exception:
        report['status'] = 'failed'
        raise
    finally:
        if job_dir is not None:
            job_dir.mkdir(parents=True, exist_ok=True)
            (job_dir / 'job_report.json').write_text(json.dumps(report, indent=1, default=_jsonable))


def summarise(steps):
    """'ok' when every step ran; 'partial' when a step was skipped for a missing module."""
    return 'partial' if any(s['status'] == 'skipped' and 'not merged' in str(s['report']) for s in steps) else 'ok'


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser(description='Run the Phase 1 pipeline on one ring STL.')
    ap.add_argument('stl')
    ap.add_argument('--us', type=float, help='target US ring size (default: keep the size)')
    ap.add_argument('--metal', default='gold_18k_yellow')
    ap.add_argument('--floor', action='store_true', help='remove photo-floor sheets (Tripo meshes)')
    ap.add_argument('--out', default='job')
    a = ap.parse_args()
    r = build_ring(a.stl, a.us, a.metal, job_dir=a.out, floor=a.floor)
    print(json.dumps({k: v for k, v in r['report'].items() if k != 'steps'} |
                     {'steps': [(s['step'], s['status']) for s in r['report']['steps']]}, indent=1, default=_jsonable))
