"""Open and non-circular shanks (issue #70): resize real pieces and synthetic families, check ID, rigidity, gap,
bodies and castability.

usage: uv run python analysis/open_shanks/run.py <data_dir> [piece ...]
  <data_dir>/rings: `1 (190).stl`, `1 (193).stl`, R46/01.stl, R46/02.stl (release training-data-v1,
                    training_originals.zip; R46 is the R46.zip inside it)
  <data_dir>/bench: CB01/CB02/CB03/CB09/CB21_repaired.stl (release bench-complex-v1, bench_repaired_stl.zip;
                    the cached Tripo meshes at their nominal benchmark size: no new Tripo credits)
  pieces: any of PIECES, 'synth' (every family) or 'synth_<family>' (default: all). Each piece writes analysis/open_shanks/results/<piece>.json
  and <piece>_overlay.png. Run in the cloud, not on a laptop.

Per piece and size (rings US 5/7/9/12; the cuff: wrists 150/165/180 mm):
- the family (classify_shank), rigid sectors, the measured ID and its error (target ±0.05)
- head unchanged: max |v_out - v_in - lift x dir| over every rigid-sector vertex (an exact translation)
- the open gap (end_gap) before and after; solid bodies before and after (must not grow)
- watertight (manifold3d accepts every shell) and castability.analyse verdict before and after
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'engine'))
import castability as C  # noqa: E402
import repair as RP  # noqa: E402
import shank as S  # noqa: E402

OUT = Path(__file__).resolve().parent / 'results'
US = (5, 7, 9, 12)
WRISTS = (150, 165, 180)
# piece: (files, category, DesignSpec shank.style, shank.open)
PIECES = {
    'B190': (['rings/1 (190).stl'], 'ring', None, False),
    'B193': (['rings/1 (193).stl'], 'ring', None, False),
    'R46_shank': (['rings/R46/01.stl'], 'ring', 'shank.split', True),
    'R46_assembled': (['rings/R46/01.stl', 'rings/R46/02.stl'], 'ring', 'shank.split', True),
    'CB01': (['bench/CB01_repaired.stl'], 'ring', 'shank.bypass', True),
    'CB02': (['bench/CB02_repaired.stl'], 'ring', None, True),
    'CB03': (['bench/CB03_repaired.stl'], 'ring', 'shank.bypass', True),
    'CB09': (['bench/CB09_repaired.stl'], 'ring', None, True),
    'CB21': (['bench/CB21_repaired.stl'], 'cuff', None, True),
}
SYNTH = ('bypass', 'coil', 'between', 'open', 'split', 'double', 'cuff')


def load(paths):
    ms = []
    for p in paths:
        m = trimesh.load(p, force='mesh')
        if m.extents.max() < 8:
            m.apply_scale(10)
        ms.append(m)
    return trimesh.util.concatenate(ms) if len(ms) > 1 else ms[0]


def manifold_ok(m):
    try:
        S.union(m.split(only_watertight=False))
        return True
    except Exception:
        return False


def cast(m, kind):
    t0 = time.time()
    try:
        rep, _ = C.analyse(np.asarray(m.triangles, np.float64), kind=kind, scale=1.0, max_points=1_000_000)
    except Exception as e:  # noqa: BLE001
        return {'verdict': 'error', 'error': repr(e)[:200]}
    fails = {k: v.get('reasons', [])[:3] for k, v in rep.get('checks', {}).items() if v.get('verdict') == 'fail'}
    return {'verdict': rep['verdict'], 'checks': {k: v.get('verdict') for k, v in rep.get('checks', {}).items()},
            'fail_reasons': fails, 'seconds': round(time.time() - t0, 1)}


def rigid_error(m, out):
    md = out.metadata['resize']
    V0, V1 = np.asarray(m.vertices), np.asarray(out.vertices)
    if 'rigid_masks' in md:
        errs = [np.abs(V1[k] - V0[k] - L * np.asarray(d)).max() for k, L, d in
                zip(md['rigid_masks'], md['lifts'], md['sector_dirs']) if k.any()]
        n = int(sum(k.sum() for k in md['rigid_masks']))
    else:  # closed ring through resize_exact: one rigid head
        k = md['head_vertex_mask']
        errs = [np.abs(V1[k] - V0[k] - md['lift'] * np.asarray(md['head_dir'])).max()] if k.any() else []
        n = int(k.sum())
    return (float(max(errs)) if errs else None), n


def overlay(name, m, outs, hole, path):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    a, h = hole.axis, hole.head
    s = np.cross(a, h)
    fig, ax = plt.subplots(1, 2, figsize=(11, 5.5))
    cols = ['k', 'tab:blue', 'tab:green', 'tab:orange', 'tab:red']
    items = [('input', m, None)] + outs
    for (lab, mm, md), c in zip(items, cols):
        P = trimesh.sample.sample_surface(mm, 30_000, seed=0)[0] - hole.center
        ax[0].scatter(P @ s, P @ h, s=0.03, c=c, label=lab)
        ax[1].scatter(P @ a, P @ h, s=0.03, c=c)
        if md is not None:
            for k in md.get('rigid_masks', [md.get('head_vertex_mask')]):
                if k is not None and k.any():
                    Q = np.asarray(mm.vertices)[k][::max(1, k.sum() // 3000)] - hole.center
                    ax[0].scatter(Q @ s, Q @ h, s=0.3, c='red', alpha=0.15)
    for x in ax:
        x.set_aspect('equal')
    ax[0].set_title(f'{name}: along the finger axis (red = rigid sectors)')
    ax[1].set_title('side')
    ax[0].legend(markerscale=40, fontsize=8, loc='lower right')
    plt.tight_layout()
    plt.savefig(path, dpi=70)
    plt.close(fig)


def run_piece(name, m, category, style, open_, kind):
    rng = S.id_range_for(category)
    t0 = time.time()
    repaired = not manifold_ok(m)
    if repaired:  # designer files with open half-shank shells: the pipeline's repair step comes first (floor off)
        m, _ = RP.repair(m, floor=False)
    hole = S.find_finger_hole(m, id_range=rng)
    prof = S.shank_profile(m, hole)
    cls = S.classify_shank(m, hole, prof, style=style, open_=open_, category=category)
    sectors, tb = S.detect_sectors(m, hole, prof)
    ins = S.measure_inner(m, id_range=rng) if category == 'cuff' else None
    aspect = ins['major_mm'] / ins['minor_mm'] if ins else 1.0
    # a cuff's oval: how far two independent fits of the SAME input disagree (sampled surface vs vertices)
    fit_spread = (abs(ins['minor_mm'] - S.measure_inner(m, id_range=rng, vertices_only=True)['minor_mm'])
                  if ins else None)
    row = {'piece': name, 'category': category, 'repaired': repaired, 'faces': len(m.faces), 'id_mm': round(S.piece_size(m, category), 4),
           'us': round(S.id_to_us(hole.id_mm), 2) if category == 'ring' else None, 'family': cls['family'],
           'gap_deg': cls['gap_deg'], 'overlap_deg': cls['overlap_deg'], 'sectors': sectors, 'section_t': round(tb, 3),
           'gap_mm': S.end_gap(m, hole, prof), 'manifold_in': manifold_ok(m), 'bodies_in': len(S.solid_bodies(m)),
           'aspect': round(aspect, 3), 'cuff_fit_spread_mm': fit_spread, 'cast_in': cast(m, kind), 'sizes': []}
    print(name, {k: v for k, v in row.items() if k != 'sizes'}, flush=True)
    targets = ([(f'wrist {w}', S.cuff_target_id(w, aspect)) for w in WRISTS] if category == 'cuff'
               else [(f'US {u}', S.ring_size_to_id(us=u)) for u in US])
    outs = []
    for lab, tgt in targets:
        t1 = time.time()
        try:
            out = S.resize_shank(m, tgt, category=category, style=style, open_=open_)
        except Exception as e:  # noqa: BLE001
            row['sizes'].append({'size': lab, 'target': tgt, 'error': repr(e)[:300]})
            print(' ', lab, 'ERROR', e, flush=True)
            continue
        md = out.metadata['resize']
        rerr, nrig = rigid_error(m, out)
        r = {'size': lab, 'target': round(tgt, 4), 'measured': round(md['id_measured'], 4),
             'err': round(md['id_measured'] - tgt, 4), 'family': md.get('family'), 'mode': md.get('mode', 'rigid_head'),
             'rigid_vertices': nrig, 'rigid_err_mm': rerr, 'lifts': [round(x, 3) for x in md.get('lifts', [md.get('lift')])],
             'gap_before': md.get('gap_before'), 'gap_after': md.get('gap_after'),
             'bodies_before': md.get('bodies_before'), 'bodies_after': md.get('bodies_after'),
             'iterations': md['iterations'], 'manifold_out': manifold_ok(out), 'cast_out': cast(out, kind),
             'seconds': round(time.time() - t1, 1)}
        if category == 'cuff':
            mi = S.measure_inner(out, id_range=rng)
            r['inner_major_minor'] = [round(mi['major_mm'], 3), round(mi['minor_mm'], 3)]  # a fresh, independent fit
        row['sizes'].append(r)
        outs.append((lab, out, md))
        print(' ', {k: v for k, v in r.items() if k not in ('iterations',)}, flush=True)
    overlay(name, m, outs[::max(1, len(outs) // 3)] if len(outs) > 4 else outs, hole, OUT / f'{name}_overlay.png')
    row['seconds'] = round(time.time() - t0, 1)
    return row


def main(argv):
    data = Path(argv[0])
    want = argv[1:] or list(PIECES) + ['synth']
    OUT.mkdir(parents=True, exist_ok=True)
    for name in want:
        if name.startswith('synth'):
            for fam in (SYNTH if name == 'synth' else [name.split('_', 1)[1]]):
                cat = 'cuff' if fam == 'cuff' else 'ring'
                d = S.cuff_target_id(165, 1.2) if cat == 'cuff' else S.ring_size_to_id(us=7)
                kw = dict(width=8.0, thick=2.0, terminal_r=5.0) if cat == 'cuff' else {}
                m = S.make_open_shank(d, fam, **kw)
                row = run_piece(f'synth_{fam}', m, cat, None, fam in ('open', 'between', 'cuff'),
                                None if cat == 'cuff' else 'ring')
                (OUT / f'synth_{fam}.json').write_text(json.dumps(row, indent=1, default=str))
            continue
        files, cat, style, open_ = PIECES[name]
        m = load([data / f for f in files])
        row = run_piece(name, m, cat, style, open_, None if cat == 'cuff' else 'ring')
        (OUT / f'{name}.json').write_text(json.dumps(row, indent=1, default=str))


if __name__ == '__main__':
    main(sys.argv[1:])
