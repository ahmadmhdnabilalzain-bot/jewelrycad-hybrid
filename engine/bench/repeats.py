"""Repeated raised elements (domes, beads, bosses): the build's against the photo's, from the photo's camera.

    rows = {'front': [Mark(340, 330, 27), ...]}    # each row read OFF THE PHOTO in order: middle and width in px
    built = seen(camera, elements, metal)          # elements: [(middle of its top, normal, mm across its foot)]
    report = compare(rows, built)                  # report['problems']: what differs row by row, each with its place
    overlay(photo, rows, built).save('check.png')  # LOOK: marks green, build blue

Only the photo's side is marked by hand: a blob finder locks onto highlights on polished gold (rehearsal_r3). Our side is
never searched for in a picture, it is projected, so its count is exact and its size is that of the bump as it SHOWS from
this camera (`seen`), not the footprint drawn for it. Rows are compared, not elements one
by one: along a row the build's may sit half a step from the photo's and read the same. Mark every row of the region: built
elements off all the marked rows are reported as extra.
The third number of an element is its footprint on the skin in mm, not the ball's diameter.
Not for stones (bench.stones_compare) and not for granulation, whose grains are under a few pixels.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import trimesh
from PIL import Image, ImageDraw
from scipy.spatial import cKDTree

from .camera import Camera
from .stones_seen import nearest

CORRIDOR = 1.2                # of the row's width: built elements this near its line belong to it (the nearest row takes each)
REACH = 0.7                   # of the row's width: a mark with a built element this near is covered
STRAY = (2.0, 2)              # within so many widths of a mark yet on no row, and so many of them: an extra file
COVERED = (0.5, 0.75)          # share of a row's marks covered: under the first it is missing, under the second broken
COUNT = (0.7, 1.35)           # built / photo elements of a row: outside this a reader counts another row, or a cluster
SIZE = (0.8, 1.25)            # built / photo width, medians: a mark read by eye is good to about a sixth
FINE = 2                      # depth pixels per photo pixel
FOOT_SHARE = 0.3              # of the height a bump stands: under this is the soft foot where it leaves the skin, which does
LIFT_MM = 0.03                # not read as part of it; and under this many mm nothing does
RING = (1.1, 1.8)             # of the element's radius: where its skin is fitted
REACH_PX = 1.6                # of the element's radius: the window looked at
HIDDEN_SHARE = 0.25           # of its disc: with less than this showing an element is not seen
SAMPLES_PER_MM2, SAMPLES_MAX = 150, 600_000


@dataclass(frozen=True)
class Mark:
    x: float
    y: float
    width: float              # px


def seen(cam: Camera, elements, metal: trimesh.Trimesh) -> list[Mark]:
    """The built elements the camera sees, as marks: each as wide as the disc with the area of its bump that SHOWS.

    A pixel belongs to a bump when the metal nearest to the lens there stands over the skin round the element, so what is
    seen edge-on, sunk, run into a neighbour or hidden shows as small as a reader sees it. `metal` needs the full relief."""
    if not elements:
        return []
    samples = trimesh.sample.sample_surface(metal, int(min(metal.area * SAMPLES_PER_MM2, SAMPLES_MAX)), seed=0)[0]
    tree = cKDTree(samples)
    tops = np.array([e[0] for e in elements], float)
    radii = np.array([e[2] / 2 for e in elements], float)
    uv, z = cam.project(metal.vertices)
    width, height = int(cam.width) * FINE, int(cam.height) * FINE
    front = nearest(np.column_stack([uv * FINE, z]), np.asarray(metal.faces), 0.0, 0.0, width, height)
    out = []
    for i, (top, radius) in enumerate(zip(tops, radii)):
        n = np.array(elements[i][1], float) / np.linalg.norm(elements[i][1])
        t1 = np.cross(n, (0.0, 0.0, 1.0) if abs(n[2]) < 0.9 else (1.0, 0.0, 0.0))
        t1 /= np.linalg.norm(t1)
        frame = np.stack([t1, np.cross(n, t1), n])                              # rows: across, across, out
        (u, v), depth = cam.project(top)
        reach = REACH_PX * radius * cam.focal / (cam.dist - depth)
        i0, i1 = max(int((u - reach) * FINE), 0), min(int((u + reach) * FINE) + 1, width)
        j0, j1 = max(int((v - reach) * FINE), 0), min(int((v + reach) * FINE) + 1, height)
        skin = _skin(samples[tree.query_ball_point(top, RING[1] * radius * 1.5)], frame, i, tops, radii)
        if i0 >= i1 or j0 >= j1 or skin is None:
            continue
        x, y = np.meshgrid((np.arange(i0, i1) + .5) / FINE, (np.arange(j0, j1) + .5) / FINE)
        d = front[j0:j1, i0:i1]
        shown = np.isfinite(d)
        scale = cam.focal / (cam.dist - d[shown])
        view = np.stack([(x[shown] - cam.cx) / scale, -(y[shown] - cam.cy) / scale, d[shown]], 1)
        local = (view @ cam.rot - top) @ frame.T
        off = np.hypot(local[:, 0], local[:, 1]) / radius
        near = (off < 1.15) & (np.abs(local[:, 2]) < 2 * radius)
        over = local[:, 2] - _quadric(local) @ skin
        standing = np.percentile(over[near], 98) if near.any() else 0.0
        bump = near & (over > max(FOOT_SHARE * standing, LIFT_MM))
        for j in np.flatnonzero(np.linalg.norm(tops - top, axis=1) < 2.5 * radius + radii):        # a pixel has one owner
            if j != i and bump.any():
                there = view[bump] @ cam.rot - tops[j]
                flat = there - np.outer(there @ elements[j][1], elements[j][1]) / np.dot(elements[j][1], elements[j][1])
                bump[np.flatnonzero(bump)[np.linalg.norm(flat, axis=1) / radii[j] < off[bump]]] = False
        area = bump.sum() / FINE ** 2
        if area < HIDDEN_SHARE * np.pi * (radius * cam.focal / (cam.dist - depth)) ** 2:
            continue
        out.append(Mark(float(u), float(v), float(2 * np.sqrt(area / np.pi))))
    return out


def _quadric(local: np.ndarray) -> np.ndarray:
    x, y = local[:, 0], local[:, 1]
    return np.stack([np.ones_like(x), x, y, x * x, x * y, y * y], 1)


def _skin(points: np.ndarray, frame: np.ndarray, i: int, tops: np.ndarray, radii: np.ndarray) -> np.ndarray | None:
    """The surface the element stands on, as height over its top's tangent plane: fitted to the metal in a ring round it,
    other elements left out. None where there is too little bare skin to say."""
    local = (points - tops[i]) @ frame.T
    off = np.hypot(local[:, 0], local[:, 1]) / radii[i]
    keep = (off > RING[0]) & (off < RING[1]) & (np.abs(local[:, 2]) < 2 * radii[i])
    for j in np.flatnonzero(np.linalg.norm(tops - tops[i], axis=1) < RING[1] * radii[i] + radii):
        if j != i:
            keep &= np.linalg.norm(points - tops[j], axis=1) > 1.05 * radii[j]
    if keep.sum() < 30:
        return None
    a, h = _quadric(local[keep]), local[keep, 2]
    fit = np.linalg.lstsq(a, h, rcond=None)[0]
    for _ in range(3):                                     # what stands off the first fit is a neighbour's relief
        near = np.abs(a @ fit - h) < max(2 * np.median(np.abs(a @ fit - h)), LIFT_MM)
        fit = np.linalg.lstsq(a[near], h[near], rcond=None)[0]
    return fit


def _array(marks: list[Mark]) -> np.ndarray:
    return np.array([(m.x, m.y, m.width) for m in marks], float).reshape(-1, 3)


def _off_line(points: np.ndarray, line: np.ndarray) -> np.ndarray:
    """Distance of each point from the line through a row's marks (from the mark, for a row of one)."""
    if len(line) == 1:
        return np.linalg.norm(points - line[0], axis=1)
    a, d = line[:-1], np.diff(line, axis=0)
    t = np.clip(((points[:, None] - a) * d).sum(2) / (d * d).sum(1), 0.0, 1.0)
    return np.linalg.norm(points[:, None] - (a + t[..., None] * d), axis=2).min(1)


def compare(rows: dict[str, list[Mark]], built: list[Mark]) -> dict:
    """{'rows': {name: {'photo', 'build', 'covered', 'size'}}, 'problems'}; no problem = the rows read alike."""
    if not rows or not all(rows.values()):
        raise ValueError('repeats.compare: an empty row: read the elements off the photo first')
    got = _array(built)
    names = list(rows)
    widths = np.array([np.median(_array(rows[n])[:, 2]) for n in names])
    off = np.stack([_off_line(got[:, :2], _array(rows[n])[:, :2]) / w for n, w in zip(names, widths)], 1)
    owner = np.where(off.min(1) <= CORRIDOR, off.argmin(1), -1) if len(got) else np.zeros(0, int)
    out, problems = {}, []
    for k, (name, width) in enumerate(zip(names, widths)):
        want, mine = _array(rows[name]), got[owner == k]
        covered = float(np.mean([(np.linalg.norm(got[:, :2] - m[:2], axis=1) <= REACH * width).any() for m in want]))
        size = float(np.median(mine[:, 2]) / width) if len(mine) else 0.0
        out[name] = {'photo': len(want), 'build': len(mine), 'covered': round(covered, 2), 'size': round(size, 2)}
        x, y = want[:, :2].mean(0)
        at = f'row "{name}" at ({x:.0f}, {y:.0f}) px'
        if covered < COVERED[0]:
            problems.append(f'{at}: missing ({covered:.0%} of it is there)')
            continue
        if covered < COVERED[1]:
            problems.append(f'{at}: broken ({covered:.0%} of it is there)')
        if not COUNT[0] <= len(mine) / len(want) <= COUNT[1]:
            word = 'a cluster' if len(mine) > len(want) else 'too few'
            problems.append(f'{at}: {len(mine)} where the photo has {len(want)}: {word}')
        if len(mine) and not SIZE[0] <= size <= SIZE[1]:
            problems.append(f'{at}: {"too small" if size < 1 else "too large"} ({size:.2f} of the photo\'s width)')
    marks = np.concatenate([_array(rows[n]) for n in names])
    loose = got[owner < 0]
    if len(loose):
        loose = loose[np.linalg.norm(loose[:, None, :2] - marks[None, :, :2], axis=2).min(1) <= STRAY[0] * np.median(widths)]
    if len(loose) >= STRAY[1]:
        x, y = loose[:, :2].mean(0)
        problems.append(f'{len(loose)} extra, on none of the rows, around ({x:.0f}, {y:.0f}) px')
    return {'rows': out, 'problems': problems}


def overlay(photo: Image.Image, rows: dict[str, list[Mark]], built: list[Mark], scale: int = 2) -> Image.Image:
    """The photo with the marks (green) and the built elements (blue) drawn on it."""
    out = photo.convert('RGB').resize((photo.width * scale, photo.height * scale))
    draw = ImageDraw.Draw(out)
    for items, colour in (([m for r in rows.values() for m in r], (0, 255, 0)), (built, (0, 90, 255))):
        for m in items:
            r = m.width / 2
            draw.ellipse([scale * (m.x - r), scale * (m.y - r), scale * (m.x + r), scale * (m.y + r)],
                         outline=colour, width=2)
    return out
