"""The track D proof (#291) on one cached Tripo mesh, 0 Tripo credits:

    uv run python analysis/sculpt/run.py NAME GLB PHOTO SYMMETRY OUT_DIR [--designer STL] [--render] [--prepped PLY]

1. analysis/finish/prep.prepare: the reference the job hands to the sculpt (repaired, ring frame at US 7);
2. engine/cad/sculpt.Sculpt: fit + build → the figure Part (a Catmull-Clark surface with regenerated relief);
3. finish_metrics (ledger #54) on the raw reference, the sculpt and the designer's file of the same design;
   castability (engine/castability.py) on the reference and the sculpt;
4. --render: Blender Cycles renders of the reference, the sculpt and the designer file from the same views, put
   side by side beside the photo, plus 100 % detail crops.
Writes OUT_DIR/NAME.json, NAME_sculpt.stl and OUT_DIR/img/NAME_*.jpg.
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'engine'))
sys.path.insert(0, str(ROOT / 'analysis' / 'finish'))
sys.path.insert(0, str(ROOT / 'analysis' / 'sculpt'))
import numpy as np  # noqa: E402
import trimesh  # noqa: E402

VIEWS = ['hero', 'three_quarter_left', 'side']
METRICS = ('surface_noise_um', 'surface_noise_p90_um', 'normal_jitter_deg', 'edge_crispness', 'crisp_edge_share',
           'smooth_share', 'sharp_edge_share', 'repeated_count', 'repeated_size_cv', 'repeated_spacing_cv',
           'symmetry_score', 'symmetry_error_mm', 'faces', 'area_mm2')


def metrics(mesh, ring):
    import finish_metrics as FM
    m = FM.measure(mesh, ring=ring, parts=("surface", "caps", "symmetry"))
    return {k: m.get(k) for k in METRICS} | {"house": FM.house_level(m)["failing"]}


def cast(mesh, ring):
    import castability as C
    rep, _ = C.analyse(np.asarray(mesh.triangles, np.float64), kind="ring" if ring else None, scale=1.0)
    th = ((rep.get("checks", {}).get("thickness", {}) or {}).get("thickness_mm") or {})
    return {"verdict": rep.get("verdict"), "checks": {k: (v or {}).get("verdict") for k, v in rep.get("checks", {}).items()},
            "thickness_p1_mm": th.get("p1"), "volume_mm3": rep.get("volume_mm3")}


def label(img, text):
    from PIL import ImageDraw, ImageFont
    d = ImageDraw.Draw(img)
    try:
        f = ImageFont.truetype("DejaVuSans.ttf", max(18, img.size[0] // 28))
    except OSError:
        f = ImageFont.load_default()
    d.rectangle((0, 0, img.size[0], img.size[0] // 16), fill=(255, 255, 255))
    d.text((12, 6), text, fill=(30, 30, 30), font=f)
    return img


def metal_window(im, frac=0.25):
    """The (w·frac)² window of a render with the most metal in it (renders are on black or white)."""
    a = np.asarray(im.convert('L'), float)
    bg = a[:8, :8].mean()
    m = (np.abs(a - bg) > 25).astype(float)
    k = int(im.size[0] * frac)
    ii = np.pad(m.cumsum(0).cumsum(1), ((1, 0), (1, 0)))
    s = ii[k:, k:] - ii[:-k, k:] - ii[k:, :-k] + ii[:-k, :-k]
    y, x = np.unravel_index(np.argmax(s), s.shape)
    return (int(x), int(y), int(x) + k, int(y) + k)


def sheets(name, photo, rdir: Path, img_dir: Path, cols):
    """Per view: photo | each column's render, labelled; and a 100 % crop of the centre of each render."""
    from PIL import Image
    img_dir.mkdir(parents=True, exist_ok=True)
    out = []
    P = Image.open(photo).convert('RGB') if photo and Path(photo).exists() else None
    for v in VIEWS:
        ims = [(c, rdir / c / f'{v}.png') for c in cols]
        ims = [(c, Image.open(p).convert('RGB')) for c, p in ims if p.exists()]
        if not ims:
            continue
        w, h = ims[0][1].size
        tiles = []
        if P is not None:
            pp = P.copy()
            pp.thumbnail((w, h))
            tile = Image.new('RGB', (w, h), 'white')
            tile.paste(pp, ((w - pp.size[0]) // 2, (h - pp.size[1]) // 2))
            tiles.append(label(tile, 'photo'))
        tiles += [label(im.copy(), c) for c, im in ims]
        sheet = Image.new('RGB', (w * len(tiles), h), 'white')
        for i, t in enumerate(tiles):
            sheet.paste(t, (i * w, 0))
        sw = min(3200, sheet.size[0])
        sheet.resize((sw, int(sw * h / sheet.size[0]))).save(img_dir / f'{name}_{v}.jpg', quality=90)
        # 100 %: per render, the quarter-width window holding the most metal, no resampling
        crops = [label(im.crop(metal_window(im)), c) for c, im in ims]
        cw, ch = crops[0].size
        z = Image.new('RGB', (cw * len(crops), ch), 'white')
        for i, c in enumerate(crops):
            z.paste(c, (i * cw, 0))
        z.save(img_dir / f'{name}_{v}_crop100.jpg', quality=92)
        out += [f'{name}_{v}.jpg', f'{name}_{v}_crop100.jpg']
    return out


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    opts = {}
    for k in ('--designer', '--prepped', '--preset'):
        if k in argv:
            i = argv.index(k)
            opts[k] = argv[i + 1]
            del argv[i:i + 2]
    render = '--render' in argv
    argv = [a for a in argv if a != '--render']
    name, glb, photo, sym, out = argv[:5]
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    t = time.time()
    if '--prepped' in opts:
        ref = trimesh.load(opts['--prepped'], process=False)
        info = {'ring': name != 'dragon', 'prepped': opts['--prepped']}
    else:
        import prep
        ref, info = prep.prepare(glb)
    ring = bool(info.get('ring', True))
    import zones
    from cad import sculpt as S
    from cad.sculpt import Ref
    sc = S.Sculpt()
    params = sc.fit(Ref(spec={'symmetry': None if sym == '-' else sym}, mesh=ref, photo=photo,
                        id_mm=17.3 if ring else None), {'ring': ring, 'relief': zones.ZONES.get(name, [])})
    [part] = sc.build(params)
    mo = part.shape.to_mesh()
    sculpt = trimesh.Trimesh(np.asarray(mo.vert_properties)[:, :3], np.asarray(mo.tri_verts), process=False)
    sculpt.export(out / f'{name}_sculpt.stl')
    row = {'name': name, 'glb': Path(glb).name, 'prep': info, 'symmetry': sym, 'sculpt': part.meta,
           'sculpt_seconds': round(time.time() - t, 1)}
    designer = None
    if '--designer' in opts:
        import finish_metrics as FM
        designer = FM.load(opts['--designer'])
    row['metrics'] = {'tripo': metrics(ref, ring), 'sculpt': metrics(sculpt, ring)}
    if designer is not None:
        row['metrics']['designer'] = metrics(designer, ring)
    row['castability'] = {'tripo': cast(ref, ring), 'sculpt': cast(sculpt, ring)}
    if render:
        import render as R
        cols = [('tripo (raw reference)', ref), ('sculpt (track D)', sculpt)]
        if designer is not None:
            cols.append(('designer file', designer))
        for tag, mesh in cols:
            job = R.RenderJob(mesh, [], 'gold_18k_yellow', kind='ring' if ring else None,
                              preset=opts.get('--preset', 'final'), views=VIEWS, name=f'{name}_{tag.split()[0]}')
            rr = R.render(job, out / 'renders' / name / tag)
            row.setdefault('renders', {})[tag] = [{'view': v['view'], 'verdict': v.get('verdict')} for v in rr['views']]
        row['images'] = sheets(name, photo, out / 'renders' / name, out / 'img', [c for c, _ in cols])
    row['seconds'] = round(time.time() - t, 1)
    (out / f'{name}.json').write_text(json.dumps(row, indent=1, default=lambda o: o.tolist()
                                                 if isinstance(o, np.ndarray) else str(o)))
    print(json.dumps({k: row[k] for k in ('name', 'metrics', 'castability', 'seconds')}, default=str))


if __name__ == '__main__':
    main()
