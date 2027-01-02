"""Known cases for the second jeweller's card (agent/JUDGE.md): a designer's own file beside the photo it was sold with IS the
same piece; the same file with its detail blurred by a known amount is not.

    cd engine && python ../analysis/judge_card/cases.py ORIGINAL.stl PHOTO.png OUT [--scale 10] [--colour yellow]
        [--blur .12] [--other-side] [--soft-far 9]

PHOTO is cut out (alpha). OUT gets A.jpg, B.jpg, C.jpg and card.txt, the text for a fresh reader: give OUT a name that says
nothing about the answer. --other-side: when the camera has picked the wrong side of a piece that looks alike from both, turn it
half round its upright. Look at A.jpg before any reading: a wrong camera makes a true piece read as false.
--soft-far PX: first gives the PHOTO a shallow depth of field, sharp at the piece's nearest point and PX wide at its farthest, by
the depth of the original (never of the blurred copy); the pack then has to find that lens again (bench.lens).

A whole set of cases from committed builds, each with one fault planted the way builds really fail (FAULTS):

    cd engine && python ../analysis/judge_card/cases.py set PIECES OUT --key KEY.json --seed N

PIECES holds one pickled bench.piece.Piece per design (NAME.pkl, what its build.py returned). The stand-in for the customer's
photo is a small soft picture of the unchanged build from a slightly turned camera, so the right answer is exact. Case folders
have random names; the answers are only in KEY, which must not lie in OUT and is never given to a reader.

Designer originals are for judging the judge only, never for building.
"""
from __future__ import annotations

import argparse
import json
import pickle
import random
import shutil
import sys
import tempfile
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import trimesh
from PIL import Image, ImageEnhance, ImageFilter
from scipy import ndimage
from scipy.spatial.transform import Rotation

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1] / 'engine'), str(HERE.parent / 'judge_calibration')]

import judge as silhouettes  # noqa: E402  the bank of outlines of analysis/judge_calibration
from bench import camera, edges, finish, judging, lens, look  # noqa: E402
from bench.piece import Piece, as_photographed  # noqa: E402

PHOTO_PX = 1400
CANDIDATES, APART_DEG = 5, 20       # outlines that are tried, and how far apart they lie
COARSE, FINE = 2500, 40_000         # faces: to choose the outline; to find the lens distance (a signet's was 60 mm for 150)
FAR = 300.0                         # mm, the first guess of the lens distance; `camera.refine` finds the real one
PITCH = 0.07                        # mm, the grid of a blurred copy
FACES = 600_000
LAYERS = 16                         # depths a photo is taken apart into for --soft-far
FAULTS = ('count', 'missing', 'extra', 'swap', 'stretch', 'back')
MIN_SEEN_CHANGE = .02               # share of the piece's pixels (of its stones', for 'count') a front fault must change
SEEN_MM = .3                        # a depth change that counts as seen
PHOTO_LONG = 500                    # px: the stand-in photo is small, soft and compressed, as a shop photo often is
TURN_DEG = 4                        # its camera is turned this far, so a true build never lies on it pixel for pixel


def framed(rot: np.ndarray, mesh, mask: np.ndarray) -> camera.Camera:
    """The far camera that lays the piece's box on the mask's."""
    ys, xs = np.nonzero(mask)
    p = mesh.vertices @ rot.T
    k = max(np.ptp(xs) / np.ptp(p[:, 0]), np.ptp(ys) / np.ptp(p[:, 1]))
    mid = (p.min(0) + p.max(0)) / 2
    return camera.Camera(rot, FAR, k * FAR, (xs.min() + xs.max()) / 2 - k * mid[0], (ys.min() + ys.max()) / 2 + k * mid[1],
                         mask.shape[1], mask.shape[0])


def find_camera(mesh, mask: np.ndarray, other_side: bool = False) -> camera.Camera:
    points, _ = silhouettes.sample_surface(mesh, 60_000, 1)
    ring = silhouettes.geometry_features(mesh).is_ring
    bore = silhouettes.find_bore(points) if ring else None
    frame = silhouettes.canonical_frame(points, bore)
    bank, views = silhouettes.silhouette_bank((points - mesh.bounds.mean(0)) @ frame.T)
    want = silhouettes._mask_desc(mask, bank.shape[1])
    likeness = (bank & want).sum((1, 2)) / np.maximum((bank | want).sum((1, 2)), 1)
    chosen: list = []
    for i in np.argsort(-likeness)[:60]:
        if all(np.abs(np.subtract(views[i], v)).max() > APART_DEG for v in chosen):
            chosen.append(views[i])
    coarse, fine = (mesh.simplify_quadric_decimation(face_count=n) if len(mesh.faces) > 2 * n else mesh for n in (COARSE, FINE))
    fits = []
    for azimuth, elevation, roll in chosen[:CANDIDATES]:
        rot = Rotation.from_euler('z', roll, degrees=True).as_matrix() @ silhouettes.view_rotation(azimuth, elevation) @ frame
        fits.append(camera.refine(framed(rot, mesh, mask), mask, coarse))
    best = max(fits, key=lambda c: c.overlap)
    if other_side:                                          # turned after the choice: both sides are among the outlines tried
        best = camera.refine(framed(best.rot @ _half_turn(points, bore), mesh, mask), mask, coarse)
    return camera.refine(best, mask, fine)


def _half_turn(points: np.ndarray, bore: dict) -> np.ndarray:
    """Half round the ring's upright: from the bore to the metal farthest from its axis."""
    if bore is None:
        raise ValueError('--other-side needs a ring')
    out = points - bore['center']
    out = out - np.outer(out @ bore['axis'], bore['axis'])
    up = out[np.argsort(-np.linalg.norm(out, axis=1))[:1500]].mean(0)
    return Rotation.from_rotvec(np.pi * up / np.linalg.norm(up)).as_matrix()


def blurred(mesh, sigma_mm: float):
    """The piece with everything finer than about sigma_mm melted away."""
    import manifold3d
    from skimage import draw, measure
    low = mesh.bounds[0] - 1
    shape = np.ceil((np.ptp(mesh.bounds, 0) + 2) / PITCH).astype(int)
    solid = manifold3d.Manifold(manifold3d.Mesh(np.asarray(mesh.vertices, np.float32), np.asarray(mesh.faces, np.uint32)))
    if solid.is_empty():
        raise ValueError(f'the original is not a closed solid: {solid.status()}')
    grid = np.zeros(shape, np.float32)
    for k in range(shape[2]):
        layer = np.zeros(shape[:2], int)
        for poly in solid.slice(float(low[2] + k * PITCH)).to_polygons():
            q = (np.asarray(poly) - low[:2]) / PITCH
            a, b = np.floor(q.min(0)).astype(int), np.ceil(q.max(0)).astype(int) + 1
            turning = np.sign(np.sum(q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1]))
            layer[a[0]:b[0], a[1]:b[1]] += (turning * draw.polygon2mask(b - a, q - a)).astype(int)
        grid[:, :, k] = layer > 0
    v, f, _, _ = measure.marching_cubes(ndimage.gaussian_filter(grid, sigma_mm / PITCH), .5)
    out = trimesh.Trimesh(v * PITCH + low, f[:, ::-1])
    if out.volume < 0:
        out.invert()
    return out.simplify_quadric_decimation(face_count=FACES) if len(out.faces) > FACES else out


def shallow(photo: Image.Image, cam: camera.Camera, mesh, far_px: float) -> tuple[Image.Image, lens.Lens]:
    """The photo as a wide open lens would have taken it, and that lens. Farthest layer first, each a little longer under the
    nearer ones than it shows, so that no seam opens where they meet."""
    ids, distance, _ = edges.raster(cam, [(mesh, 1)], photo.size[::-1], 1.0)
    limits = np.linspace(distance[ids > 0].min(), distance[ids > 0].max(), LAYERS + 1)
    focus = float(limits[0])
    taken = lens.Lens(focus, float(far_px / lens.Lens(focus, 1.0).blur_px(limits[-1], cam.focal)))
    nearest = ndimage.distance_transform_edt(ids == 0, return_distances=False, return_indices=True)
    layer = np.clip(np.digitize(distance[tuple(nearest)], limits) - 1, 0, LAYERS - 1)
    pixels = np.asarray(photo.convert('RGBA'), float) / 255
    there = pixels[..., 3] > 0
    out = np.zeros_like(pixels)                             # colour times alpha, alpha
    for i in range(LAYERS)[::-1]:
        own = there & (layer == i)
        if not own.any():
            continue
        blur = taken.blur_px(limits[i:i + 2].mean(), cam.focal)
        away, at = ndimage.distance_transform_edt(~own, return_indices=True)
        shown = own | (there & (layer < i) & (away <= blur + 1))
        colour = pixels[tuple(at)]
        cover = shown * pixels[..., 3]
        drawn = np.stack([lens.softened(cover * c, blur) for c in (*np.moveaxis(colour[..., :3], -1, 0), np.ones_like(cover))], -1)
        out = drawn + out * (1 - drawn[..., 3:])
    out[..., :3] /= np.maximum(out[..., 3:], 1e-6)
    return Image.fromarray((out.clip(0, 1) * 255).round().astype(np.uint8)), taken


def _solid(mesh):
    import manifold3d
    out = manifold3d.Manifold(manifold3d.Mesh(np.asarray(mesh.vertices, np.float32), np.asarray(mesh.faces, np.uint32)))
    return None if out.is_empty() else out


def _mesh(solid) -> trimesh.Trimesh:
    m = solid.to_mesh()
    return trimesh.Trimesh(np.asarray(m.vert_properties)[:, :3], np.asarray(m.tri_verts), process=False)


def _picture(piece: Piece, width: int = 600) -> tuple[np.ndarray, np.ndarray]:
    """(1 metal, 2 stone, 0 nothing; depth) per pixel from the piece's camera."""
    cam = piece.camera
    k = width / cam.width
    bodies = [(piece.metal, 1), *((g, 2) for g in look.gems(piece.stones))]
    ids, depth, _ = edges.raster(cam, bodies, (round(cam.height * k), width), k)
    return ids, np.where(ids > 0, depth, 0.0)


def seen_change(true: Piece, spoiled: Piece, fault: str = '') -> float:
    """Share of the piece's pixels that the photo's camera sees differently; for 'count', share of its stone pixels."""
    (a, da), (b, db) = _picture(true), _picture(spoiled)
    changed = (a != b) | ((a > 0) & (np.abs(da - db) > SEEN_MM))
    where = (a == 2) if fault == 'count' else (a > 0) | (b > 0)
    return float(changed[where].mean()) if where.any() else 0.0


def _plates(metal: trimesh.Trimesh, area) -> bool:
    """Whether a plated area still holds metal."""
    try:
        finish.areas(metal, (area,))
    except ValueError:
        return False
    return True


def spoil(piece: Piece, fault: str, seed: int) -> Piece | None:
    """The piece as photographed with one fault planted, or None when this piece has nothing the fault can act on."""
    p = as_photographed(piece.shown())
    for turn in range(12):                          # a place may hide the fault (a round boss turned): try another
        out = _spoiled(p, fault, np.random.default_rng([seed, turn]))
        if out is None:
            continue
        out = replace(out, plated=tuple(x for x in out.plated if _plates(out.metal, x)))    # its element may be gone
        seen = seen_change(p, out, fault)
        if seen == 0 if fault == 'back' else seen >= MIN_SEEN_CHANGE:
            return out
    return None


def _spoiled(p: Piece, fault: str, rng) -> Piece | None:
    right, up, toward = np.asarray(p.camera.rot, float)
    lo, hi = p.metal.bounds
    size = float(np.sort(hi - lo)[::-1][:2].mean())
    at = np.array([s.position for s in p.stones]) if p.stones else np.zeros((0, 3))
    if fault == 'count':                            # a quarter of the stones gone, their seats left empty
        if len(at) < 4:
            return None
        front = np.argsort(-(at @ toward))[:max(1, len(at) // 2)]
        near = np.argsort(np.linalg.norm(at - at[rng.choice(front)], axis=1))[:max(2, len(at) // 4)]
        return replace(p, stones=[s for i, s in enumerate(p.stones) if i not in set(near.tolist())])
    if fault == 'stretch':                          # a third too tall in the picture
        m = np.eye(4)
        m[:3, :3] += .33 * np.outer(up, up)
        stones = [replace(s, position=tuple(m[:3, :3] @ s.position)) for s in p.stones]
        def moved(named):
            return tuple((n, b.copy().apply_transform(m)) for n, b in named)
        return replace(p, metal=p.metal.copy().apply_transform(m), stones=stones, fills=moved(p.fills),
                       plated=moved(p.plated), findings=moved(p.findings))
    solid = _solid(p.metal)
    if solid is None:
        return None
    v = p.metal.vertices
    facing = v @ toward
    side = facing < np.quantile(facing, .25) if fault == 'back' else facing > np.quantile(facing, .6)
    spot = v[rng.choice(np.nonzero(side)[0])]
    if fault == 'extra':                            # a loop standing proud of the face
        loop = trimesh.creation.torus(.09 * size, .03 * size)
        loop.apply_transform(trimesh.geometry.align_vectors((0, 0, 1), toward))
        loop.apply_translation(spot + toward * .02 * size)
        return replace(p, metal=_mesh(solid + _solid(loop)))
    ball = _solid(trimesh.creation.icosphere(subdivisions=3, radius=size * (.12 if fault == 'back' else .2))
                  .apply_translation(spot))
    inside = np.linalg.norm(at - spot, axis=1) < size * (.12 if fault == 'back' else .2)
    if fault in ('missing', 'back'):                # an element cut away, its stones with it
        return replace(p, metal=_mesh(solid - ball), stones=[s for s, gone in zip(p.stones, inside) if not gone])
    if fault == 'swap':                             # the motif under the ball turned a quarter round the view axis
        m = np.eye(4)
        m[:3, :3] = Rotation.from_rotvec(np.pi / 2 * toward).as_matrix()
        m[:3, 3] = spot - m[:3, :3] @ spot
        turned = _mesh(solid ^ ball).apply_transform(m)
        if not len(turned.faces):
            return None
        stones = [replace(s, position=tuple(m[:3, :3] @ s.position + m[:3, 3]), direction=tuple(m[:3, :3] @ s.direction),
                          x_axis=None if s.x_axis is None else tuple(m[:3, :3] @ s.x_axis)) if gone else s
                  for s, gone in zip(p.stones, inside)]
        return replace(p, metal=_mesh((solid - ball) + _solid(turned)), stones=stones)
    raise ValueError(f'fault {fault!r}: one of {FAULTS}')


def stand_in_photo(piece: Piece, rng, work: Path) -> tuple[Image.Image, Piece]:
    """A small soft cut-out picture of the unchanged build from a slightly turned camera, and the piece with that camera
    left as it was: the pack draws the build from the piece's own camera."""
    p = as_photographed(piece.shown())
    yaw, pitch = rng.uniform(.5, 1, 2) * TURN_DEG * rng.choice((-1, 1), 2)
    turned = Rotation.from_euler('yx', (yaw, pitch), degrees=True).as_matrix() @ p.camera.rot
    made = look.render(p.metal, look.gems(p.stones), replace(p.camera, rot=turned), work, p.order.colour, views=('photo',),
                       size=PHOTO_LONG, extras=[*p.fills, *((p.order.colour, f) for _, f in p.findings)], room='tent')
    shot = Image.open(made['photo']).convert('RGBA')
    alpha = shot.getchannel('A')
    rgb = ImageEnhance.Color(ImageEnhance.Brightness(shot.convert('RGB')).enhance(.93)).enhance(.85)
    out = rgb.filter(ImageFilter.GaussianBlur(.9)).convert('RGBA')
    out.putalpha(alpha)
    return out, p


def make_set(pieces: dict[str, Piece], out: Path, key: Path, seed: int, negatives: int = 3, size: int = 900) -> list[dict]:
    """For each design one true case and `negatives` spoiled ones, under random names; the answers go to `key` alone."""
    out, key = Path(out).resolve(), Path(key).resolve()
    if key.is_relative_to(out):
        raise ValueError('the key must not lie among the cases: a reader is given that folder')
    out.mkdir(parents=True, exist_ok=True)
    names, rows, used = random.Random(seed), [], dict.fromkeys(FAULTS, 0)
    for i, (design, piece) in enumerate(sorted(pieces.items())):
        planted: list[tuple[str | None, Piece]] = [(None, as_photographed(piece.shown()))]
        for fault in sorted(FAULTS, key=lambda f: (used[f], names.random())):     # every fault about equally often
            if len(planted) > negatives:
                break
            bad = spoil(piece, fault, seed + i)
            if bad is not None:
                planted.append((fault, bad))
                used[fault] += 1
        with tempfile.TemporaryDirectory() as work:
            photo, _ = stand_in_photo(piece, np.random.default_rng([seed, i]), Path(work) / 'photo')
            for fault, shown in planted:
                case = ''.join(names.choice('abcdefghjkmnpqrstuvwxyz23456789') for _ in range(6))
                pack = Path(work) / case
                text = judging.pack(photo, shown, pack, size=size)
                (out / case).mkdir()
                for picture in 'ABC':
                    shutil.copyfile(pack / f'{picture}.jpg', out / case / f'{picture}.jpg')
                (out / case / 'card.txt').write_text(text.replace(str(pack), f'{out.name}/{case}'), encoding='utf-8')
                rows.append({'case': case, 'design': design, 'fault': fault, 'seen': fault != 'back'})
                key.write_text(json.dumps(rows, indent=1) + '\n', encoding='utf-8')     # a long set that stops keeps them
                print(case, flush=True)
    return rows


def main_set(argv: list[str]) -> None:
    a = argparse.ArgumentParser(prog='cases.py set')
    a.add_argument('pieces', type=Path)
    a.add_argument('out', type=Path)
    a.add_argument('--key', type=Path, required=True)
    a.add_argument('--seed', type=int, required=True)
    a.add_argument('--negatives', type=int, default=3)
    a = a.parse_args(argv)
    pieces = {f.stem: pickle.loads(f.read_bytes()) for f in sorted(a.pieces.glob('*.pkl'))}
    make_set(pieces, a.out, a.key, a.seed, a.negatives)


def main() -> None:
    if sys.argv[1:2] == ['set']:
        return main_set(sys.argv[2:])
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('original')
    a.add_argument('photo')
    a.add_argument('out')
    a.add_argument('--scale', type=float, default=1.0, help='to mm')
    a.add_argument('--colour', default='yellow')
    a.add_argument('--blur', type=float, default=0.0, help='mm')
    a.add_argument('--other-side', action='store_true')
    a.add_argument('--soft-far', type=float, default=0.0, help='px of the photo, across')
    a = a.parse_args()
    photo = Image.open(a.photo).convert('RGBA')
    photo.thumbnail((PHOTO_PX, PHOTO_PX))
    mesh = trimesh.load(a.original)
    mesh.apply_scale(a.scale)
    cam = find_camera(mesh, np.asarray(photo.getchannel('A')) > 128, a.other_side)
    print('outline overlap', cam.overlap, 'lens at mm', round(cam.dist), flush=True)
    if a.soft_far:
        photo, taken = shallow(photo, cam, mesh, a.soft_far)
        print('the photo is given', taken, flush=True)
    true = Piece(mesh, [], SimpleNamespace(colour=a.colour), cam, [])
    piece = replace(true, metal=blurred(mesh, a.blur)) if a.blur else true
    # every copy gets the lens read on the true file: the same photo, camera and lens, only the metal differs
    text = judging.pack(photo, piece, a.out, fit_lens=bool(a.soft_far), lens_on=true)
    (Path(a.out) / 'card.txt').write_text(text, encoding='utf-8')


if __name__ == '__main__':
    main()
