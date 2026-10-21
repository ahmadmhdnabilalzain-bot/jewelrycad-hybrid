"""Verify engine/finish.py on a cached Tripo mesh (#197 done-criteria), 0 Tripo credits:

    uv run python analysis/finish/verify.py NAME GLB PHOTO SYMMETRY OUT_DIR [--render]

1. prep.prepare: the mesh finish.apply receives in the job (repaired, ring frame at US 7);
2. finish.apply(mesh, {symmetry, ring}) with its castability guard and the metrics before/after;
3. castability before/after (engine/castability.py: verdict, every check, thinnest wall);
4. judge: geometry (judge.compare_features, finished vs input: the design must not change) and the photo
   silhouette (judge.silhouette_match: IoU before/after). The vision rubric is scored on the renders and recorded
   in analysis/finish/judgments.json (ledger #35: Claude-session judgments recorded as data);
5. --render: Blender Cycles renders before/after (engine/render.py, same views), the before/after evidence.
Writes OUT_DIR/NAME.json, NAME_in.stl, NAME_finished.stl and OUT_DIR/renders/NAME/{before,after}/*.png.
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'engine'))
sys.path.insert(0, str(ROOT / 'analysis' / 'finish'))
import numpy as np  # noqa: E402

import finish  # noqa: E402
import judge as J  # noqa: E402
import prep  # noqa: E402

VIEWS = ['hero', 'three_quarter_left', 'front', 'low_hero']


def compare_images(rdir, img_dir, name):
    """Before | after side by side per view (1600 px wide JPG) and a 2x close-up of the centre (the surface)."""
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
    name, glb, photo, sym, out = argv[:5]
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    t = time.time()
    m, info = prep.prepare(glb)
    m.export(out / f'{name}_in.stl')
    spec = {'symmetry': None if sym == '-' else sym, 'ring': info['ring']}
    fin, rep = finish.apply(m, spec, check_castability=True, measure=True)
    fin.export(out / f'{name}_finished.stl')
    row = {'name': name, 'glb': Path(glb).name, 'prep': info, 'spec': spec, 'finish': rep}
    # judge: the design must stay the same (geometry), and the photo silhouette must not get worse
    fa, fb = J.geometry_features(m), J.geometry_features(fin)
    g = J.compare_features(fb, fa)
    rgb, alpha = J.load_rgb(photo)
    mask = J.object_mask(rgb, alpha)
    sa, sb = J.silhouette_match(m, mask), J.silhouette_match(fin, mask)
    row['judge'] = {'geometry_finished_vs_input': {'verdict': g.verdict, 'score': g.score, 'scores': g.scores},
                    'silhouette_iou_before': round(float(sa['iou']), 4), 'silhouette_iou_after': round(float(sb['iou']), 4)}
    if render:
        import render as R
        for tag, mesh in (('before', m), ('after', fin)):
            job = R.RenderJob(mesh, [], 'gold_yellow', kind='ring' if info['ring'] else None, preset='final',
                              views=VIEWS, name=f'{name}_{tag}')
            rr = R.render(job, out / 'renders' / name / tag)
            row.setdefault('renders', {})[tag] = [{'view': v['view'], 'png': v['png'], 'verdict': v.get('verdict')}
                                                 for v in rr['views']]
        row['images'] = compare_images(out / 'renders' / name, out / 'img', name)
    row['seconds'] = round(time.time() - t, 1)
    (out / f'{name}.json').write_text(json.dumps(row, indent=1, default=lambda o: o.tolist() if isinstance(o, np.ndarray) else str(o)))
    print(json.dumps({k: row[k] for k in ('name', 'prep', 'judge', 'seconds')}, default=str))
    print(json.dumps({k: rep.get(k) for k in ('applied', 'why', 'grade_before', 'grade_after', 'castability',
                                              'volume_change')}, default=str))


if __name__ == '__main__':
    main()
