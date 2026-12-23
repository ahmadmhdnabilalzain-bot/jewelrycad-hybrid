"""The camera of a flat piece (pendant, earring, brooch, a flat disc) from a round stone or a known length.

    cams = camera_from_stone(photo.size, clicks, stone_mm=4.0, nearer_px=(640, 910))   # clicks round the girdle
    cam = camera_from_length(photo.size, [(212, 640), (868, 655)], length_mm=18.0)
    s_v = trace.to_chart(cams[0], trace.Flat(0), pixels)                               # now read the piece in mm

The piece's face is the plane z = 0 (the stone's girdle plane), +Z towards the viewer, +X horizontal in the photo. The
piece's origin is where the lens's middle ray (the photo's centre) meets that plane, not the stone: find the stone with
`to_chart`. So the photo must not be cropped off-centre when `focal_px` is given.

A round stone gives TWO cameras, tipped one way or the other: its ellipse is the same for both. `nearer_px`, a pixel of
the piece that the photo shows to be nearer the lens (of a disc or a bezel, the edge whose side wall is seen), puts
the right one first. Without it, the first is the one with the lower side nearer (a product shot looking down); LOOK at
the overlay of both. `band['nearer_side_deg']` says where each puts the nearer side, anticlockwise from the photo's
right.

A known length gives the scale only, not the tilt: square on unless `tilt_deg` says otherwise (bench.camera.facing).

`focal_px` is the lens's focal length in photo pixels (from the file's EXIF). Without it the lens is taken as long,
which is right for studio renders; a phone held close then reads the far parts of the piece too small.
"""
from __future__ import annotations

from dataclasses import replace

import numpy as np

from .camera import Camera, facing
from .measure import Ellipse, circle_poses, fit_outline
from .trace import Flat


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


def camera_from_length(size_px, ends_px, length_mm: float, tilt_deg=(0.0, 0.0),
                       focal_px: float | None = None) -> Camera:
    """ends_px: the two ends, in the photo, of a length of `length_mm` that lies in the piece's face."""
    _lens(size_px, focal_px)
    a, b = np.asarray(ends_px, float)
    px = float(np.linalg.norm(a - b))
    if px < 2 or length_mm <= 0:
        raise ValueError(f'ends {np.asarray(ends_px).tolist()} and length {length_mm}: click two places apart and give '
                         'the mm between them')
    focal = focal_px or facing(size_px, 1.0, (0, 0)).dist * px / length_mm
    unit = _camera(size_px, 1.0, focal, tilt_deg, {})      # on a plane through the origin, lengths grow with distance
    ends = Flat(0).hit(*unit.rays(np.array([a, b])))
    dist = length_mm / np.linalg.norm(ends[0] - ends[1])
    return _camera(size_px, dist, focal, tilt_deg, {'tilt_deg': round(float(np.degrees(np.arccos(unit.rot[2, 2]))), 1)})
