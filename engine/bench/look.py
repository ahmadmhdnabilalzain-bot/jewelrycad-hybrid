"""The build beside the photo, from the photo's own camera: the step that numbers cannot replace.

    over = outline(photo, cam, metal)                  # {'overlap': .., 'image': ..}: red = missing, blue = too much
    views = render(metal, gems, cam, out_dir)          # {'photo': png, 'top': png, 'side': png, 'back': png, ...}
    sheet(photo, views).save('sheet.png')              # photo | build | free views
    raking(metal, cam, out_dir)                        # relief under a low light: is it as deep as the photo's?
    fit_lens(photo, piece, out_dir)                    # the photo's depth of field (bench.lens), for `lens=`

The free views show what the photo cannot: a wire that floats, a scroll sunk into the band, a joint that is not one.
Blender draws them (found as engine/render.py finds it). These are working pictures; customer pictures come from render.py.
"""
from __future__ import annotations

import json
import subprocess
import tempfile
from dataclasses import asdict
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image, ImageDraw
import preprocess

from . import finish
from .lens import Fit, Lens, fit, work_scale

SCRIPT = Path(__file__).resolve().parents[2] / 'render' / 'bench_look.py'
RAKING_DEG = 15              # a wall's shadow is then 3.7 times as wide as the wall is high
MATT_LIGHTS = {'matt, light from the upper left': 10.5, 'matt, light from the lower right': 4.5}      # o'clock in the picture
VIEWS = ('photo', 'front', 'top', 'side', 'back', 'under')
TIMEOUT_S = 600
ROOMS = ('studio', 'tent')
DARK, TENT_DARK_SHARE = 90, 0.05        # a photo in a light tent: under this share of the piece is darker than 90 of 255
MATT = 0.5


def silhouette(cam, mesh: trimesh.Trimesh, width: int = 1000) -> np.ndarray:
    k = width / cam.width
    u = cam.project(mesh.vertices)[0] * k
    im = Image.new('1', (width, round(cam.height * k)))
    d = ImageDraw.Draw(im)
    for t in u[mesh.faces]:
        d.polygon([tuple(q) for q in t], fill=1)
    return np.asarray(im)


def outline(photo, cam, mesh: trimesh.Trimesh, width: int = 1000) -> dict:
    """The build's outline against the photo's. The photo's alpha must be the piece's; holes it paints over read red."""
    from .camera import photo_mask
    b = silhouette(cam, mesh, width)
    a = np.asarray(Image.fromarray(photo_mask(photo)).resize(b.shape[::-1]))
    img = np.full((*b.shape, 3), 255, np.uint8)
    img[a & b], img[a & ~b], img[b & ~a] = (205, 205, 205), (230, 40, 40), (40, 80, 230)
    return {'overlap': round(float((a & b).sum() / max((a | b).sum(), 1)), 4), 'image': Image.fromarray(img)}


def wires_over(photo, cam, chart, wires) -> Image.Image:
    """Each traced wire on the photo: green its middle, red its two edges. Red must run on the wire's own edges."""
    from .trace import _photo
    im = _photo(photo)
    d = ImageDraw.Draw(im)
    line = max(2, im.width // 550)
    for w in wires:
        c = w.curve()
        t = np.gradient(c[:, :2], axis=0)
        n = np.stack([-t[:, 1], t[:, 0]], 1) / (np.linalg.norm(t, axis=1, keepdims=True) + 1e-9)
        for side, colour in ((0, (0, 160, 0)), (1, (230, 0, 0)), (-1, (230, 0, 0))):
            q = c[:, :2] + side * n * c[:, 2:3]
            d.line([tuple(v) for v in cam.project(chart.place(q[:, 0], q[:, 1], c[:, 4]))[0]], fill=colour, width=line)
        at = cam.project(chart.place(*c[len(c) // 2, :2], c[len(c) // 2, 4]))[0]
        d.text(tuple(at), w.name, fill=(0, 0, 255), font_size=im.width // 48)
    return im


def gems(stones) -> list[trimesh.Trimesh]:
    """The stones as cut (table, stars, mains), for `render`: a smooth cone in place of a brilliant looks like glass. Each
    keeps its stone's name, so an emerald is drawn green."""
    from render import stone_render_mesh
    out = [stone_render_mesh(s) for s in stones]
    for k, stone in enumerate(stones):
        if rings := finish.library.gem(stone.material).get('rings'):
            out[k] = banded(out[k], stone, rings)
        out[k].metadata['material'] = stone.material
    return out


BAND_MM = 0.07                          # a band's edge is drawn this sharp


def banded(mesh: trimesh.Trimesh, stone, rings) -> trimesh.Trimesh:
    """A banded stone in its own colours: rings round its axis, a share of its half width each (render/library.py)."""
    v, f = trimesh.remesh.subdivide_to_size(mesh.vertices, mesh.faces, BAND_MM, max_iter=12)
    fine = trimesh.Trimesh(v, f)                         # merged: a vertex has one colour
    axis = np.asarray(stone.direction, float) / np.linalg.norm(stone.direction)
    off = fine.vertices - np.asarray(stone.position, float)
    share = np.linalg.norm(off - (off @ axis)[:, None] * axis, axis=1) / (min(stone.dims[:2]) / 2)
    linear = np.stack([np.interp(share, [r for r, _ in rings], [c[k] for _, c in rings]) for k in range(3)], 1)
    srgb = np.where(linear <= .0031308, 12.92 * linear, 1.055 * linear ** (1 / 2.4) - .055)
    fine.visual.vertex_colors = np.c_[np.round(255 * srgb), np.full(len(srgb), 255)].astype(np.uint8)
    return fine


def render(metal: trimesh.Trimesh, gems, cam, out_dir, colour: str = 'yellow', views=VIEWS, size: int = 900,
           samples: int = 24, extras=(), light: dict | None = None, box=None, room: str = 'studio',
           lens: Lens | None = None) -> dict[str, Path]:
    """gems: trimeshes in place (`gems`). extras: more bodies in place, (name for finish.material, trimesh): bought parts,
    enamel, plated areas. A mesh with vertex colours (sRGB) is drawn in them, with the other properties of its material:
    enamel that runs from tone to tone, patina that fades out. light: see `raking`. box: (lo, hi) corners in mm that the
    free views show instead of the whole piece. room: what the metal mirrors, 'studio' (dark and light, shows every bump) or
    'tent' (white all round, as in most shop photos): take the photo's kind for the picture a judge holds beside it. lens: the
    photo's own (`fit_lens`), for the 'photo' view alone; the free views are always sharp, and without it so is every view.
    Raises with Blender's own words when it fails."""
    if room not in ROOMS:
        raise ValueError(f'room {room!r}: one of {ROOMS}')
    from render import SCENE_SCRIPT, find_blender
    out_dir = Path(out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = find_blender()
    if not cmd:
        raise RuntimeError('Blender not found: run render/setup.sh, or set BLENDER or JEWELRY_BPY_PYTHON')
    with tempfile.TemporaryDirectory() as tmp:
        by_look: dict[tuple, list] = {(colour, True): [metal]}                 # (material, smooth) -> its meshes
        for name, mesh, smooth in [(g.metadata.get('material', 'diamond'), g, False) for g in gems] \
                + [(n, m, True) for n, m in extras]:
            by_look.setdefault((name, smooth), []).append(mesh)
        bodies = []
        for (name, smooth), meshes in by_look.items():
            for painted in (False, True):                                      # a mesh with a colour at every vertex keeps it
                some = [m for m in meshes if (m.visual.kind == 'vertex') == painted]
                if some:
                    path = f"{tmp}/{len(bodies)}.{'ply' if painted else 'stl'}"
                    trimesh.util.concatenate(some).export(path)
                    bodies.append({'stl': path, 'smooth': smooth, 'painted': painted, 'material': finish.material(name)})
        if light:                                                              # a mirror shows the room, not its relief
            for body in bodies:
                body['material'] = body['material'] | {'Roughness': MATT}
        bounds = np.array([box] if box is not None else [m.bounds for m in (metal, *(m for _, m in extras))], float)
        job = {'bodies': bodies, 'camera': cam.to_dict(), 'views': list(views), 'size': size, 'samples': samples,
               'light': light, 'room': room, 'out': str(out_dir), 'bounds': [bounds[:, 0].min(0).tolist(), bounds[:, 1].max(0).tolist()]}
        if lens:
            job['lens'] = asdict(lens)
        Path(f'{tmp}/look.json').write_text(json.dumps(job), encoding='utf-8')
        args = [str(SCRIPT) if a == str(SCENE_SCRIPT) else a for a in cmd]
        r = subprocess.run([*args, f'{tmp}/look.json'], capture_output=True, text=True, timeout=TIMEOUT_S, check=False)
    made = {v: out_dir / f'{v}.png' for v in views if (out_dir / f'{v}.png').exists()}
    if r.returncode or len(made) < len(views):
        raise RuntimeError(f'Blender drew {sorted(made)} of {list(views)}: {(r.stderr or r.stdout)[-800:]}')
    return made


def raking(metal: trimesh.Trimesh, cam, out_dir, clock: float = 10.5, above_deg: float = RAKING_DEG, views=('photo', 'top'),
           **more) -> dict[str, Path]:
    """The metal, matt, under one low light: every wall throws a shadow as wide as its height / tan(above_deg), so relief that
    is flat looks flat. Hold it beside the photo. clock: the hour the light comes from in the picture (12 = from above, 3 =
    from the right); above_deg: its height over the picture's plane, so look square on to the face (`top`)."""
    if not 0 < above_deg < 90:
        raise ValueError(f'light {above_deg} degrees over the face: between 0 and 90')
    return render(metal, [], cam, out_dir, views=views, light={'clock': clock, 'above_deg': above_deg}, **more)


def matt(piece, out_dir, size: int = 900) -> dict[str, Path]:
    """The finished piece from the photo's camera as matt metal, under each of MATT_LIGHTS: what its relief is, not what a
    mirror makes of it. Stones and bought parts are drawn too."""
    from .piece import as_photographed
    p, made = as_photographed(piece.shown()), {}
    bare = trimesh.Trimesh(p.metal.vertices, p.metal.faces, process=False)      # no painted patina: it would pass for depth
    for name, clock in MATT_LIGHTS.items():
        shot = render(bare, gems(p.stones), p.camera, Path(out_dir) / name, p.order.colour, views=('photo',), size=size,
                      extras=[*p.fills, *((p.order.colour, f) for _, f in p.findings)],
                      light={'clock': clock, 'above_deg': RAKING_DEG})
        made[name] = shot['photo']
    return made


def on_white(im) -> Image.Image:
    im = preprocess.open_photo(im).convert('RGBA')
    bg = Image.new('RGBA', im.size, (255, 255, 255, 255))
    bg.alpha_composite(im)
    return bg.convert('RGB')


def sheet(photo, views: dict, width: int = 2000) -> Image.Image:
    """Photo and build side by side, the free views in a row below, each named."""
    half, free = width // 2, [v for v in views if v != 'photo']
    small = width // max(len(free), 1)
    out = Image.new('RGB', (width, half + small + 100), 'white')
    d = ImageDraw.Draw(out)

    def put(im, box, title):
        im = on_white(im)
        k = (box[2] - 20) / max(im.size)
        im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
        out.paste(im, (box[0] + (box[2] - im.width) // 2, box[1] + 48))
        d.text((box[0] + 16, box[1] + 8), title, fill=(30, 30, 30), font_size=30)
    put(photo, (0, 0, half), 'the photo')
    put(views['photo'], (half, 0, half), 'the build, same camera')
    for i, v in enumerate(free):
        put(views[v], (i * small, half + 50, small), v)
    return out


def photo_room(photo) -> str:
    """The kind of light a cut-out photo was taken in: 'tent' where next to nothing on the piece is dark, else 'studio'.
    A photo that is not cut out cannot tell (its background counts as metal): 'studio'."""
    from .camera import photo_mask
    im = preprocess.open_photo(photo)
    if 'A' not in im.getbands():
        return 'studio'
    brightest = np.asarray(im.convert('RGB')).max(-1)[photo_mask(im)]
    return 'tent' if (brightest < DARK).mean() < TENT_DARK_SHARE else 'studio'


def _draw(p, views, out_dir, size: int, room: str = 'studio', lens: Lens | None = None) -> dict[str, Path]:
    """The piece as it is given, with its stones, fills, plated areas and bought parts."""
    if not views:
        return {}
    plain, plated = finish.areas(p.metal, p.plated)
    return render(plain, gems(p.stones), p.camera, out_dir, p.order.colour, views=views, size=size,
                  extras=[*plated, *p.fills, *((p.order.colour, f) for _, f in p.findings)], room=room, lens=lens)


def fit_lens(photo, piece, out_dir) -> Fit:
    """The lens of the photo (bench.lens), read against the bench's own sharp picture, which goes to out_dir. Raises
    lens.NoLens when the photo has no blur that grows with depth."""
    from .piece import as_photographed
    p = as_photographed(piece.shown())
    cam = p.camera
    sharp = _draw(p, ('photo',), out_dir, round(max(cam.width, cam.height) * work_scale(cam)), photo_room(photo))['photo']
    return fit(photo, sharp, cam, [p.metal, *(m for _, m in (*p.fills, *p.findings))], gems(p.stones))


def beside_photo(photo, piece, out_dir, views=VIEWS, size: int = 900, lens: Lens | None = None) -> tuple[Image.Image, dict]:
    """The side-by-side sheet of a finished piece (bench.piece.Piece) and its pictures by name. First the piece as it lies
    in the photo and in its kind of light, through `lens` when the photo's was fitted (`fit_lens`), then the delivered metal
    from the free views, always sharp; bought parts are drawn, they are part of the piece."""
    from .piece import as_photographed
    piece = piece.shown()
    made = _draw(as_photographed(piece), [v for v in views if v == 'photo'], out_dir, size, photo_room(photo), lens)
    made |= _draw(piece, [v for v in views if v != 'photo'], out_dir, size)
    return sheet(photo, made), made
