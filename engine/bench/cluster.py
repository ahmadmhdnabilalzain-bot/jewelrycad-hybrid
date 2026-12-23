"""A flower of rounds (one stone, six round it) found from its seven centres on the photo.

    fit = cluster.fit_flower(cam, centre_px, petal_px)
    fit.places()   # seven (x, y, z) girdle points, centre first; fit.pitch, fit.turn_deg, fit.lift, fit.rms_px

Seven points in one photo fix the flower's place, tilt, turn, pitch and how far the middle stone stands above the six.
Assuming one flat plane for all seven is the usual mistake: rg193 fitted flat was out by 8 px, with the lift by 2 px.
The camera is the piece's own (bench/camera.py); the flower's middle is held on the finger's middle plane (y = 0) and
near upright, which one view alone does not fix.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.optimize import least_squares, linear_sum_assignment

MAX_RMS_PX = 6.0             # worse than this: the centres were misread, or it is not a 1 + 6 flower
UPRIGHT_PX_PER_RAD = 80.0    # weak pull towards a flower square to +Z
MIDDLE_PX_PER_MM = 40.0      # weak pull towards the finger's middle plane


@dataclass(frozen=True)
class Flower:
    centre: np.ndarray       # the six petals' middle, piece mm
    normal: np.ndarray       # the flower's axis
    pitch: float             # middle to petal, mm
    turn_deg: float          # the first petal's angle from the flower's +x, 0..60
    lift: float              # the middle stone above the petals, mm
    rms_px: float
    n: int = 6               # petals

    def places(self) -> np.ndarray:
        """(n + 1, 3): the middle stone first, then the petals."""
        e1 = np.cross([0.0, 1.0, 0.0], self.normal)
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(self.normal, e1)
        a = np.radians(self.turn_deg + 360.0 / self.n * np.arange(self.n))
        petals = self.centre + self.pitch * (np.cos(a)[:, None] * e1 + np.sin(a)[:, None] * e2)
        return np.vstack([self.centre + self.lift * self.normal, petals])


def _flower(q: np.ndarray, rms: float = 0.0, n: int = 6) -> Flower:
    cx, cy, cz, tx, ty, turn, pitch, lift = q
    normal = np.array([np.sin(tx), np.sin(ty), 1.0])
    return Flower(np.array([cx, cy, cz]), normal / np.linalg.norm(normal), float(pitch),
                  float(np.degrees(turn) % (360.0 / n)), float(lift), rms, n)


def _miss(q: np.ndarray, cam, pixels: np.ndarray, ring: bool = True) -> np.ndarray:
    """Pixel misses of the seven stones (petals paired to their nearest reading), then the weak priors."""
    seen = cam.project(_flower(q, n=len(pixels) - 1).places())[0]
    i, j = linear_sum_assignment(np.linalg.norm(seen[1:, None] - pixels[None, 1:], axis=2))
    priors = [MIDDLE_PX_PER_MM * q[1], UPRIGHT_PX_PER_RAD * q[3], UPRIGHT_PX_PER_RAD * q[4]]
    return np.r_[seen[0] - pixels[0], (seen[1:][i] - pixels[1:][j]).ravel(), priors if ring else []]


def fit_flower(cam, centre_px, petal_px, height_guess: float = 12.0, pitch_guess: float = 1.7,
               ring: bool = True) -> Flower:
    """centre_px: the middle stone's centre; petal_px: the others (four or more, equally spaced), any order. Photo pixels.
    height_guess (mm above the finger's axis) only starts the search. ring=False: the flower is on no finger (pendant,
    earring), with no pull to the finger's middle plane or to +Z. Raises when the readings are no flower."""
    petals = np.asarray(petal_px, float)
    if petals.ndim != 2 or petals.shape[1] != 2 or len(petals) < 4:
        raise ValueError(f'fit_flower needs four or more petal centres (x, y), got an array of shape {petals.shape}')
    pixels = np.vstack([np.asarray(centre_px, float), petals])
    starts = [np.array([0.0, 0.0, height_guess + dz, 0.0, 0.0, turn, pitch_guess, 0.3])
              for dz in (-1.0, 0.0, 1.0) for turn in np.radians(np.arange(4) * 90.0 / len(petals))]
    best = min((least_squares(_miss, s, args=(cam, pixels, ring)) for s in starts), key=lambda r: r.cost)
    rms = float(np.sqrt(np.mean(best.fun[:2 * len(pixels)] ** 2)))
    if rms > MAX_RMS_PX:
        raise ValueError(f'fit_flower: {rms:.1f} px rms over the centres (limit {MAX_RMS_PX}); '
                         'check the centre reading is first and each petal is on its stone')
    return _flower(best.x, rms, len(petals))
