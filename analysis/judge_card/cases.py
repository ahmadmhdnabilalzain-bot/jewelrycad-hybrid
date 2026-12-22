"""Known cases for the second jeweller's card (agent/JUDGE.md): a designer's own file beside the photo it was sold with IS the
same piece; the same file with its detail blurred by a known amount is not.

    cd engine && python ../analysis/judge_card/cases.py ORIGINAL.stl PHOTO.png OUT [--scale 10] [--colour yellow]
        [--blur .12] [--other-side] [--soft-far 9]

PHOTO is cut out (alpha). OUT gets A.jpg, B.jpg, C.jpg and card.txt, the text for a fresh reader: give OUT a name that says
nothing about the answer. --other-side: when the camera has picked the wrong side of a piece that looks alike from both, turn it
half round its upright. Look at A.jpg before any reading: a wrong camera makes a true piece read as false.
--soft-far PX: first gives the PHOTO a shallow depth of field, sharp at the piece's nearest point and PX wide at its farthest, by
the depth of the original (never of the blurred copy); the pack then has to find that lens again (bench.lens).

Designer originals are for judging the judge only, never for building.
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import trimesh
from PIL import Image
from scipy import ndimage
from scipy.spatial.transform import Rotation

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1] / 'engine'), str(HERE.parent / 'judge_calibration')]

import judge as silhouettes  # noqa: E402  the bank of outlines of analysis/judge_calibration
from bench import camera, edges, judging, lens  # noqa: E402
from bench.piece import Piece  # noqa: E402

PHOTO_PX = 1400
CANDIDATES, APART_DEG = 5, 20       # outlines that are tried, and how far apart they lie
COARSE, FINE = 2500, 40_000         # faces: to choose the outline; to find the lens distance (a signet's was 60 mm for 150)
FAR = 300.0                         # mm, the first guess of the lens distance; `camera.refine` finds the real one
PITCH = 0.07                        # mm, the grid of a blurred copy
FACES = 600_000
LAYERS = 16                         # depths a photo is taken apart into for --soft-far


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


def main() -> None:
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
