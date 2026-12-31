"""A form laid under its photo by its outline, and measured there in mm. No clicks.

    cam = auto_camera(mesh, camera.photo_mask(cut_out))          # no camera yet: any turn, size and place
    miss(cam, mesh, mask)                                        # {'worst_mm', 'worst', 'overlap', 'regions': ..}
    mesh, (wide, tall) = stretch(cam, mesh, mask)                # proportions across and up the picture, put right
    refuse(cam, mesh, mask, 0.5)                                 # raises with the region and the mm
    head_miss(rig, outline(cam, head_px))                         # a bench.heads head's miss (heads.fit refuses by it)

A part is measured alone by giving its own mesh and its own outline (`outline`). One outline says nothing about depth, and
a form may look alike from two sides: give `auto_camera` inner marks, or render the camera and look. mm are read through the camera, so a camera from
`auto_camera` takes its size from the form: fix it from a hard dimension before judging size.
"""
from __future__ import annotations

import numpy as np
import trimesh
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from scipy.optimize import minimize
from scipy.spatial.transform import Rotation

from . import camera, forms

LENS_MM = 2000.0          # lens distance of a camera found here
OFF = .08                 # of a head's length: an outline further out than this means other proportions (or another animal)
RIVAL_DEG, RIVAL_APART = 15.0, .002      # a pose this far round that fits within this much is a second answer
# measured on six ring forms, each spoiled as a first draft is (slab, head missing, 5 % wide), two views each:
# ... with this many marks all 60 cameras came out right (5 degrees, 0.3 mm) at overlaps .38 to .99
# ... their mean miss was at most .055 of sqrt(piece px); a wrong camera's was .079 or more
MARKS_NEEDED, MARK_MISS = camera.MARKS_NEEDED, camera.MARK_MISS     # the hand-over holds them too (Camera.unproven)
WIDTH = 800               # px: a larger photo is compared at this width
NAMES = (('top left', 'top', 'top right'), ('left', 'middle', 'right'), ('bottom left', 'bottom', 'bottom right'))


def shadow(cam: camera.Camera, mesh: trimesh.Trimesh, width: int | None = None) -> np.ndarray:
    """The pixels of the photo (or of the photo shrunk to `width`) that the mesh covers."""
    k = 1.0 if width is None else width / cam.width
    return camera._shadow((cam.project(mesh.vertices)[0] * k)[mesh.faces], round(cam.height * k), round(cam.width * k))


def outline(cam: camera.Camera, polygon_px) -> np.ndarray:
    """The mask inside a traced outline, photo pixels."""
    if len(polygon_px) < 3:
        raise ValueError(f'an outline needs 3 points at least, got {len(polygon_px)}')
    im = Image.new('1', (cam.width, cam.height))
    ImageDraw.Draw(im).polygon([tuple(map(float, p)) for p in polygon_px], fill=1)
    return np.asarray(im)


def _shrunk(mask: np.ndarray, width: int) -> np.ndarray:
    k = width / mask.shape[1]
    return np.asarray(Image.fromarray(np.asarray(mask, bool)).resize((width, round(mask.shape[0] * k))))


def _apart(a: np.ndarray, b: np.ndarray) -> float:
    return 1.0 - (a & b).sum() / max((a | b).sum(), 1)


def auto_camera(mesh: trimesh.Trimesh, mask: np.ndarray, marks=(), tries: int = 24,
                accept_low: bool = False) -> camera.Camera:
    """The camera that lays the mesh's outline best on `mask`, searched from 60 turns. `.overlap` says how well it fits:
    a form that is not yet the photo's shape lowers it. With MARKS_NEEDED marks or more the camera is judged by how far
    it misses them (MARK_MISS), else it is refused under camera.MIN_OVERLAP; accept_low: take it all the same, to look
    at it or to give it to `stretch`. One outline can look the same from two sides: give marks,
    two or three (place on the mesh in mm, photo pixel) well inside the outline (an eye, a nostril), to settle it.
    Without marks it raises when it finds a second view that fits as well."""
    mask = np.asarray(mask, bool)
    if not mask.any():
        raise ValueError('the photo mask is empty')
    height, full = mask.shape
    places, pixels = (np.array([m[k] for m in marks], float) for k in (0, 1))

    def astray(cam) -> float:
        """The marks' mean miss against the piece's size on the photo."""
        if not len(marks):
            return 0.0
        return float(np.linalg.norm(cam.project(places)[0] - pixels, axis=1).mean() / np.sqrt(mask.sum()))

    def placed(rot) -> camera.Camera:
        """Turned by `rot`, its shadow's area and middle those of the mask."""
        cam = camera.Camera(rot, LENS_MM, LENS_MM, full / 2, height / 2, full, height)
        xy = cam.project(mesh.vertices)[0]
        cam = camera.Camera(rot, LENS_MM, LENS_MM * full / 2 / max(np.ptp(xy, 0)), full / 2, height / 2, full, height)
        have = shadow(cam, mesh, 120)
        if not have.any():
            raise ValueError('the form casts no shadow: it is flat towards this side')
        small = _shrunk(mask, 120)
        k = np.sqrt(small.sum() / have.sum())
        have_at, want_at = (np.array(ndi.center_of_mass(m))[::-1] * full / 120 for m in (have, small))
        middle = np.array([full / 2, height / 2])
        cx, cy = want_at - (have_at - middle) * k
        return camera.Camera(rot, LENS_MM, cam.focal * k, float(cx), float(cy), full, height)

    def moved(cam, q) -> camera.Camera:
        return camera.Camera(Rotation.from_rotvec(q[:3]).as_matrix() @ cam.rot, cam.dist, cam.focal * float(np.exp(q[3])),
                             cam.cx + q[4] * full, cam.cy + q[5] * full, full, height)

    def search(cam, width: int, step, rounds: int = 500) -> tuple[float, camera.Camera]:
        want = _shrunk(mask, width)
        got = minimize(lambda q: _apart(shadow(moved(cam, q), mesh, width), want) + astray(moved(cam, q)), np.zeros(6), method='Nelder-Mead',
                       options={'initial_simplex': np.vstack([np.zeros(6), np.diag(step)]), 'maxiter': rounds,
                                'xatol': 1e-4, 'fatol': 1e-5})
        return float(got.fun), moved(cam, got.x)

    small = _shrunk(mask, 120)
    starts = sorted((placed(r) for r in Rotation.create_group('I').as_matrix()),
                    key=lambda c: _apart(shadow(c, mesh, 120), small) + astray(c))[:tries]
    # a short look from many turns, the best few searched on: one outline has many near misses
    rough = sorted((search(c, 120, (.4, .4, .4, .1, .05, .05), 150) for c in starts), key=lambda r: r[0])[:4]
    best = min((search(c, 200, (.2, .2, .2, .05, .03, .03)) for _, c in rough), key=lambda r: r[0])[1]
    best = search(best, min(full, 500), (.05, .05, .05, .02, .01, .01))[1]
    apart = _apart(shadow(best, mesh, min(full, 500)), _shrunk(mask, min(full, 500)))
    if not len(marks):
        # a second pose that fits as well: the outline is all that was asked, so it cannot say which is seen
        # half turns too: a ring or a flat piece has nearly the same outline from behind
        for turn in np.radians([(35, 0, 0), (-35, 0, 0), (0, 35, 0), (0, -35, 0), (180, 0, 0), (0, 180, 0), (0, 0, 180)]):
            tilted = placed(Rotation.from_rotvec(turn).as_matrix() @ best.rot)
            other = search(search(tilted, 200, (.2, .2, .2, .05, .03, .03))[1], min(full, 500),
                           (.05, .05, .05, .02, .01, .01))[1]
            turned = np.degrees(Rotation.from_matrix(other.rot @ best.rot.T).magnitude())
            off = _apart(shadow(other, mesh, min(full, 500)), _shrunk(mask, min(full, 500)))
            if turned > RIVAL_DEG and off <= apart + RIVAL_APART:
                raise ValueError(f'the outline cannot tell two views of this form apart: {turned:.0f} degrees from each '
                                 f'other, overlap {1 - apart:.3f} and {1 - off:.3f}. Give marks: two or three places well '
                                 'inside the outline (eye, nostril) with their photo pixels')
    overlap = round(1 - apart, 4)
    if len(marks) >= MARKS_NEEDED:
        if astray(best) > MARK_MISS and not accept_low:
            raise ValueError(f'no camera found: the best one misses the {len(marks)} marks by {astray(best):.3f} of the '
                             f"piece's size on the photo, {MARK_MISS} allowed. Check each mark, or the form there is wrong")
    elif overlap < camera.MIN_OVERLAP and not accept_low:
        raise ValueError(f'no camera found: the best one overlaps the outline {overlap} of {camera.MIN_OVERLAP}. Mark points by hand '
                         f'(marks=): {MARKS_NEEDED} or more places on the form, spread over it, each with its photo pixel')
    return camera.Camera(best.rot, best.dist, best.focal, best.cx, best.cy, full, height, overlap,
                         marks=len(marks) or None, miss=round(astray(best), 4) if len(marks) else None,
                         points=tuple((*map(float, p), *map(float, px)) for p, px in zip(places, pixels)))


def miss(cam: camera.Camera, mesh: trimesh.Trimesh, mask: np.ndarray) -> dict:
    """How far the mesh's outline is from the photo's, mm, in nine regions named as the picture shows them. wider_mm: the
    form reaches beyond the photo there; narrower_mm: it falls short (98th percentile along the outline and over
    the area that differs, so that a hole filled or cut wrongly counts)."""
    mask = np.asarray(mask, bool)
    if mask.shape != (cam.height, cam.width):
        raise ValueError(f'the mask is {mask.shape[1]}x{mask.shape[0]}, the camera {cam.width}x{cam.height}')
    width = min(cam.width, WIDTH)
    want, have = _shrunk(mask, width), shadow(cam, mesh, width)
    return regions(want, have, cam.width / width / cam.px_per_mm)


# What the checker refuses a build by (jeweller.likeness), and the live bench shows: the whole outline, not mm. The floors
# were set on the 13 finished public pieces whose sheet.jpg shows a photo that can be cut out (photo panel against build
# panel, TOLERANCE as below): the least covered 0.864 (N5's two chain strands hang apart) and the least inside 0.920.
# rg230 itself covers 1.000; a bare band on rg230's camera covers 0.771.
TOLERANCE = .015                    # of the photo piece's longer side: camera and tracing slack
MIN_COVERED, MIN_INSIDE = .82, .87


def beyond(a: np.ndarray, b: np.ndarray, px: float, skip: np.ndarray | None = None) -> float:
    """The share of `a` that lies more than `px` from `b`. skip: places of `a` that are not counted, on either side of
    the share (bench.corrections)."""
    counted = a if skip is None else a & ~skip
    return float((counted & (ndi.distance_transform_edt(~b) > px)).sum() / max(counted.sum(), 1))


def covered_inside(want: np.ndarray, have: np.ndarray, skip: np.ndarray | None = None) -> tuple[float, float]:
    """(share of the photo's outline `want` that the build's `have` covers, share of the build that lies on the photo's)."""
    ys, xs = np.nonzero(want)
    px = TOLERANCE * max(np.ptp(ys), np.ptp(xs))
    return 1 - beyond(want, have, px, skip), 1 - beyond(have, want, px, skip)


def regions(want: np.ndarray, have: np.ndarray, mm_px: float) -> dict:
    """`miss` on two masks of one size: the photo's outline `want`, the form's `have`, `mm_px` mm to a pixel."""
    if want.shape != have.shape:
        raise ValueError(f'the two masks differ in size: {want.shape} and {have.shape}')
    if not want.any() or not have.any():
        raise ValueError('nothing to compare: the photo outline or the form is outside the picture')
    ys, xs = np.nonzero(want | have)
    far = {}
    for key, shape, other in (('wider_mm', have, want), ('narrower_mm', want, have)):
        edge = shape & ~ndi.binary_erosion(shape)
        y, x = np.nonzero(edge)
        d = ndi.distance_transform_edt(~other) * mm_px
        ay, ax = np.nonzero(shape & ~other)          # a filled hole has no edge of its own: its area says how deep it is
        far[key] = [(y, x, d[y, x]), (ay, ax, d[ay, ax])]
    out = {}
    for row in range(3):
        for col in range(3):
            got = {}
            for key, kinds in far.items():
                worst = 0.0
                for y, x, d in kinds:
                    here = ((np.minimum((y - ys.min()) * 3 // (np.ptp(ys) + 1), 2) == row)
                            & (np.minimum((x - xs.min()) * 3 // (np.ptp(xs) + 1), 2) == col))
                    if here.any():
                        worst = max(worst, float(np.percentile(d[here], 98)))
                got[key] = round(worst, 3)
            out[NAMES[row][col]] = got
    worst = max(out, key=lambda n: max(out[n].values()))
    covered, inside = covered_inside(want, have)
    return dict(worst=worst, worst_mm=max(out[worst].values()), overlap=round(1 - _apart(want, have), 4),
                covered=round(covered, 4), inside=round(inside, 4), regions=out)


def refuse(cam: camera.Camera, mesh: trimesh.Trimesh, mask: np.ndarray, limit_mm: float) -> dict:
    """`miss`, raising when a region is further out than `limit_mm`."""
    report = miss(cam, mesh, mask)
    if report['worst_mm'] > limit_mm:
        off = '; '.join(f'{name} {key[:-3]} by {mm:.2f} mm' for name, r in report['regions'].items()
                        for key, mm in r.items() if mm > limit_mm)
        raise ValueError(f"the form is {report['worst_mm']:.2f} mm off the photo's outline at the {report['worst']} "
                         f'(limit {limit_mm:.2f} mm): {off}')
    return report


def stretch(cam: camera.Camera, mesh: trimesh.Trimesh, mask: np.ndarray) -> tuple[trimesh.Trimesh, tuple[float, float]]:
    """The mesh scaled across and up the picture (and shifted) until the outlines meet, and the two factors. Depth along
    the lens stays. The camera must be right first: a turned camera is read as wrong proportions."""
    mask = np.asarray(mask, bool)
    centre = mesh.bounds.mean(0)
    across, up = cam.rot[0], cam.rot[1]
    d = mesh.vertices - centre

    def made(q) -> trimesh.Trimesh:
        v = (mesh.vertices + np.outer(d @ across * (np.exp(q[0]) - 1) + q[2], across)
             + np.outer(d @ up * (np.exp(q[1]) - 1) + q[3], up))
        return trimesh.Trimesh(v, mesh.faces, process=False)

    q, size = np.zeros(4), float(np.ptp(d, axis=0).max())
    for width, part in ((min(cam.width, 250), 1.0), (min(cam.width, WIDTH), .2)):
        want = _shrunk(mask, width)
        step = np.array([.15, .15, .05 * size, .05 * size]) * part
        q = minimize(lambda q: _apart(shadow(cam, made(q), width), want), q, method='Nelder-Mead',
                     options={'initial_simplex': np.vstack([q, q + np.diag(step)]), 'maxiter': 600, 'xatol': 1e-4,
                              'fatol': 1e-6}).x
    return made(q), (float(np.exp(q[0])), float(np.exp(q[1])))


def head_miss(rig, mask: np.ndarray, strict: bool = False, step: float = .09) -> dict:
    """A bench.heads head (`heads.fit`) against the outline of the head in its photo (`outline`), in piece mm. strict:
    raise when it is further out than OFF of the head's length: the clicks were bent onto the photo but the proportions
    between them are still the reference animal's."""
    from . import heads
    mesh = forms.mesh(heads.head(rig), step)
    limit = OFF * rig.species.length * rig.place.scale
    if strict:
        return refuse(rig.cam, mesh, mask, limit)
    return dict(miss(rig.cam, mesh, mask), limit_mm=round(limit, 3))
