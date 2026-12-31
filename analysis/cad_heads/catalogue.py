"""Catalogue sheet of the heads library (engine/cad/heads.py, full-CAD track B, issue #289).

Every variant is built from exact CAD, mounted on a plain US 7 band (shank.make_shank_solid, classic) with its basket
foot sunk 0.15 into the shank top (CONVENTIONS §1), elongated cuts north-south, and rendered in Blender (one hero view
per variant, both options: with stones and metal only), then laid out on one labelled sheet.

    uv run python analysis/cad_heads/catalogue.py <out dir> [--only name,name] [--preset preview|final] [--metal-only]
        [--closeup]   (the head alone, table to the camera, filling the frame: claws, beads and seats at detail scale)
        [--bar]       (track B's B7 sheet: every head family of tools/track_b_bar.py x every cut, medium size, on a band)
"""
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'engine'))
import render as R  # noqa: E402
import seats  # noqa: E402
import shank  # noqa: E402
from cad import heads as H  # noqa: E402
from cad.types import Assembly, Part  # noqa: E402

ID_MM = 17.3  # US 7
SINK = seats.RULES['sink']


def band(width=2.2, thickness=1.7):
    return Part('band', 'shank', shank.make_shank_solid(ID_MM, 'classic', width_bottom=width, thickness_bottom=thickness,
                                                       width_top=width, thickness_top=thickness,
                                                       open_top_angle_deg=0.0))


def mount(part: Part, foot_z: float, top_t=1.7, foot_half_x: float = 0.0):
    """The head on the band top, length along the finger axis (north-south). The band top falls away from the
    centre (a circle of radius ID/2 + top_t in the ring's XZ plane), so the foot is sunk SINK below the band top at
    its outermost |x| (foot_half_x): every part of the foot meets the band."""
    R_top = ID_MM / 2 + top_t
    z0 = float(np.sqrt(R_top ** 2 - foot_half_x ** 2)) - SINK - foot_z
    return H.place(part, seats.frame_at((0.0, 0.0, z0), (0.0, 0.0, 1.0), (0.0, 1.0, 0.0)))


def foot_x(part: Part) -> float:
    """Half-width across the finger (local y, which becomes the ring's x) of the part's lowest 0.3 mm."""
    m = (seats.cq_to_manifold(part.shape, 0.02, 0.26) if not hasattr(part.shape, 'to_mesh') else part.shape).to_mesh()
    v = np.asarray(m.vert_properties)[:, :3]
    low = v[v[:, 2] <= v[:, 2].min() + 0.3]
    return float(np.abs(low[:, 1]).max())


def variants():
    """(name, label, builder) for every catalogue cell."""
    v = []
    for sh, L, W, kw, lab in [
            ('round', 6.5, 6.5, {}, 'round 1 ct, 4 claws'), ('round', 6.5, 6.5, {'n_claws': 6}, 'round, 6 claws'),
            ('oval', 8, 6, {}, 'oval 8×6, 4 claws'), ('oval', 8, 6, {'n_claws': 6}, 'oval, 6 claws'),
            ('pear', 9, 6, {}, 'pear 9×6, V + 4'), ('marquise', 10, 5, {}, 'marquise 10×5, 2 V + 4'),
            ('cushion', 7, 6, {'double': True}, 'cushion 7×6, double claws'), ('emerald', 8, 6, {}, 'emerald 8×6, tabs'),
            ('princess', 5.5, 5.5, {}, 'princess 5.5, V corners'), ('radiant', 7, 5.5, {}, 'radiant 7×5.5'),
            ('asscher', 6, 6, {}, 'asscher 6, tabs')]:
        v.append((f'claw_{sh}_{kw.get("n_claws", "")}{"d" if kw.get("double") else ""}', lab,
                  lambda sh=sh, L=L, W=W, kw=kw: claw_on_band(sh, L, W, kw)))
    v.append(('claw_round_2rails', 'round, basket 2 rails', lambda: claw_on_band('round', 7.0, 7.0, {'rails': 2})))
    v.append(('cathedral_oval', 'oval, cathedral', lambda: claw_on_band('oval', 8, 6, {}, cathedral=True)))
    for sh, L, W in [('round', 6.5, 6.5), ('oval', 8, 6), ('emerald', 8, 6), ('pear', 9, 6)]:
        v.append((f'bezel_{sh}', f'bezel {sh}', lambda sh=sh, L=L, W=W: bezel_on_band(sh, L, W)))
    for sh, L, W, rows, ret in [('round', 6.5, 6.5, 1, 'beads'), ('oval', 8, 6, 1, 'beads'), ('pear', 9, 6, 1, 'claws'),
                                ('cushion', 7, 6, 2, 'beads'), ('emerald', 8, 6, 1, 'beads')]:
        v.append((f'halo_{sh}_{rows}{ret[0]}', f'halo {sh}, {rows} row{"s" if rows > 1 else ""}, {ret}',
                  lambda sh=sh, L=L, W=W, rows=rows, ret=ret: halo_on_band(sh, L, W, rows, ret)))
    v.append(('cluster_w2', 'cluster: 10 ovals, shared claws', cluster_w2))
    v.append(('cluster_flower', 'cluster: 7 rounds (flower)', cluster_flower))
    v.append(('pave_flat', 'pavé field 1.2 mm, beads', pave_on_band))
    v.append(('pave_band', 'pavé band: 3 rows of 1.2 over 140°', lambda: Assembly([
        band(width=4.5, thickness=1.8), H.pave_band(ID_MM, 1.8, 4.5, 140, 1.2, karat=18)])))
    v.append(('eternity', 'eternity: 41 × 1.5, beads', lambda: Assembly([H.pave_band(ID_MM, 1.6, 2.6, 360, 1.5, karat=18)])))
    return v


def bar_variants(size: int = 1):
    """(name, label, builder) for the B7 sheet: the variants tools/track_b_bar.py measures (head family x cut) at
    one size, each built the way the bar builds it and mounted on the band like the cells above."""
    sys.path.insert(0, str(ROOT / 'tools'))
    import track_b_bar as TB
    v = []
    for t in TB.variants(sizes=(size,)):
        fam, sh, L, W = t['family'], t['cut'], t['L'], t['W']
        name, label = f'bar_{fam}_{sh}', f'{fam} {sh} {W:g}' + (f'×{L:g}' if L != W else '')
        if fam == 'claw':
            b = lambda sh=sh, L=L, W=W: claw_on_band(sh, L, W, {})
        elif fam == 'bezel':
            b = lambda sh=sh, L=L, W=W: bezel_on_band(sh, L, W)
        elif fam == 'halo':
            b = lambda sh=sh, L=L, W=W: halo_on_band(sh, L, W, 1, 'beads')
        elif fam == 'cluster':
            def b(sh=sh, L=L, W=W):
                c = H.cluster_head(TB._cluster_spec(sh, L, W), karat=18)
                return Assembly([band(width=2.6), mount(c, -H.HEAD_RULES['plate'], foot_half_x=foot_x(c))])
        elif fam == 'pave':
            def b(W=W):
                p = H.pave_field(max(4.0, 3.5 * W), max(8.0, 6 * W), W, karat=18)
                return Assembly([band(width=2.4), mount(p, -p.meta.get('plate', H.HEAD_RULES['plate']),
                                                        foot_half_x=foot_x(p))])
        else:
            def b(W=W):
                w = max(4.5, 3.2 * W)
                return Assembly([band(width=w, thickness=1.8), H.pave_band(ID_MM, 1.8, w, 140, W, karat=18)])
        v.append((name, label, b))
    return v


def claw_on_band(sh, L, W, kw, cathedral=False):
    head = H.claw_head(sh, L, W, **kw, karat=18)
    fx = foot_x(head)
    parts = [band(), mount(head, head.meta['basket_z'], foot_half_x=fx)]
    if cathedral:
        c = H.cathedral(sh, L, W, shank_w=2.2, shank_top_z=0.0)
        parts.append(mount(c, head.meta['basket_z'], foot_half_x=fx))
    return Assembly(parts)


def bezel_on_band(sh, L, W):
    b = H.bezel_head(sh, L, W, karat=18)
    z = H.girdle_z(sh, W) + H.proportions(sh, W)['girdle'] + H.HEAD_RULES['bezel_lip'] - b.meta['height']
    return Assembly([band(), mount(b, z, foot_half_x=foot_x(b))])


def halo_on_band(sh, L, W, rows, ret):
    head = H.claw_head(sh, L, W, gallery_rail=True, karat=18)
    halo = H.halo_head(sh, L, W, rows=rows, retention=ret, karat=18)
    foot, fx = head.meta['basket_z'], foot_x(head)
    return Assembly([band(), mount(head, foot, foot_half_x=fx), mount(halo, foot, foot_half_x=fx)])


def cluster_w2():
    """W2-style cluster: ten 4×3 ovals in two staggered rows of five, held by shared claws."""
    spec = [{'shape': 'oval', 'L': 4.0, 'W': 3.0, 'x': (i - 2) * 3.2 + (1.6 if r else 0.0), 'y': (-1.9, 1.9)[r],
             'angle': 90.0} for r in (0, 1) for i in range(5)]
    c = H.cluster_head(spec, karat=18)
    return Assembly([band(width=2.6), mount(c, -H.HEAD_RULES['plate'], foot_half_x=foot_x(c))])


def cluster_flower():
    spec = [{'shape': 'round', 'W': 3.0, 'x': 0.0, 'y': 0.0}]
    for k in range(6):
        a = np.radians(60 * k)
        spec.append({'shape': 'round', 'W': 2.7, 'x': 2.95 * np.cos(a), 'y': 2.95 * np.sin(a)})
    c = H.cluster_head(spec, karat=18)
    return Assembly([band(), mount(c, -H.HEAD_RULES['plate'], foot_half_x=foot_x(c))])


def pave_on_band():
    p = H.pave_field(5.0, 10.0, 1.2, karat=18)
    return Assembly([band(width=2.4), mount(p, -p.meta.get('plate', H.HEAD_RULES['plate']), foot_half_x=foot_x(p))])


def render_one(name, asm, out, preset, metal_only=False, closeup=False):
    if closeup:  # the head alone (no band): upright like a pendant, so its thinnest axis (the height) faces the camera
        asm = Assembly([p for p in asm.parts if p.role != 'shank'])
    mesh = asm.to_mesh()
    stones = [] if metal_only else asm.export_stones()
    job = R.RenderJob(mesh, stones, R.metal_key('yellow', '18k'), kind='pendant' if closeup else 'ring', preset=preset,
                      views=['hero'], name=name)
    d = out / (name + ('_metal' if metal_only else '') + ('_close' if closeup else ''))
    R.render(job, d, judge=False)
    return d / 'hero.png', {'faces': len(mesh.faces), 'watertight': bool(mesh.is_watertight),
                            'bodies': len(mesh.split(only_watertight=False)), 'stones': len(asm.stones())}


def sheet(cells, path, cols=4, cell=520):
    from PIL import Image, ImageDraw, ImageFont
    rows = (len(cells) + cols - 1) // cols
    im = Image.new('RGB', (cols * cell, rows * (cell + 40)), 'white')
    dr = ImageDraw.Draw(im)
    try:
        font = ImageFont.truetype('DejaVuSans.ttf', 20)
    except OSError:
        font = ImageFont.load_default()
    for k, (label, png) in enumerate(cells):
        r, c = divmod(k, cols)
        x, y = c * cell, r * (cell + 40)
        if png and Path(png).exists():
            t = Image.open(png).convert('RGBA')
            t.thumbnail((cell, cell))
            bg = Image.new('RGB', t.size, 'white')
            bg.paste(t, mask=t.split()[3])
            im.paste(bg, (x + (cell - t.width) // 2, y + 36))
        dr.text((x + 10, y + 8), label, fill='black', font=font)
    im.save(path, quality=92)


def head_sheet(cells, path, cols=4, cell=520):
    """The heads at detail scale: each hero render cropped to its upper 42 % (where the head stands) and that crop's
    width, squared, padded with the backdrop (a pave band is a ring in itself: kept whole)."""
    from PIL import Image
    crops = []
    for label, png in cells:
        if not png or not Path(png).exists():
            crops.append((label, None))
            continue
        im = Image.open(png).convert('RGBA')
        rgb = np.asarray(im)[..., :3].astype(int)
        bg = tuple(int(v) for v in np.median(rgb[:20, :20].reshape(-1, 3), axis=0))
        ys, xs = np.nonzero(np.abs(rgb - bg).sum(-1) > 40)
        top, h = ys.min(), ys.max() - ys.min()
        head_h = h if 'pave band' in label or 'pave_band' in label else int(0.42 * h)
        cols_on = np.nonzero((np.abs(rgb[top:top + head_h] - bg).sum(-1) > 40).any(0))[0]
        cx, cy = (cols_on.min() + cols_on.max()) / 2, top + head_h / 2
        r = max(cols_on.max() - cols_on.min(), head_h) * 1.08 / 2
        box = tuple(int(v) for v in (cx - r, cy - r, cx + r, cy + r))
        flat = Image.alpha_composite(Image.new('RGBA', im.size, bg + (255,)), im).convert('RGB')
        c = Image.new('RGB', (box[2] - box[0], box[3] - box[1]), bg)
        c.paste(flat.crop((max(0, box[0]), max(0, box[1]), min(im.width, box[2]), min(im.height, box[3]))),
                (max(0, -box[0]), max(0, -box[1])))
        tmp = Path(png).with_name('head.png')
        c.resize((cell, cell), Image.LANCZOS).save(tmp)
        crops.append((label, tmp))
    sheet(crops, path, cols, cell)


def main(argv):
    out = Path(argv[0])
    out.mkdir(parents=True, exist_ok=True)
    only = argv[argv.index('--only') + 1].split(',') if '--only' in argv else None
    preset = argv[argv.index('--preset') + 1] if '--preset' in argv else 'preview'
    metal_only = '--metal-only' in argv
    closeup = '--closeup' in argv
    cells, report = [], {}
    tag = ('_metal' if metal_only else '') + ('_close' if closeup else '')
    tag = ('_bar' if '--bar' in argv else '') + tag
    rep_path = out / f'report{tag}.json'
    done = json.loads(rep_path.read_text()) if rep_path.exists() else {}
    for name, label, build in (bar_variants() if '--bar' in argv else variants()):
        if only and name not in only:
            continue
        png = out / (name + ('_metal' if metal_only else '') + ('_close' if closeup else '')) / 'hero.png'
        if png.exists() and name in done and 'error' not in done[name]:  # resume after a restart
            cells.append((label, png))
            report[name] = done[name]
            continue
        t = time.time()
        try:
            asm = build()
            png, info = render_one(name, asm, out, preset, metal_only, closeup)
            info['seconds'] = round(time.time() - t, 1)
            cells.append((label, png))
            report[name] = {'label': label, **info}
        except Exception as e:  # recorded, never hidden
            import traceback
            traceback.print_exc()
            report[name] = {'label': label, 'error': f'{type(e).__name__}: {e}'}
            cells.append((label + ' (error)', None))
        print(name, report[name], flush=True)
        rep_path.write_text(json.dumps({**done, **report}, indent=1))
    sheet(cells, out / f'catalogue{tag}.jpg')
    if '--bar' in argv:  # track B's B7: the heads at detail scale too
        head_sheet(cells, out / f'catalogue{tag}_heads.jpg')
    (out / f'report{tag}.json').write_text(json.dumps(report, indent=1))


if __name__ == '__main__':
    main(sys.argv[1:])
