"""Phase 4 reveal + part-level score: the engine's CAST PARTS vs the sealed designer target (H4, H5, H7).

usage: uv run python tools/score_parts.py [--only H4] [--gen phase4/generated]
Run ONLY by the phase0 workflow's `score-parts` stage, after analysis/phase4/holdout_generate.py has put
H4/H5/H7_cast.stl on release phase4-nonring (blind protocol: it refuses to run if any is missing).

Why part-level (analysis/PHASE0_RESULTS.md §4): the photo shows the assembled piece (chain, hooks, the whole
bracelet) while the designer STL holds only the cast parts, laid out flat. So the engine's cast parts are compared
with the target's cast parts:
  - parts: how many separate cast bodies each side has (debris < 2 % of the largest body ignored);
  - size (real mm, no rescaling): sorted extents and volume of the main part, ours / target;
  - shape: the main part aligned after matching its RMS size to the target (PCA + 24 flips + ICP, as Phase 0),
    chamfer and F-scores in mm; plus the same at real size (no rescale) when the sizes agree within 25 %.
"""
import json
import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
import score_phase0 as S0  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
IDS = ('H4', 'H5', 'H7')
N = 60000
PHASE0 = {'H4': {'chamfer_mm': 1.81, 'f@0.5': 0.19, 'f@1.0': 0.33}, 'H5': {'chamfer_mm': 2.62, 'f@0.5': 0.10, 'f@1.0': 0.22},
          'H7': {'chamfer_mm': 0.98, 'f@0.5': 0.25, 'f@1.0': 0.50}}  # whole AI piece vs target (PHASE0_RESULTS.md)


def bodies(mesh, keep=0.02):
    """Closed bodies of a mesh (shells unioned with manifold3d), largest first, debris dropped."""
    parts = mesh.split(only_watertight=False)
    mans, opened = [], []
    for p in parts:
        man = m3d.Manifold(m3d.Mesh(vert_properties=np.asarray(p.vertices, np.float32),
                                    tri_verts=np.asarray(p.faces, np.uint32)))
        if man.status() == m3d.Error.NoError and man.volume() > 1e-6:
            mans.append(man)
        else:
            opened.append(p)
    u = m3d.Manifold.batch_boolean(mans, m3d.OpType.Add) if mans else m3d.Manifold()
    out = sorted(u.decompose(), key=lambda b: -b.volume())
    if not out:
        return [], len(opened)
    return [b for b in out if b.volume() >= keep * out[0].volume()], len(opened)


def tm(man):
    mm = man.to_mesh()
    return trimesh.Trimesh(np.asarray(mm.vert_properties)[:, :3], np.asarray(mm.tri_verts), process=False)


def compare(ours, target):
    """Main-part comparison: size ratios at real scale, then shape after RMS matching (Phase 0 method)."""
    a_m, b_m = tm(ours), tm(target)
    ea, eb = np.sort(a_m.extents), np.sort(b_m.extents)
    a = trimesh.sample.sample_surface(a_m, N, seed=0)[0]
    b = trimesh.sample.sample_surface(b_m, N, seed=0)[0]
    rms = lambda p: np.sqrt(((p - p.mean(0)) ** 2).sum(1).mean())  # noqa: E731
    k = rms(b) / rms(a)
    shaped, _ = S0.align(a * k, b)
    res = {'ours_extents_mm': np.round(ea, 2).tolist(), 'target_extents_mm': np.round(eb, 2).tolist(),
           'extent_ratio': np.round(ea / eb, 3).tolist(), 'size_ratio_rms': round(float(1 / k), 3),
           'volume_ratio': round(float(ours.volume() / target.volume()), 3),
           'ours_volume_mm3': round(ours.volume(), 1), 'target_volume_mm3': round(target.volume(), 1),
           'shape': S0.score(shaped, b)}
    if 0.75 < 1 / k < 1.25:
        real, _ = S0.align(a, b)
        res['real_size'] = S0.score(real, b)
    return res, shaped, b


def run(hid, gen):
    ours_mesh = trimesh.load(gen / f'{hid}_cast.stl', force='mesh')
    tg = S0.load_target(S0.TARGET[hid])
    ob, _ = bodies(ours_mesh)
    tb, t_open = bodies(tg)
    res = {'id': hid, 'ours_parts': len(ob), 'target_parts': len(tb), 'target_open_shells': t_open,
           'ours_part_volumes': [round(b.volume(), 1) for b in ob],
           'target_part_volumes': [round(b.volume(), 1) for b in tb[:12]],
           'target_extents_mm': np.round(tg.extents, 2).tolist(), 'phase0_whole_piece': PHASE0.get(hid)}
    main, a, b = compare(ob[0], tb[0])
    res['main_part'] = main
    # every one of our parts against its best-matching target part (by RMS size)
    pairs = []
    for i, o in enumerate(ob[:6]):
        so = np.sort(tm(o).extents)
        j = int(np.argmin([np.abs(np.log(np.sort(tm(t).extents) / so)).sum() for t in tb[:12]]))
        r, _, _ = compare(o, tb[j])
        pairs.append({'ours': i, 'target': j, 'extent_ratio': r['extent_ratio'], 'volume_ratio': r['volume_ratio'],
                      'chamfer_mm': r['shape']['chamfer_mm'], 'f@0.5': r['shape']['f@0.5'], 'f@1.0': r['shape']['f@1.0']})
    res['part_pairs'] = pairs
    out = ROOT / 'phase4' / 'scores_parts'
    out.mkdir(parents=True, exist_ok=True)
    S0.overlay(a, b, out / f'{hid}_parts_overlay.png',
               f"{hid} cast parts: chamfer {main['shape']['chamfer_mm']} mm, F@0.5 {main['shape']['f@0.5']}, "
               f"size ×{main['size_ratio_rms']}")
    (out / f'{hid}.json').write_text(json.dumps(res, indent=1))
    print(json.dumps(res), flush=True)
    return res


if __name__ == '__main__':
    args = sys.argv[1:]
    only = args[args.index('--only') + 1] if '--only' in args else None
    gen = Path(args[args.index('--gen') + 1]) if '--gen' in args else ROOT / 'phase4' / 'generated'
    missing = [h for h in IDS if not (gen / f'{h}_cast.stl').exists()]
    if missing:  # no target is revealed until all three cast-part sets exist
        sys.exit(f'blind protocol: generate first; missing {missing}')
    for h in ([only] if only else IDS):
        run(h, gen)
