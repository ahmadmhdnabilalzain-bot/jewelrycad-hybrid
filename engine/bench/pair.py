"""The earring side of bench.start: two earrings, each read with its own tilt, built upright and laid as the photo shows.

Each patch of the cut-out is one earring. The casting is built with its face to +Z, as it is delivered; `Piece.poses` lays
it where and how the photo shows it. The second is the first mirrored only when the two outlines are mirror images. Each
gets the cast post seat and the bought post (`parts.post_on_back`). See agent/skills/start.md.
"""
from __future__ import annotations

import json
import time
from dataclasses import replace
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh
import yaml
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

from . import camera, fit_photo, flat_camera, start
from .checklist import Order

SIDES = ('left', 'right')
SECOND = .2                     # the other earring's patch is at least this share of the larger one
MIRRORED = .9                   # one outline flipped against the other: their overlap, above which they are a mirror pair
GAP_MM = 4.0                    # between the two as delivered
DEPTH_LEAN_DEG = 40.0       # flatter than this, an error in the foot's radius grows (x cot lean) past the depth's use
OPEN_BASKET = 0.75          # an open basket's foot under the girdle, as a share of the pavilion's depth
TIP_OFF_DEG = 15.0          # a marked claw tip this far from even spacing: the camera or the marks are wrong


def patches(mask: np.ndarray) -> list[np.ndarray]:
    """The one or two earrings in the cut-out, left first."""
    labels, n = ndi.label(mask)
    areas = ndi.sum_labels(mask, labels, np.arange(1, n + 1))
    keep = [i + 1 for i in np.argsort(areas)[::-1][:2] if areas[i] >= SECOND * areas.max()]
    return sorted((labels == i for i in keep), key=lambda m: np.nonzero(m)[1].mean())


def mirror_pair(a: np.ndarray, b: np.ndarray) -> bool:
    crop = lambda m: m[np.ix_(m.any(1), m.any(0))]
    a, b = crop(a)[:, ::-1], crop(b)
    a = np.asarray(Image.fromarray(a).resize(b.shape[::-1]))
    sizes = np.divide(crop(a).shape, b.shape)
    return bool(np.all(np.abs(sizes - 1) < .1) and (a & b).sum() / (a | b).sum() >= MIRRORED)


def _centre(m: np.ndarray) -> tuple[float, float]:
    ys, xs = np.nonzero(m)
    return (xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2


def _tilt(marks: dict, size) -> tuple:
    if not marks:
        return (0.0, 0.0)
    if 'tilt_deg' in marks:                                        # [leaning to the photo's foot, then turned], as camera.facing
        return tuple(float(v) for v in marks['tilt_deg'])
    if 'round' not in marks:
        raise ValueError('camera: an earring\'s side takes `round:` (the outline of something round in its face) or '
                         f'`tilt_deg: [lean, turn]`, got {sorted(marks)}')
    return flat_camera.tilts_from_round(size, marks['round'], nearer_px=marks.get('nearer'))[0]


def _claw_turn(head: m3d.Manifold, seen: np.ndarray) -> float:
    """Degrees to turn a round head about its axis so that its evenly spaced claws point where the tips are seen."""
    mesh, top = head.to_mesh(), head.bounding_box()[5]
    v = mesh.vert_properties[:, :3]
    built = v[v[:, 2] > top - .05]
    n = len(seen)
    phase = lambda xy: np.angle(np.exp(1j * n * np.arctan2(xy[:, 1], xy[:, 0])).sum()) / n     # modulo one claw pitch
    got = np.arctan2(seen[:, 1], seen[:, 0])
    off = np.degrees(np.angle(np.exp(1j * n * (got - phase(seen)))) / n)                      # each tip from its even place
    if np.abs(off).max() > TIP_OFF_DEG:
        raise ValueError(f'claw_tips are not evenly round the stone as this camera sees it (one is {np.abs(off).max():.0f} '
                         'degrees off): check the lean\'s sign (`nearer:`), the girdle points and the tips; claws that are '
                         'truly uneven are yours to build (engine/cad/heads.py)')
    return float(np.degrees(phase(seen) - phase(built[:, :2])))


def _basket(head, cam: camera.Camera, low, girdle: np.ndarray) -> float:
    """How far under the seat plane the basket's foot lies, from `low`: the photo's point of the foot furthest out from
    under the stone. The foot's radius is the library's for this stone; only the depth is read."""
    v = np.asarray(head.shape.to_mesh().vert_properties)[:, :3]
    r = float(np.hypot(*v[v[:, 2] < v[:, 2].min() + .1, :2].T).max())
    centre = (girdle.min(0) + girdle.max(0)) / 2
    at = start._cast(cam, [centre], False, 0.0)[0]
    out = start._cast(cam, [low], False, 0.0)[0] - at
    u = out / np.linalg.norm(out)
    origin, d = cam.rays([low])
    d = np.atleast_2d(d)[0]
    origin = np.atleast_2d(origin)[0]
    foot = np.array([at[0] + r * u[0], at[1] + r * u[1], 0.0])                  # the foot's point is foot + (0, 0, z)
    (_, z), *_ = np.linalg.lstsq(np.column_stack([d, (0.0, 0.0, -1.0)]), foot - origin, rcond=None)
    deep = -float(z) - (head.meta['basket_z'] - float(v[:, 2].min()))           # the rail's wire hangs below it
    if not 0.5 <= deep <= 2 * float(np.ptp(v[:, 0])):
        raise ValueError(f'basket_low puts the basket {deep:.1f} mm under the seat: mark the foot of the basket where '
                         'it shows past the stone, or leave the mark out')
    return round(deep, 2)


def _silhouette_fit(made: tuple, cam: camera.Camera, mask: np.ndarray, centre: np.ndarray, reach: float) -> float:
    """Overlap of a head and its stones, as the camera sees them, with the photo's cut-out round the head."""
    metal, stones = made
    im = Image.new('1', mask.shape[::-1])
    pen = ImageDraw.Draw(im)
    for m in (metal, *map(_gem, stones)):
        for tri in cam.project(m.vertices)[0][m.faces]:
            pen.polygon([tuple(q) for q in tri], fill=1)
    y, x = np.ogrid[:mask.shape[0], :mask.shape[1]]
    near = (x - centre[0]) ** 2 + (y - centre[1]) ** 2 < reach ** 2
    drawn, seen = np.asarray(im) & near, mask & near
    return float((drawn & seen).sum() / max((drawn | seen).sum(), 1))


def _head(element: dict, cam: camera.Camera, mm_px: float, mask: np.ndarray | None = None, *, karat: int) -> tuple[trimesh.Trimesh, list]:
    """(metal, stones) of the library's claw head for a round stone whose girdle is traced on the photo, facing +Z."""
    from cad import heads as H
    from cad.earring_item import solidify
    girdle = np.asarray(element['points'], float)
    width = round(float(np.ptp(girdle, axis=0).max()) * mm_px, 2)     # a turned girdle keeps its long axis
    if (setting := element.get('setting', 'claws')) not in ('claws', 'bezel'):
        raise ValueError(f"element {element['name']!r}: setting is `claws` or `bezel`, got {setting!r}")
    if setting == 'bezel':
        item = solidify([H.bezel_head('round', width, width, name=element['name'], karat=karat)], element['name'])
        at = start._cast(cam, [(girdle.min(0) + girdle.max(0)) / 2], False, 0.0)[0]
        import seats                                                          # its conversion keeps the union's vertices
        metal = seats.manifold_to_trimesh(item.solid.translate([float(at[0]), float(at[1]), 0.0]))
        stones = [placed.to_export() for placed, _ in item.stones]
        return metal, [replace(st, position=tuple(np.add(st.position, (at[0], at[1], 0.0)).tolist())) for st in stones]
    tips = element.get('claw_tips')
    if tips is not None and len(tips) < 2:
        raise ValueError(f"element {element['name']!r}: claw_tips needs the tip of every claw, got {len(tips)}")
    made = dict(shape='round', L=width, W=width, n_claws=len(tips) if tips else element.get('claws'),
                claw_d=round(element['claw_px'] * mm_px, 2) if element.get('claw_px') else None, name=element['name'],
                karat=karat)
    basket = element.get('basket', 'open')
    if 'basket' not in element and element.get('basket_low') is None and mask is not None:
        # the one whose outline fits the drawing better; a tie stays open
        girdle = np.asarray(element['points'], float)
        centre, reach = (girdle.min(0) + girdle.max(0)) / 2, .75 * float(np.ptp(girdle, axis=0).max())
        fit = {b: _silhouette_fit(_head({**element, 'basket': b}, cam, mm_px, karat=karat), cam, mask, centre, reach) for b in ('open', 'deep')}
        if fit['deep'] > fit['open']:
            basket = element['basket_fitted'] = 'deep'
    if basket not in ('open', 'deep'):
        raise ValueError(f"element {element['name']!r}: basket is `open` (rails round the pavilion, the culet free below) "
                         f"or `deep` (under the culet), got {basket!r}")
    if basket == 'open':                                              # assumed for a stud: the usual form
        made['base_mm'] = round(OPEN_BASKET * H.proportions('round', width)['pavilion'] - H.girdle_z('round', width), 2)
    lean = np.degrees(np.arccos(np.clip(cam.rot[2][2], -1, 1)))
    if element.get('basket_low') is not None and lean >= DEPTH_LEAN_DEG:
        made['base_mm'] = _basket(H.claw_head(**made), cam, element['basket_low'], girdle)
        element['basket_mm'] = made['base_mm']
    item = solidify([H.claw_head(**made)], element['name'])
    at = start._cast(cam, [(girdle.min(0) + girdle.max(0)) / 2], False, 0.0)[0]
    turn = _claw_turn(item.solid, start._cast(cam, tips, False, item.solid.bounding_box()[5]) - at) if tips else 0.0
    metal = start._mesh(item.solid.rotate((0.0, 0.0, turn)).translate([float(at[0]), float(at[1]), 0.0]), 'claw head')
    stones = [placed.to_export() for placed, _ in item.stones]                       # round, on the axis: no turn
    return metal, [replace(st, position=tuple(np.add(st.position, (at[0], at[1], 0.0)).tolist())) for st in stones]


def _gem(stone) -> trimesh.Trimesh:
    """A round stone as it shows: for the picture's comparison only, never part of a casting."""
    from cad import heads as H
    size = float(np.atleast_1d(stone.size_mm)[0])
    made = start._mesh(H.gem_solid('round', size, size), 'stone')
    turn = trimesh.geometry.align_vectors((0, 0, 1), stone.direction)
    turn[:3, 3] = stone.position
    return made.apply_transform(turn)


def _manifold(mesh: trimesh.Trimesh) -> m3d.Manifold:
    return m3d.Manifold(m3d.Mesh(np.asarray(mesh.vertices, np.float32), np.asarray(mesh.faces, np.uint32)))


def _posted(metal: trimesh.Trimesh, karat: int, open_back: list) -> tuple[trimesh.Trimesh, trimesh.Trimesh]:
    """(the casting with its post seat, the bought post in place). open_back: the stones of a claw head, whose post
    stands on a bridge bar clear of them; a face takes the boss straight."""
    import parts                                                                # the library's own, heavy to import
    made = m3d.Manifold(m3d.Mesh(np.asarray(metal.vertices, np.float32), np.asarray(metal.faces, np.uint32)))
    if open_back:
        from cad import earring_post
        clear = m3d.Manifold()
        for stone in open_back:
            clear += _manifold(_gem(stone))
        seat = earring_post.post_seat(made, karat, keep_clear=clear)
        return parts.S.manifold_to_trimesh(seat.metal), parts.S.manifold_to_trimesh(seat.post)
    made, found, _ = parts.post_on_back(made.refine_to_length(.5), karat)          # it looks for the back among the vertices
    return parts.S.manifold_to_trimesh(made), parts.S.manifold_to_trimesh(found[0][1])     # no vertex re-merge


def run(folder: Path, order: dict, cut: Image.Image) -> dict:
    t0 = time.monotonic()
    mask = np.asarray(cut.getchannel('A')) > 128
    seen = patches(mask)
    spec_path = folder / 'elements.yaml'
    spec = (yaml.safe_load(spec_path.read_text(encoding='utf-8')) or {}) if spec_path.is_file() else {}
    mm_px, scale_from, question = start.scale_of(order, spec, mask)
    mm_px = float(mm_px)
    one = len(seen) == 1
    mirrored = not one and mirror_pair(*seen)
    elements = spec.get('elements') or []
    flat = not elements
    if not spec_path.is_file():
        spec_path.write_text(start.TEMPLATE.replace('camera: {ring:', 'camera: {left: {round: [..]}, right: ..}   # ring:')
                             + '\n', encoding='utf-8')

    # each element belongs to the earring whose patch is nearest its middle
    own = [[] for _ in seen]
    for e in elements:
        at = np.mean(e['points'], axis=0) if e.get('points') else np.asarray(_centre(seen[0]))
        own[int(np.argmin([np.linalg.norm(np.subtract(_centre(m), at)) for m in seen]))].append(e)
    if flat:
        for m, side, kept in zip(seen, SIDES, own):
            outer, openings = start.traced(m)
            kept.append(dict(name=f'body_{side}', shape='plate', points=outer, holes=openings))
    copy = [one or not kept or (i == 1 and mirrored and not (own[0] and elements and own[1])) for i, kept in enumerate(own)]
    if not one and not own[0]:
        raise ValueError('no element lies on the left earring: give it its own, the right one is mirrored or read from it')

    karat = int(str(order.get('metal', order.get('karat', 18))).rstrip('k'))
    marks = spec.get('camera') or {}
    if unread := sorted(set(marks) - {'left', 'right'}):
        raise ValueError(f'elements.yaml `camera:` for earrings is read per earring, `left:` and `right:`, got {unread}: '
                         '`{left: {round: [..], nearer: [x, y]}}` or `{left: {tilt_deg: [lean, turn]}}`; a size goes in `scale:`')
    main = camera.facing(cut.size, mm_px, (cut.size[0] / 2, cut.size[1] / 2))
    made, posts, poses, parts_out, welds, gems = [], [], [], [], [], []
    missed, loose = [], []                                  # places [x, y] of read stones off the body, or not held
    for i in range(2):
        side = SIDES[i]
        if i < len(seen):
            # the middle of what was read, not of the patch: a post in view pulls the patch's box off the earring
            at = [q for e in own[i] for q in e.get('points', ())]
            centre = tuple((np.min(at, axis=0) + np.max(at, axis=0)) / 2) if at and not copy[i] else _centre(seen[i])
            tilt = _tilt(marks.get(side), cut.size)
        else:                                                   # one earring in the photo: the other lies out of the frame
            centre, tilt = (centre[0] + 3 * cut.size[0], centre[1]), tilt
        cam = camera.facing(cut.size, mm_px, centre, tilt)
        if i < len(own) and own[i] and not (i == 1 and copy[1]):
            described = start._parts_of(dict(elements=own[i]), cut, cam.px_per_mm,             # lies on the top plane
                                        lambda px, cam=cam: start._cast(cam, px, False, 0.0))
            drawn = [p for p in described if p['shape'] != 'stones' or p['args'].get('stones')]
            solids, set_stones = [], []
            for p in drawn:
                if p['shape'] == 'head':
                    element = next(e for e in own[i] if e['name'] == p['name'])
                    metal_of_head, its = _head(element, cam, mm_px, mask, karat=karat)
                    p['basket_mm'], p['setting'] = element.get('basket_mm'), element.get('setting', 'claws')
                    p['basket'] = 'deep' if element.get('basket_fitted') else element.get('basket')
                    p['plane'], p['side'] = ('top', 0.0), side
                    solids.append(metal_of_head)
                    set_stones += its
                    continue
                if p['shape'] == 'hoop':
                    raise ValueError('a hoop is a ring\'s band: an earring takes plate, dome, wire and stones')
                p['plane'], p['side'] = ('top', 0.0), side
                solids.append(start.solid(p['shape'], p['points'], cam, p['plane'], **p['args']))
            metal = start.join([m for p, m in zip(drawn, solids) if p['shape'] != 'stones'], welds)       # stones are not cast
            parts_out += [dict(p, side=side) for p in described]             # an unread stone field too: it is told
            read = [q for p in drawn if p['shape'] == 'stones' for q in p['args']['stones']]
            in_face = []
            if read:
                metal, in_face, off, weak = start.seated(metal, cam, read, karat)
                missed, loose = missed + off, loose + weak
            upright, post = _posted(metal, karat, set_stones)
            gems.append(set_stones + in_face)
        else:                                                   # the same casting again, mirrored for a mirror pair
            upright, post = made[0].copy(), posts[0].copy()
            flip = (-1 if mirrored else 1, 1, 1)
            gems.append([replace(st, position=tuple(np.multiply(st.position, flip).tolist()),
                                 direction=tuple(np.multiply(st.direction, flip).tolist()),
                                 x_axis=None if st.x_axis is None else tuple(np.multiply(st.x_axis, flip).tolist()))
                         for st in gems[0]])
            for q in parts_out:
                q['copied'] = True
            if mirrored:
                for m in (upright, post):
                    m.vertices = m.vertices * (-1, 1, 1)
                    m.invert()
        made.append(upright)
        posts.append(post)
        pose = np.eye(4)
        pose[:3, :3] = cam.rot                                                    # main looks straight on
        pose[:3, 3] = ((centre[0] - main.cx) * mm_px, -(centre[1] - main.cy) * mm_px, 0)
        poses.append(pose)

    # delivered side by side, upright; the pose takes each back to where the photo shows it
    half = [np.ptp(m.vertices[:, 0]) / 2 for m in made]
    for i in range(2):
        shift = np.eye(4)
        shift[0, 3] = (-1 if i == 0 else 1) * (half[i] + GAP_MM / 2) - made[i].bounds.mean(0)[0]
        back = np.linalg.inv(shift)
        made[i].apply_transform(shift)
        posts[i].apply_transform(shift)
        gems[i] = [replace(st, position=tuple(np.add(st.position, shift[:3, 3]).tolist())) for st in gems[i]]
        poses[i] = poses[i] @ back

    shown = [m.copy().apply_transform(p) for i in range(2) for m, p in ((made[i], poses[i]), (posts[i], poses[i]))]
    shown += [_gem(st).apply_transform(poses[i]) for i in range(2) for st in gems[i]]     # seen, though not cast
    width = min(cut.width, fit_photo.WIDTH)
    have = np.logical_or.reduce([fit_photo.shadow(main, s, width) for s in shown])
    regions = fit_photo.regions(fit_photo._shrunk(mask, width), have, cut.width / width / main.px_per_mm)

    mesh_dir = folder / 'start_parts'
    mesh_dir.mkdir(exist_ok=True)
    for i, side in enumerate(SIDES):
        made[i].export(mesh_dir / f'{side}.ply')
        posts[i].export(mesh_dir / f'post_{side}.ply')
    kept = dict(design=order.get('design', 'design'), kind='earrings', karat=f'{karat}k', colour=order.get('colour', 'yellow'), bodies=2)
    build = start._write_build(folder, _script(kept, main, poses, [st for g in gems for st in g]))
    start.picture(folder, cut, mask, have, parts_out)

    seconds = round(time.monotonic() - t0, 1)
    lines = [f'# Start of {folder.name}', '']
    if question:
        lines += [f'**Ask first: {question}.**', '']
    lines += [f'- scale: {mm_px:.4f} mm per px, from {scale_from}',
              f'- earrings in the photo: {len(seen)}; ' + ('the second is the first mirrored (the outlines are a mirror pair)'
              if mirrored else 'the second is a copy of the first: the photo shows only one' if one else
              'no mirror pair: each is read from its own outline'),
              '- posts: cast seat and bought friction post (parts.post_on_back), one per earring',
              f'- written: {build} in {seconds} s']
    if welds:
        lines += [f'- **{len(welds)} weld(s) added** across {welds} mm: metal not read on the photo']
    lines += ['', '## Parts', '', '| part | earring | shape | box on the photo (px) | read |', '|---|---|---|---|---|']
    lines += [f"| {p['name']} | {p['side']} | {p['shape']} | {p['box_px']} | {p.get('read', '')} |" for p in parts_out]
    lines += start.unfinished(parts_out, scale_from, (([st for g in gems for st in g], missed, loose) if missed or loose or any(p['shape'] == 'stones' and p['args'].get('stones') for p in parts_out) else None)) + ['']
    lines += ['## Outline: flat draft, no depth', '', 'The outline was extruded. Read the elements and their depth.'] if flat else [
        f"## Outline against the photo: overlap {regions['overlap']}, worst {regions['worst_mm']} mm at the {regions['worst']}"]
    (folder / 'start.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return dict(mm_per_px=mm_px, question=question, parts=parts_out, regions=regions, build=build, seconds=seconds,
                flat=flat, mirrored=mirrored)


def _script(order: dict, cam: camera.Camera, poses: list, stones: list) -> str:
    return '\n'.join([
        '"""A starting pair from bench.start: each casting upright in start_parts/, laid as the photo shows it by poses."""',
        'from pathlib import Path', '', 'import numpy as np', 'import trimesh', '',
        'import export', '', 'from bench import camera', 'from bench.checklist import Order', 'from bench.piece import Piece', '',
        f'CAMERA = {cam.to_dict()!r}', f'POSES = {json.dumps([p.round(6).tolist() for p in poses])}',
        f'STONES = {[(st.shape, tuple(float(v) for v in np.atleast_1d(st.size_mm)), tuple(float(v) for v in st.position), tuple(float(v) for v in st.direction), st.setting, None if st.x_axis is None else tuple(float(v) for v in st.x_axis), st.material) for st in stones]!r}',
        "MADE = Path(__file__).resolve().parent / 'start_parts'", '', '',
        'def camera_of(photo):', "    return camera.Camera(**{**CAMERA, 'rot': np.array(CAMERA['rot'])})", '', '',
        'def part(name):', "    return trimesh.load(MADE / f'{name}.ply', process=False)", '', '',
        'def build(photo):',
        "    metal = trimesh.util.concatenate([part('left'), part('right')])",
        "    posts = (('ear post a', part('post_left')), ('ear post b', part('post_right')))",
        f'    return Piece(metal, [export.Stone(*row) for row in STONES], Order(**{order!r}), camera_of(photo), None, findings=posts,',
        '                 poses=tuple(np.array(p) for p in POSES))', ''])
