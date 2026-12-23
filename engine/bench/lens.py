"""The photo's lens: how far away it was in focus and how wide it was open, so that the bench's picture is as soft with depth as
the photo is.

    found = look.fit_lens(photo, piece, out_dir)        # draws the sharp picture it needs, then `fit`
    look.beside_photo(photo, piece, out_dir, lens=found.lens)

A lens is one setting for the whole picture. It is read off the photo, never chosen: `fit` holds the softness of the photo's
edges, at the depth the build gives them, against the bench's own sharp picture. That picture, softened by a known amount, is
the ruler, so relief that is soft by its shape is not taken for blur. The softened copies are only measured, never shown: the
picture is drawn by Blender through its own camera setting. Raises NoLens where the photo gives no lens.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from scipy.optimize import least_squares
from scipy.signal import fftconvolve

from .camera import Camera, photo_mask
from .edges import build_edges, raster

WORK_PX = 1200               # long side at which blur is read: a judge's picture (judging.SIDE); finer blur is not seen there
FINE, COARSE = 1.0, 2.0      # px: the slope of an edge at two smoothings; a soft edge keeps more of it at the coarse one
FAINT = .01                  # of white per px: a flatter place is no edge
STEPS = 10                   # the piece's depth in so many steps
MIN_EDGE_PX, MIN_STEPS = 300, 5      # pixels on edges that make a step readable; steps that make a lens
BESIDE_PX = 3                # round an edge of the build; what lies farther off is a reflection and has no depth of its own
CLEAR_PX = 5                 # nearer than this to the outline or to a jump in depth, an edge is not read: which depth is it?
JUMP_SHARE = .12             # a jump: more than this share of the piece's depth
MIN_DEPTH_MM = 3.0           # a flatter piece shows no depth of field
RULER_PX = (0, 1, 2, 3, 4, 5, 6, 7, 8, 10, 12, 14, 17, 20, 24)      # blur of the ruler's copies, px across
MIN_BLUR_PX = 3.0            # less at the softest depth: the photo is sharp (sharp test photos read up to 2.0)
MIN_EXPLAINED = .7           # share of the blur's variation over the depth that the lens accounts for
MAX_OPENING_ERROR = .25      # of the opening. Honest builds read 7 to 16 %; copies melted 0.08 and 0.12 mm read 34 and 38 %
FINEST_OVER = 8              # parts of a pixel in which a small disc is drawn


class NoLens(ValueError):
    """The photo has no measurable blur that grows with depth: keep the sharp picture."""


@dataclass(frozen=True)
class Lens:
    focus_mm: float          # from the lens to the plane that is sharp, along the line of sight
    aperture_mm: float       # across the opening

    def blur_px(self, distance_mm, focal_px: float):
        """How wide a point at this distance from the lens is drawn."""
        return focal_px * self.aperture_mm * np.abs(1 / np.asarray(distance_mm, float) - 1 / self.focus_mm)


@dataclass(frozen=True)
class Fit:
    lens: Lens
    focus_error_mm: float            # how much the result moves when one depth is left out (jackknife)
    aperture_error_mm: float
    miss_px: float                   # typical distance between the lens's blur and the blur that was read
    even_px: float                   # softness that the photo has at every depth; it is not put into the picture
    read: tuple                      # (mm from the lens, blur read there, blur of the fitted lens): px at `long_side`
    long_side: int                   # px of the picture in which blur was read

    def to_dict(self) -> dict:
        return asdict(self.lens) | {k: v for k, v in asdict(self).items() if k != 'lens'}

    def __str__(self) -> str:
        steps = ', '.join(f'{z:.0f} mm {got:.1f} ({fitted:.1f})' for z, got, fitted in self.read)
        return (f'lens fitted on the photo: in focus at {self.lens.focus_mm:.1f} +- {self.focus_error_mm:.1f} mm, opening '
                f'{self.lens.aperture_mm:.2f} +- {self.aperture_error_mm:.2f} mm, off by {self.miss_px:.2f} px of blur, '
                f'even softness {self.even_px:.1f} px. Blur read (fitted) by distance, px of {self.long_side}: {steps}')


def work_scale(cam: Camera) -> float:
    return min(1.0, WORK_PX / max(cam.width, cam.height))


def fit(photo, sharp, cam: Camera, metal, gems=()) -> Fit:
    """photo: the cut-out the camera was found on. sharp: the bench's own picture of the build from `cam`, without a lens.
    metal, gems: trimeshes as they lie in the photo; what shows through a stone has no depth of its own and is not read."""
    photo, sharp = (im if isinstance(im, Image.Image) else Image.open(im) for im in (photo, sharp))
    if photo.size != (cam.width, cam.height):
        raise ValueError(f'the photo is {photo.size[0]}x{photo.size[1]} px but the camera was found on '
                         f'{cam.width}x{cam.height}: pass that photo, or find the camera on this one')
    k = work_scale(cam)
    size = round(cam.width * k), round(cam.height * k)
    ids, distance, normals = raster(cam, [*((m, 1) for m in metal), *((g, 2) for g in gems)], size[::-1], k)
    step, middles = _steps(ids, distance)
    (seen, a), (drawn, b) = _grey(photo, size), _grey(sharp, size)
    on_edge = ndi.binary_dilation(build_edges(ids, distance, normals), iterations=BESIDE_PX)
    step[~(on_edge & ndi.binary_erosion(a & b, iterations=CLEAR_PX))] = -1
    blur = _read_blur(seen, drawn, step)
    use = np.isfinite(blur)
    if use.sum() < MIN_STEPS:
        raise NoLens(f'edges can be read at {use.sum()} of {STEPS} depths, {MIN_STEPS} are needed: keep the sharp picture')
    return _fit_lens(middles[use], blur[use], cam.focal * k, max(size))


def _steps(ids: np.ndarray, distance: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(the depth step of every pixel, -1 where its depth is not certain; the middle of each step, mm from the lens)"""
    solid = ids > 0
    if not solid.any():
        raise ValueError('the camera does not see the build: look at look.outline(photo, cam, metal) first')
    near, far = distance[solid].min(), distance[solid].max()
    if far - near < MIN_DEPTH_MM:
        raise NoLens(f'the piece is only {far - near:.1f} mm deep as the camera sees it: no depth of field to find. '
                     'Keep the sharp picture')
    window = 2 * CLEAR_PX + 1
    farthest = ndi.maximum_filter(np.where(solid, distance, -np.inf), window)
    nearest = ndi.minimum_filter(np.where(solid, distance, np.inf), window)
    limits = np.linspace(near, far, STEPS + 1)
    step = np.clip(np.digitize(distance, limits) - 1, 0, STEPS - 1)
    step[(ids != 1) | (farthest - nearest > JUMP_SHARE * (far - near))] = -1
    return step, (limits[1:] + limits[:-1]) / 2


def _grey(im: Image.Image, size: tuple[int, int]) -> tuple[np.ndarray, np.ndarray]:
    """(luminance 0..1, the piece). Outside the piece the nearest metal goes on: a cut-out's edge is scissors, not lens."""
    im = im.convert('RGBA').resize(size, Image.BOX)
    grey, mask = np.asarray(im.convert('RGB').convert('L'), float) / 255, photo_mask(im)
    if not mask.any():
        raise ValueError('nothing is left of the cut-out: its alpha is empty')
    nearest = ndi.distance_transform_edt(~mask, return_distances=False, return_indices=True)
    return grey[tuple(nearest)], mask


def _read_blur(photo: np.ndarray, drawn: np.ndarray, step: np.ndarray) -> np.ndarray:
    """The photo's blur at each depth step, px across: the copy of the sharp picture whose edges are as soft. NaN where the
    photo or the build shows too few edges."""
    places = [step == i if _has_edges(photo, step == i) and _has_edges(drawn, step == i) else None for i in range(STEPS)]
    ruler = np.maximum.accumulate([_softness(softened(drawn, c), places) for c in RULER_PX], 0)
    return np.array([np.nan if here is None else np.interp(s, marks, RULER_PX)
                     for here, s, marks in zip(places, _softness(photo, places), ruler.T)])


def _slope(grey: np.ndarray, smoothing: float) -> np.ndarray:
    return np.hypot(*(ndi.gaussian_filter(grey, smoothing, order=o) for o in ((1, 0), (0, 1))))


def _has_edges(grey: np.ndarray, here: np.ndarray) -> bool:
    return (_slope(grey, FINE)[here] > FAINT).sum() >= MIN_EDGE_PX


def _softness(grey: np.ndarray, places: list) -> np.ndarray:
    """In each place, how much of their slope its edges keep when smoothed more. Contrast cancels out, and strong edges count
    most: the middle edge instead of the sum read 9 px for 13."""
    fine, coarse = _slope(grey, FINE) ** 2, _slope(grey, COARSE) ** 2
    return np.array([np.nan if here is None else np.sqrt(coarse[here].sum() / fine[here].sum()) for here in places])


def softened(grey: np.ndarray, across: float) -> np.ndarray:
    """Every point spread into a disc `across` px wide: to measure with and to make test photos, never for a judge's picture."""
    return fftconvolve(grey, _disc(across), 'same')


def _disc(across: float) -> np.ndarray:
    """What a point becomes: an even disc, its rim shared out between the pixels it crosses."""
    if across <= 0:
        return np.ones((1, 1))
    n = 2 * (int(np.ceil(across / 2)) + 1) + 1
    at = (np.arange(n * FINEST_OVER) + .5) / FINEST_OVER - n / 2
    disc = (np.hypot(at[:, None], at) <= across / 2).reshape(n, FINEST_OVER, n, FINEST_OVER).mean((1, 3))
    return disc / disc.sum()


def _solve(distance: np.ndarray, blur: np.ndarray, focal_px: float) -> tuple[Lens, float]:
    """The lens and the even softness nearest to the readings. The plane in focus is held to the depths that were read."""
    near, far = distance.min(), distance.max()

    def miss(q) -> np.ndarray:
        return np.hypot(Lens(q[0], q[1]).blur_px(distance, focal_px), q[2]) - blur
    widest = blur.max() / Lens(near, 1.0).blur_px(far, focal_px)        # the opening if all blur came from near to far
    tries = [least_squares(miss, (f, widest, blur.min()), bounds=((near, 0, 0), (far, np.inf, np.inf)),
                           x_scale=(far - near, widest, 1))
             for f in np.linspace(near, far, 7)[1:-1]]
    best = min(tries, key=lambda t: t.cost).x
    return Lens(float(best[0]), float(best[1])), float(best[2])


def _spread(values: list[float]) -> float:
    """The jackknife's standard error."""
    return float(np.sqrt((len(values) - 1) * np.var(values)))


def _fit_lens(distance: np.ndarray, blur: np.ndarray, focal_px: float, long_side: int) -> Fit:
    said = ', '.join(f'{z:.0f} mm {b:.1f} px' for z, b in zip(distance, blur))
    if blur.max() < MIN_BLUR_PX:
        raise NoLens(f'the photo is sharp at every depth ({said}): keep the sharp picture')
    lens, even = _solve(distance, blur, focal_px)
    of_lens = lens.blur_px(distance, focal_px)
    fitted = np.hypot(of_lens, even)
    explained = 1 - ((fitted - blur) ** 2).sum() / max(((blur - blur.mean()) ** 2).sum(), 1e-9)
    if of_lens.max() < MIN_BLUR_PX or explained < MIN_EXPLAINED:
        raise NoLens(f'the photo\'s softness does not grow with depth as a lens makes it ({said}): shaken, enlarged or retouched. '
                     'Keep the sharp picture')
    others = [_solve(np.delete(distance, i), np.delete(blur, i), focal_px)[0] for i in range(len(blur))]
    focus_error, opening_error = _spread([o.focus_mm for o in others]), _spread([o.aperture_mm for o in others])
    if opening_error > MAX_OPENING_ERROR * lens.aperture_mm:
        raise NoLens(f'the depths do not agree on one lens: opening {lens.aperture_mm:.2f} +- {opening_error:.2f} mm ({said}). '
                     'Relief that the build lacks reads as blur: check camera and relief first, or keep the sharp picture')
    read = tuple((round(float(z), 1), round(float(b), 2), round(float(f), 2)) for z, b, f in zip(distance, blur, fitted))
    return Fit(lens, focus_error, opening_error, float(np.sqrt(np.mean((fitted - blur) ** 2))), even, read, long_side)
