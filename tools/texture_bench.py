"""Texture and engraving bench (#141 texture.surface, #143 engraving.groove) on the cached Tripo meshes, 0 credits.

    uv run python tools/texture_bench.py NAME GLB OUT_DIR [--reading bench|understanding] [--render]

1. The mesh the job's texture step would receive: analysis/finish/prep.prepare (job.load_glb, job.step_repair, the
   ring frame with the bore at US 7, the same frame #197's finish bench uses), then finish.apply (#197).
2. The plan from the design's recorded reading (texture.plan_from_spec; signets: texture.apply_signet), exactly as
   the job hook `texture.step_texture` makes it: nothing is tuned per design here.
3. Before / after: a closed valid solid (manifold3d), castability.analyse (verdict and the failing checks), the ring
   ID (shank.measure_id, rings), the 18k grams, and the texture read back from the mesh (texture.measure: depth,
   stroke widths, webs). With --render: Blender renders before | after from the same views (engine/render.py), and
   a 2× crop of each view's centre, so the surface can be looked at.
Writes OUT_DIR/NAME.json, NAME_in.stl, NAME_textured.stl, OUT_DIR/img/NAME_*.jpg.
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'engine'), str(ROOT / 'tools'), str(ROOT / 'analysis' / 'finish')]
import numpy as np  # noqa: E402

import texture as T  # noqa: E402

VIEWS = ['hero', 'three_quarter_left', 'front', 'low_hero']
GOLD_18K = 15.5e-3  # g/mm³ (18k yellow, engine/weight.py's density order)


def reading(name: str, kind: str) -> dict:
    import launch_gate as G
    return G.readings_for(name, kind)[name]['spec']


def stats(mesh, ring: bool) -> dict:
    import castability as C
    out = {'solid': T.solid_ok(mesh), 'faces': int(len(mesh.faces))}
    if out['solid']:
        out['volume_mm3'] = round(float(abs(mesh.volume)), 2)
        out['grams_18k'] = round(out['volume_mm3'] * GOLD_18K, 2)
    try:
        rep, _ = C.analyse(np.asarray(mesh.triangles, np.float64), kind='ring' if ring else 'other', scale=1.0)
        out['castability'] = rep.get('verdict')
        out['castability_failing'] = [k for k, v in (rep.get('checks') or {}).items()
                                      if isinstance(v, dict) and v.get('verdict') == 'fail']
        th = ((rep.get('checks') or {}).get('thickness') or {}).get('thickness_mm') or {}
        out['wall_p1_mm'] = th.get('p1')
    except Exception as e:  # reported, never hidden
        out['castability'] = f'error: {type(e).__name__}: {e}'
    if ring:
        try:
            import shank as S
            out['ring_id_mm'] = round(float(S.measure_id(mesh)), 4)
        except Exception as e:
            out['ring_id_mm'] = f'error: {type(e).__name__}: {e}'
    return out


def side_by_side(rdir: Path, img_dir: Path, name: str) -> list:
    from PIL import Image
    img_dir.mkdir(parents=True, exist_ok=True)
    out = []
    for v in VIEWS:
        a, b = rdir / 'before' / f'{v}.png', rdir / 'after' / f'{v}.png'
        if not (a.exists() and b.exists()):
            continue
        A, B = Image.open(a).convert('RGB'), Image.open(b).convert('RGB')
        w, h = A.size
        side = Image.new('RGB', (2 * w, h), 'white')
        side.paste(A, (0, 0))
        side.paste(B, (w, 0))
        side.resize((1600, int(1600 * h / (2 * w)))).save(img_dir / f'{name}_{v}.jpg', quality=88)
        box = (w // 4, h // 4, 3 * w // 4, 3 * h // 4)
        zoom = Image.new('RGB', (w, h // 2), 'white')
        zoom.paste(A.crop(box), (0, 0))
        zoom.paste(B.crop(box), (w // 2, 0))
        zoom.resize((1600, 800)).save(img_dir / f'{name}_{v}_zoom.jpg', quality=88)
        out += [f'{name}_{v}.jpg', f'{name}_{v}_zoom.jpg']
    return out


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    render = '--render' in argv
    argv = [a for a in argv if a != '--render']
    kind = 'bench'
    if '--reading' in argv:
        i = argv.index('--reading')
        kind = argv[i + 1]
        del argv[i:i + 2]
    name, glb, out = argv[:3]
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    import prep
    m, info = prep.prepare(glb)
    ring = bool(info['ring'])
    # the surface the job's texture step receives: #197's house finish first (polish, crisp detail, even beads)
    import finish
    try:
        fin, frep = finish.apply(m, {'symmetry': None, 'ring': ring}, check_castability=True, measure=False)
        info['finish'] = {k: frep.get(k) for k in ('applied', 'why', 'castability', 'volume_change')}
        m = fin
    except Exception as e:  # reported; the bench then textures the repaired mesh
        info['finish'] = f'error: {type(e).__name__}: {e}'
    m.export(out / f'{name}_in.stl')
    spec = reading(name, kind)
    row = {'name': name, 'glb': Path(glb).name, 'prep': info, 'reading': kind,
           'spec': {k: spec.get(k) for k in ('piece', 'techniques', 'motifs', 'metal', 'notes')},
           'plan': [{k: v for k, v in ly.items() if k != 'polylines'} for ly in T.plan_from_spec(spec, ring)]}
    row['before'] = stats(m, ring)
    t = time.time()
    tx, rep = T.step_texture(m, spec, prep.US7_MM if ring else None)   # with its castability guard
    row['texture'] = rep
    row['texture_seconds'] = round(time.time() - t, 1)
    changed = tx is not m
    row['changed'] = changed
    if changed:
        tx.export(out / f'{name}_textured.stl')
        row['after'] = stats(tx, ring)
        h = tx.metadata.get('texture_h')
        if h is not None and len(h) == len(tx.vertices):   # the band textures: read the cut back from the mesh
            V = np.asarray(tx.vertices)
            chart = T.BandChart(radius=float(np.percentile(np.hypot(V[:, 0], V[:, 2]), 90))) if ring \
                else T.bangle_chart(tx)
            row['measured'] = T.measure(T.base_of(tx), tx, chart, weight=(np.abs(h) > 0.01).astype(float))
    if render:
        import render as R
        rows = {}
        for tag, mesh in (('before', m), ('after', tx)):
            job = R.RenderJob(mesh, [], 'gold_yellow', kind='ring' if ring else None, preset='final', views=VIEWS,
                              name=f'{name}_{tag}')
            rr = R.render(job, out / 'renders' / name / tag)
            rows[tag] = [{'view': v['view'], 'png': v['png'], 'verdict': v.get('verdict')} for v in rr['views']]
        row['renders'] = rows
        row['images'] = side_by_side(out / 'renders' / name, out / 'img', name)
    row['seconds'] = round(time.time() - t0, 1)
    (out / f'{name}.json').write_text(json.dumps(row, indent=1, default=lambda o: o.tolist()
                                                 if isinstance(o, np.ndarray) else str(o)))
    print(json.dumps({k: row.get(k) for k in ('name', 'plan', 'before', 'after', 'changed', 'measured', 'seconds')},
                     default=str))


if __name__ == '__main__':
    main()
