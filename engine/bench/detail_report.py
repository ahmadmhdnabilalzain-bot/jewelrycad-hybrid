"""Which casting fails the quality gate's print detail, and where on it: run it on the delivered metal before the
sign-off.

    python -m bench.detail_report piece.stl          # from engine/; exit 1 when the gate or a casting fails
    print(detail_report.text(detail_report.report(metal)))

The gate (cad.quality.detail_check) grades the whole mesh, so a fine casting can hide a coarse one, and the place it
names is the coarsest chord, whatever failed. Here each casting (a connected body) is graded by that same function on
its own, and each printer grade it fails (chord, detail edge, turn) gets its own places, read from the very facet pairs
the grade is taken over (detail_metrics.graded_pairs). The gate's verdict on the whole mesh is printed too: it is the
one the sign-off gives, and this report changes neither.

A place is a SPOT_CELL_MM cell that fails the bar by itself (its own percentile is over it) and holds at least
quality.PLACE_MIN_SAMPLES over-bar pairs, so a lone sliver is not named. Places are ordered by their own value, worst
first; "pairs over" says how much of the casting's failure each one holds.

Why a turn fails (shallow steps or deep ones) is bench.facets' question: run it on the casting named here
(split_castings gives them in the report's order).
"""
from __future__ import annotations

import sys
from dataclasses import dataclass

import numpy as np
import trimesh

import detail_metrics as DM
from cad import quality
from castability import DEBRIS_FACES
import shells as _canon

SPOTS = 5
# printer grade (detail_metrics.PRINTER_GRADES): its number in a measurement, its bar in PRINTER, its unit
READ = {'chord': (lambda m: m['chord_um']['p95'], 'chord_um', 'um'),
        'edge': (lambda m: m['detail_edge_mm']['p95'], 'detail_edge_mm', 'mm'),
        'turn': (lambda m: m['turn_surface_deg'], 'turn_deg', 'deg')}


@dataclass(frozen=True)
class Spot:
    where: tuple[float, float, float]   # mm, on an over-bar edge of the casting
    local: float                        # the grade's percentile over the pairs of this cell
    over: int                           # pairs of this cell over the bar


@dataclass(frozen=True)
class Grade:
    name: str
    value: float
    bar: float
    unit: str
    over: int                           # pairs of the whole casting over the bar
    spots: list[Spot]


@dataclass(frozen=True)
class Casting:
    faces: int
    centre: tuple[float, float, float]
    size: tuple[float, float, float]
    closed: bool
    volume_mm3: float                   # negative: the skin of a sealed cavity
    gate_lines: list[str]               # detail_check's fail texts for this casting alone
    grades: list[Grade]                 # the printer grades among them, with places


@dataclass(frozen=True)
class Report:
    whole_lines: list[str]              # detail_check's fail texts on the whole mesh: what the sign-off says
    castings: list[Casting]             # largest first
    debris: int                         # shells under castability.DEBRIS_FACES faces, not graded


def _xyz(point) -> tuple[float, float, float]:
    return tuple(round(float(x), 3) for x in point)


def split_castings(mesh: trimesh.Trimesh) -> tuple[list[trimesh.Trimesh], int]:
    """The connected bodies, largest area first, and how many debris shells were left out."""
    shells = _canon.split(mesh)
    bodies = [s for s in shells if len(s.faces) >= DEBRIS_FACES]
    return sorted(bodies, key=lambda s: -s.area), len(shells) - len(bodies)


def worst_spots(points: np.ndarray, values: np.ndarray, bar: float, n: int = SPOTS) -> list[Spot]:
    """Up to n places of a failing grade, worst local value first; a cell touching a chosen one is skipped, so the
    places differ."""
    over = values > bar
    if not over.any():
        raise ValueError(f'a failing grade with no pair over its bar {bar}: the grade and its pairs disagree')
    cells, of = np.unique(np.floor(points / DM.SPOT_CELL_MM).astype(np.int64), axis=0, return_inverse=True)
    of = of.reshape(-1)
    held = np.bincount(of[over], minlength=len(cells))
    order = np.argsort(of, kind='stable')
    local = np.array([np.percentile(values[i], DM.GRADE_PCT)
                      for i in np.split(order, np.cumsum(np.bincount(of))[:-1])])
    named = (local > bar) & (held >= min(quality.PLACE_MIN_SAMPLES, held[local > bar].max(initial=0)))
    spots, taken = [], []
    for c in sorted(np.flatnonzero(named), key=lambda c: (-local[c], -held[c])):
        if len(spots) == n:
            break
        if any(np.abs(cells[c] - cells[t]).max() <= 1 for t in taken):
            continue
        bad = points[(of == c) & over]
        middle = bad[np.argmin(np.linalg.norm(bad - np.median(bad, axis=0), axis=1))]   # a point of the surface
        taken.append(c)
        spots.append(Spot(_xyz(middle), float(local[c]), int(held[c])))
    if not spots:
        raise ValueError(f'a failing grade with no {DM.SPOT_CELL_MM} mm cell over its bar {bar}')
    return spots


def failing_grades(body: trimesh.Trimesh, measured: dict, gate_lines: list[str]) -> list[Grade]:
    failed = [g for g, start in DM.PRINTER_GRADES.items() if any(line.startswith(start) for line in gate_lines)]
    if not failed:
        return []
    pairs = DM.graded_pairs(body)
    out = []
    for name in failed:
        value, key, unit = READ[name]
        points, values = pairs[name]
        bar = DM.PRINTER[key]
        out.append(Grade(name, value(measured), bar, unit, int((values > bar).sum()), worst_spots(points, values, bar)))
    return out


def grade_casting(body: trimesh.Trimesh, stones=()) -> Casting:
    measured = DM.measure(body, stones=stones)
    lines = quality.detail_check(body, measured=measured)['failing']
    return Casting(len(body.faces), _xyz(body.bounds.mean(axis=0)), _xyz(body.extents), bool(body.is_watertight),
                   round(float(body.volume), 2), lines, failing_grades(body, measured, lines))


def report(mesh: trimesh.Trimesh, stones=()) -> Report:
    bodies, debris = split_castings(mesh)
    if not bodies:
        raise ValueError(f'detail report: no body of {DEBRIS_FACES}+ faces in a mesh of {len(mesh.faces)} faces')
    return Report(quality.detail_check(mesh, stones=stones)['failing'], [grade_casting(b, stones) for b in bodies], debris)


def passed(r: Report) -> bool:
    return not r.whole_lines and not any(c.gate_lines for c in r.castings)


def _triple(p, sep=', ') -> str:
    return sep.join(f'{x:g}' for x in p)


def _casting_text(number: int, c: Casting) -> list[str]:
    kind = 'open surface, ' if not c.closed else 'sealed cavity skin, ' if c.volume_mm3 < 0 else ''
    out = [f'casting {number}: {"FAIL" if c.gate_lines else "pass"}  ({kind}{_triple(c.size, " x ")} mm, centre '
           f'({_triple(c.centre)}), {c.faces} faces)']
    out += [f'  gate: {line}' for line in c.gate_lines]
    for g in c.grades:
        out.append(f'  {g.name}: {g.value:g} {g.unit} > bar {g.bar:g} {g.unit}; {g.over} facet pairs over, worst places:')
        out += [f'    {i}. at ({_triple(s.where)}) mm  local p{DM.GRADE_PCT} {s.local:.4g} {g.unit}  '
                f'{s.over} pairs over ({100 * s.over / g.over:.1f} %)' for i, s in enumerate(g.spots, 1)]
    return out


def text(r: Report) -> str:
    out = [f'gate on the whole mesh, detail: {"FAIL: " + "; ".join(r.whole_lines) if r.whole_lines else "pass"}']
    if r.debris:
        out.append(f'{r.debris} debris shells under {DEBRIS_FACES} faces not graded')
    for number, c in enumerate(r.castings, 1):
        out += _casting_text(number, c)
    return '\n'.join(out)


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print('usage: python -m bench.detail_report MESH', file=sys.stderr)
        return 2
    r = report(trimesh.load(argv[0], force='mesh'))
    print(text(r))
    return 0 if passed(r) else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
