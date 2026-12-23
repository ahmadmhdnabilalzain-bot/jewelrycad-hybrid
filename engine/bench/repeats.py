"""Repeated raised elements (domes, beads, bosses): the build's against the photo's, from the photo's camera.

    rows = {'front': [Mark(340, 330, 27), ...]}    # each row read OFF THE PHOTO in order: middle and width in px
    built = seen(camera, elements, metal)          # elements: [(middle of its top, normal, mm that SHOW)]
    report = compare(rows, built)                  # report['problems']: what differs row by row, each with its place
    overlay(photo, rows, built).save('check.png')  # LOOK: marks green, build blue

Only the photo's side is marked by hand: a blob finder locks onto highlights on polished gold (rehearsal_r3). Our side is
never searched for in a picture, it is projected, so its count and sizes are exact. Rows are compared, not elements one
by one: along a row the build's may sit half a step from the photo's and read the same. Mark every row of the region: built
elements off all the marked rows are reported as extra.
The mm that show is the footprint on the skin, not the ball's diameter: a half-sunk dome shows less than it measures.
Not for stones (bench.stones_compare) and not for granulation, whose grains are under a few pixels.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import trimesh
from PIL import Image, ImageDraw

from .camera import Camera
from .stones_seen import nearest

CORRIDOR = 1.2                # of the row's width: built elements this near its line belong to it (the nearest row takes each)
REACH = 0.7                   # of the row's width: a mark with a built element this near is covered
STRAY = (2.0, 2)              # within so many widths of a mark yet on no row, and so many of them: an extra file
COVERED = (0.5, 0.75)          # share of a row's marks covered: under the first it is missing, under the second broken
COUNT = (0.7, 1.35)           # built / photo elements of a row: outside this a reader counts another row, or a cluster
SIZE = (0.8, 1.25)            # built / photo width, medians: a mark read by eye is good to about a sixth
FACING = 0.25                 # cosine to the lens under which an element is seen edge-on and not judged
HIDDEN_MM = 0.4               # metal this far in front of an element's top hides it


@dataclass(frozen=True)
class Mark:
    x: float
    y: float
    width: float              # px


def seen(cam: Camera, elements, metal: trimesh.Trimesh) -> list[Mark]:
    """The built elements the camera sees, as marks. `metal` may be coarse: it only hides what lies behind it."""
    if not elements:
        return []
    tops = np.array([e[0] for e in elements], float)
    normals = np.array([e[1] for e in elements], float)
    px, depth = cam.project(tops)
    lens = cam.towards_viewer * cam.dist
    towards = (lens - tops) / np.linalg.norm(lens - tops, axis=1, keepdims=True)
    uv, z = cam.project(metal.vertices)
    w, h = int(cam.width), int(cam.height)
    front = nearest(np.column_stack([uv, z]), np.asarray(metal.faces), 0.0, 0.0, w, h)
    out = []
    for p, d, facing, element in zip(px, depth, (normals * towards).sum(1), elements):
        i, j = int(p[0]), int(p[1])
        if facing < FACING or not (0 <= i < w and 0 <= j < h) or front[j, i] > d + HIDDEN_MM:
            continue
        out.append(Mark(float(p[0]), float(p[1]), float(element[2] * cam.focal / (cam.dist - d))))
    return out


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
