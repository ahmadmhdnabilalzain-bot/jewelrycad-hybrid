"""The camera of a flat piece (pendant, earring, brooch, a flat disc) from a round stone or a known length.

    f = lens_from_photo('original.jpg')                                             # None: the file says nothing
    cams = camera_from_stone(photo.size, clicks, stone_mm=4.0, focal_px=f, nearer_px=(640, 910))  # round the girdle
    cam = camera_from_length(photo.size, [(212, 640), (868, 655)], length_mm=18.0, focal_px=f,
                             tilt_deg=tilts_from_round(photo.size, ring_clicks, f)[0], check=([a, b], 7.5))
    cam.band['scale_error_pct'], mm_error(cam, 60.0)                                # what a 60 mm length may be off
    s_v = trace.to_chart(cam, trace.Flat(0), pixels)                                # now read the piece in mm

The piece's face is the plane z = 0 (the stone's girdle plane), +Z towards the viewer, +X horizontal in the photo. The
piece's origin is where the lens's middle ray (the photo's centre) meets that plane, not the stone: find the stone with
`to_chart`. So the photo must not be cropped off-centre when `focal_px` is given.

A round stone gives TWO cameras, tipped one way or the other: its ellipse is the same for both. `nearer_px`, a pixel of
the piece that the photo shows to be nearer the lens (of a disc or a bezel, the edge whose side wall is seen), puts
the right one first. Without it, the first is the one with the lower side nearer (a product shot looking down); LOOK at
the overlay of both. `band['nearer_side_deg']` says where each puts the nearer side, anticlockwise from the photo's
right.

A known length gives the scale only, not the tilt. `tilts_from_round` reads the tilt from anything round that lies in
the face (a seat, a jump ring, a pearl cup), of any size; without it give `tilt_deg`, or the piece is read square on and
the error says so.

`focal_px` is the lens's focal length in photo pixels: `lens_from_photo` reads it from the ORIGINAL file (a cut-out has
lost it; a cropped photo's is wrong). Without it the lens is taken as long, which is right for studio renders; a phone
held close then reads the far parts of the piece too small.

Every camera states its error: `band['scale_error_pct']` (lengths in the face; `band['error_from']` names its parts),
`band['depth_error_pct_per_mm']` (for what stands above or below the face), and with a second length, `band['check_mm']`.
"""
from __future__ import annotations

from dataclasses import replace

import numpy as np
from PIL import Image

from .camera import Camera, facing
from .measure import Ellipse, circle_poses, fit_outline
from .trace import Flat

FILM_DIAGONAL_MM = 43.27     # the 35 mm frame that EXIF's equivalent focal length refers to
CLICK_PCT_PX = 250.0         # the scale is off by at most this / the reference's px, in %, 9 times of 10 (1 px clicks)
UNTOLD_TILT_PCT = 13.4       # lengths down a face tipped 30 degrees and read square on (1 - cos 30)
TOLD_TILT_PCT = 2.5          # a tilt read off a round outline 95 px wide: measured p90 2.8 % with the clicks, 40 deg
WARN_PCT = 3.0               # a scale error above this is warned of at the sign-off
UNKNOWN_LENS_MM = 150.0      # as near as a phone is held: without lens data, depth may be read as wrong as from here


def lens_from_photo(photo) -> float | None:
    """The focal length in pixels of the photo as taken (not cropped), from its EXIF; None: the file does not say."""
    with Image.open(photo) as im:
        f35 = im.getexif().get_ifd(0x8769).get(0xA405)         # FocalLengthIn35mmFilm
        return float(f35) * float(np.hypot(*im.size)) / FILM_DIAGONAL_MM if f35 else None


def mm_error(cam: Camera, length_mm: float) -> float:
    """mm that a length read in the face through this camera may be off."""
    return length_mm * cam.band['scale_error_pct'] / 100


def camera_line(cam: Camera) -> tuple[str, bool]:
    """(the line the sign-off prints, whether it warns): the camera's stated error; a warning over WARN_PCT where no second
    known length came out within it."""
    pct = cam.band.get('scale_error_pct')
    if pct is None:
        return 'camera: scale error not stated (only camera_from_stone, camera_from_length and link_cameras state one)', False
    check = cam.band.get('check_pct')
    said = 'no second known length' if check is None else f'a second known length is {check:.1f} % off'
    asked = f'; {cam.band["question"]}' if 'question' in cam.band else ''
    return f'camera: millimetres may be off by {pct:.1f} % ({said}){asked}', pct > WARN_PCT and (check is None or check > WARN_PCT)


def _stated(band: dict, reference_px: float, focal_px: float | None, dist: float, tilt_known: bool) -> dict:
    parts = {'clicks': round(CLICK_PCT_PX / reference_px, 2)}
    if tilt_known is None:
        parts['tilt not told (up to 30 deg)'] = UNTOLD_TILT_PCT
    elif tilt_known == 'told':
        parts['tilt as told'] = TOLD_TILT_PCT
    return {**band, 'error_from': parts, 'scale_error_pct': round(float(sum(parts.values())), 2),
            'depth_error_pct_per_mm': 0.0 if focal_px else round(100 / UNKNOWN_LENS_MM, 2)}


def _lens(size_px, focal: float | None) -> None:
    if focal is not None and focal <= 0:
        raise ValueError(f'focal_px {focal}: give the focal length in photo pixels, or leave it out for a long lens')
    if min(size_px) <= 0:
        raise ValueError(f'size_px {tuple(size_px)}: give the photo\'s (width, height)')


def _camera(size_px, dist: float, focal: float, tilt_deg, band: dict) -> Camera:
    """`facing`, with this lens's distance and focal length."""
    centre = (size_px[0] / 2, size_px[1] / 2)
    return replace(facing(size_px, dist / focal, centre, tilt_deg), dist=float(dist), focal=float(focal), band=band)


def camera_from_stone(size_px, outline, stone_mm: float, focal_px: float | None = None,
                      nearer_px=None) -> list[Camera]:
    """Both cameras that a round girdle of `stone_mm` allows. outline: clicked pixels (n × 2) or a measure.Ellipse."""
    _lens(size_px, focal_px)
    if stone_mm <= 0:
        raise ValueError(f'stone_mm {stone_mm}: give the round stone\'s diameter in mm')
    ellipse = outline if isinstance(outline, Ellipse) else fit_outline(outline)[0]
    long_dist = facing(size_px, 1.0, (0, 0)).dist
    focal = focal_px or long_dist * ellipse.major_px / stone_mm
    probe = _camera(size_px, long_dist, focal, (0, 0), {})
    out = []
    for normal, centre, radius in circle_poses(probe, ellipse):
        nx, ny, nz = normal
        if nz < 0.05:
            raise ValueError('the stone is seen edge-on: use a photo that sees its face, or camera_from_length')
        dist = -(normal @ centre) * (stone_mm / 2 / radius) / nz
        tilt = (np.degrees(np.arctan2(-ny, nz)), np.degrees(np.arcsin(nx)))        # as `facing` turns the piece
        band = {'tilt_deg': round(float(np.degrees(np.arccos(min(nz, 1.0)))), 1),
                'nearer_side_deg': round(float(np.degrees(np.arctan2(-ny, -nx))), 1)}
        band = _stated(band, ellipse.major_px, focal_px, dist, 'read')
        out.append((float(ny), _camera(size_px, dist, focal, tilt, band)))
    cams = [c for _, c in sorted(out, key=lambda q: -q[0])]
    if nearer_px is None:
        return cams
    depths = [_nearness(c, nearer_px, ellipse.centre_px) for c in cams]
    if abs(depths[0] - depths[1]) < 0.02 * stone_mm:
        raise ValueError(f'nearer_px {tuple(nearer_px)} does not tell the two readings apart: click a point further '
                         'from the stone, across its long axis')
    return cams if depths[0] > depths[1] else cams[::-1]


def _nearness(cam: Camera, pixel, stone_px) -> float:
    """How much nearer the lens (mm) the piece is at `pixel` than under the stone."""
    pts = Flat(0).hit(*cam.rays(np.array([pixel, stone_px], float)))
    depth = cam.project(pts)[1]
    return float(depth[0] - depth[1])


def tilts_from_round(size_px, outline, focal_px: float | None = None, nearer_px=None) -> list[tuple[float, float]]:
    """Both tilts (as `tilt_deg`) that the outline of anything round in the face allows, whatever its size; `nearer_px`
    as in `camera_from_stone` puts the right one first."""
    ellipse = outline if isinstance(outline, Ellipse) else fit_outline(outline)[0]
    cams = camera_from_stone(size_px, ellipse, 1.0, focal_px=focal_px)
    if nearer_px is not None:         # no refusal here: where the two cannot be told apart, either reads lengths alike
        cams.sort(key=lambda c: -_nearness(c, nearer_px, ellipse.centre_px))
    return [(float(np.degrees(np.arctan2(-c.rot[1, 2], c.rot[2, 2]))), float(np.degrees(np.arcsin(c.rot[0, 2]))))
            for c in cams]                                                  # `facing`'s two turns, off the face's normal


def camera_from_length(size_px, ends_px, length_mm: float, tilt_deg=None,
                       focal_px: float | None = None, check=None) -> Camera:
    """ends_px: the two ends, in the photo, of a length of `length_mm` that lies in the piece's face. tilt_deg: None
    where nothing tells it (read square on, and the stated error covers 30 degrees). check: (ends, mm) of a second length
    in the face, read through the camera: `band['check_mm']` is what it comes out wrong by."""
    _lens(size_px, focal_px)
    a, b = np.asarray(ends_px, float)
    px = float(np.linalg.norm(a - b))
    if px < 2 or length_mm <= 0:
        raise ValueError(f'ends {np.asarray(ends_px).tolist()} and length {length_mm}: click two places apart and give '
                         'the mm between them')
    focal = focal_px or facing(size_px, 1.0, (0, 0)).dist * px / length_mm
    told = tilt_deg is not None
    tilt_deg = tilt_deg if told else (0.0, 0.0)
    unit = _camera(size_px, 1.0, focal, tilt_deg, {})      # on a plane through the origin, lengths grow with distance
    ends = Flat(0).hit(*unit.rays(np.array([a, b])))
    dist = length_mm / np.linalg.norm(ends[0] - ends[1])
    band = _stated({'tilt_deg': round(float(np.degrees(np.arccos(unit.rot[2, 2]))), 1)}, px, focal_px, dist, 'told' if told else None)
    cam = _camera(size_px, dist, focal, tilt_deg, band)
    if check is not None:
        other, mm = check
        got = Flat(0).hit(*cam.rays(np.asarray(other, float)))
        band['check_mm'] = round(float(np.linalg.norm(got[0] - got[1]) - mm), 3)
        band['check_pct'] = round(abs(band['check_mm']) / mm * 100, 2)
        band['scale_error_pct'] = max(band['scale_error_pct'], band['check_pct'])
    return cam
