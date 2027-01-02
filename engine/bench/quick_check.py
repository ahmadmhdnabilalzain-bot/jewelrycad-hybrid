"""The checks that stop builds most often, in about a minute, at the sign-off's own limits.

    uv run --no-sync python -m bench.quick_check ../agent/pieces/<id>/build.py photo.jpg     # from engine/
    rep = quick_check(piece);  rep.refused, rep.thin, rep.seconds                            # piece: bench.piece.Piece

Run it after every change; `checklist.sign_off` decides. Each check calls the function sign_off calls and holds no limit of
its own, so what is refused here is refused there; what passes here has only passed these checks (NOT_CHECKED lists the
rest). Every place is named: which casting, and the fill or bought part nearest to it.
"""
from __future__ import annotations

import inspect
import re
import io
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

import castability
import export
import final_check
import seats
from cad import quality

from . import checklist, detail_report, finish, machines, nicks, stone_gap
from .piece import Piece

NOT_CHECKED = (
    'export: open edges and pinches of the written STL, and what closing them adds to the metal; the 3DM and the spec sheet',
    'size and weight: ring size, band, bracelet or earring length, grams',
    'stones: seats, whether they are held, their count and the order of setting',
    "a pendant's bail and how it hangs; a bracelet's links",
    'surface (lumps, polish) and content of the quality gate',
    'V cuts, and crevices that only the second and third sampling of the skin find (machines)',
    'the lightweight version, but for the metal checks the command runs on it; whether it is the piece in the photo')
PLACE = re.compile(r'[(\[](-?\d+(?:\.\d+)?), (-?\d+(?:\.\d+)?), (-?\d+(?:\.\d+)?)[)\]]')      # how every check writes a place


@dataclass
class QuickReport:
    refused: list[str] = field(default_factory=list)      # each one also stops sign_off
    thin: list[str] = field(default_factory=list)         # thinner than a casting service takes, not refused by itself
    seconds: dict[str, float] = field(default_factory=dict)


# ------------------------------------------------------------------------------------------------- naming a place

class Places:
    """Which casting a place lies on, and the fill or bought part nearest to it."""

    def __init__(self, piece: Piece):
        metal = piece.metal
        edges = np.asarray(metal.faces)[:, [0, 1, 1, 2]].reshape(-1, 2)
        n = len(metal.vertices)
        self._casting = connected_components(coo_matrix((np.ones(len(edges)), edges.T), shape=(n, n)), directed=False)[1]
        self._count = np.bincount(self._casting)
        self._metal = cKDTree(metal.vertices)
        self._names = [f'fill {i} {name}' for i, (name, _) in enumerate(piece.fills, 1)]
        self._names += [f'bought part {name}' for name, _ in piece.findings]
        parts = [mesh.vertices for _, mesh in (*piece.fills, *piece.findings)]
        empty = [name for name, part in zip(self._names, parts) if not len(part)]
        if empty:
            raise ValueError(f'quick_check: {", ".join(empty)}: empty mesh, the build made no geometry for it')
        self._owner = np.repeat(np.arange(len(parts)), [len(p) for p in parts])
        self._parts = cKDTree(np.concatenate(parts)) if parts else None

    def name(self, at) -> str:
        body = self._casting[self._metal.query(at)[1]]
        rank = 1 + int((self._count > self._count[body]).sum())
        said = f'body {rank} of {int((self._count > 0).sum())} by faces'
        if self._parts is None:
            return said
        gap, near = self._parts.query(at)
        return f'{said}, {gap:.1f} mm from {self._names[self._owner[near]]}'

    def named(self, line: str) -> str:
        """The line with every place in it named."""
        return PLACE.sub(lambda m: f'{m[0]} [{self.name([float(v) for v in m.groups()])}]', line)


# ----------------------------------------------------------------------------------------------------- the checks

def _expected(piece: Piece) -> final_check.Expected:
    return checklist.expected(piece.order, piece.photo_stones, castings=tuple(c[1] for c in piece.castings))


def _said(results: list) -> list[str]:
    """Each failed result as the sign-off words it, then, where it has more than one place, every place."""
    return [said for r in results if not r.ok
            for said in (r.line(), *(f'{r.name}, place {i} of {len(r.places)}: {p}'
                                     for i, p in enumerate(r.places, 1) if len(r.places) > 1))]


def stray_and_overlap(piece: Piece) -> list[str]:
    """Stray bodies, sealed and undrained hollows, metal counted twice: on the mesh welded as an STL reader welds it."""
    return _said(final_check.check_bodies(export.snap_weld(piece.metal), _expected(piece)))


def walls_and_holes(piece: Piece) -> list[str]:
    """The rest of `final_check.check_mesh` that reads the metal's shape, on the written mesh: walls of bores and
    cavities, feather edges, blind and narrow holes. Size, weight and stones are the sign-off's."""
    metal, stones = _as_sent(piece.metal), list(piece.stones)
    surface = final_check._surface(metal)
    return _said([final_check.check_hollow_walls(metal, surface, _expected(piece), stones),
                  final_check.check_feather_edges(metal, surface), final_check.check_blind_wells(surface, stones),
                  final_check.check_narrow_holes(surface)])


def _as_sent(metal: trimesh.Trimesh) -> trimesh.Trimesh:
    """The mesh as a reader gets it back from the STL, which is what the sign-off grades (else equal places are named
    differently)."""
    cleaned = export.clean_for_stl(metal)[0]
    return trimesh.load(io.BytesIO(cleaned.export(file_type='stl')), file_type='stl')


def nicked(metal: trimesh.Trimesh) -> list[str]:
    """bench.nicks on the written mesh, said as the sign-off says it."""
    return [f"nick: {n['depth_mm']:.3f} mm deep, {n['across_mm']:.2f} mm across, in a plain face at {n['at']}"
            for n in nicks.find(_as_sent(metal))[:5]]


def coarse_turns(metal: trimesh.Trimesh, stones=()) -> list[str]:
    """The gate's detail check on the whole mesh, as the sign-off runs it; a refusal carries detail_report's worst
    places, casting by casting. A casting is not refused on its own: the sign-off could pass what that refuses."""
    metal = _as_sent(metal)
    rejects = quality.detail_check(metal, stones=stones)['rejects']
    if not rejects:
        return []
    places = _turn_places(detail_report.report(metal, stones))
    return [f'quality gate: {quality.reject_text(r)}{places}' for r in rejects]


def _turn_places(report: detail_report.Report) -> str:
    """' ; by casting: 2 at (x, y, z) 88 pairs, ...': where each casting over a printer bar has most of its pairs."""
    said = [f'{number} {grade.name} at ({spot.where[0]:g}, {spot.where[1]:g}, {spot.where[2]:g}) {spot.over} pairs'
            for number, casting in enumerate(report.castings, 1) for grade in casting.grades for spot in grade.spots[:2]]
    return f' ; by casting: {", ".join(said)}' if said else ''


def _near(solid: m3d.Manifold, bounds: np.ndarray) -> m3d.Manifold:
    """The metal inside a box wide enough that whatever finish.fill_problem measures there is unchanged."""
    lo, hi = bounds[0] - 2 * finish.TOUCH_MM, bounds[1] + 2 * finish.TOUCH_MM
    return solid ^ m3d.Manifold.cube(tuple(hi - lo)).translate(tuple(lo))


def _fill_problem(solid: m3d.Manifold, number: int, fill: tuple, held: list, floating: list[str]) -> list[str]:
    at = ', '.join(f'{v:.2f}' for v in fill[1].bounds.mean(0))
    return [f'{said} (fill {number} of the list, middle at ({at}))'
            for said in finish.fill_problem(solid, held, floating, fill)]


def _fills_in(solid: m3d.Manifold, numbered: list[tuple[int, tuple]], held: list, floating: list[str]) -> list[str]:
    """held, floating: the bought parts, told apart on the whole piece. Divided by place until one fill is left with the metal round it: a boolean against the whole piece per fill is
    most of the time sign_off spends here. A box without any metal keeps the metal it was cut from."""
    bounds = np.array([mesh.bounds for _, (_, mesh) in numbered])
    box = np.array([bounds[:, 0].min(0), bounds[:, 1].max(0)])
    cropped = _near(solid, box)
    solid = solid if cropped.is_empty() else cropped
    if len(numbered) == 1:
        return _fill_problem(solid, *numbered[0], held, floating)
    axis = int(np.ptp(box, 0).argmax())
    long = np.ptp(bounds, 1)[:, axis] > np.ptp(box, 0)[axis] / 2        # one long fill would keep its half's box whole
    order = np.argsort(bounds.mean(1)[:, axis])
    order = order[~long[order]]
    parts = [[i] for i in np.flatnonzero(long)] + [half for half in np.array_split(order, 2) if len(half)]
    return [said for part in parts for said in _fills_in(solid, [numbered[i] for i in part], held, floating)]


def buried_or_loose(piece: Piece) -> list[str]:
    """finish.fill_problems for each fill, which names it by its number and place."""
    if not piece.fills:
        return []
    solid = seats.trimesh_to_manifold(piece.metal)
    return _fills_in(solid, list(enumerate(piece.fills, 1)), *finish.held_findings(solid, piece.findings))


def _thin_patches(cast: dict, level: str) -> list[dict]:
    return [x for x in cast['checks'].get('thickness', {}).get('locations', []) if x['level'] == level]


def _patch_line(patch: dict) -> str:
    return (f"{patch['class']} {patch.get('kind', 'patch')} {patch['thickness_mm']:g} mm, floor {patch['floor_mm']:g} mm, "
            f"at {patch['centre']}")


def _gauges(piece: Piece, metal: trimesh.Trimesh, cast: dict, karat: int) -> list[str]:
    """What castability refuses: the reasons, the gate's rejects with their places, and the thin places it leaves out."""
    gate = quality.gauge_check(metal, piece.order.kind, karat, cast)
    told = {str(r['where']) for r in gate['rejects']}
    return (checklist.casting_failures(cast) + [f'quality gate: {quality.reject_text(r)}' for r in gate['rejects']]
            + [f'casting: thickness: {_patch_line(x)}' for x in _thin_patches(cast, 'fail') if str(x['centre']) not in told])


def _machine_answers(measures: dict) -> dict:
    """machines.table's answers from one sampling of the skin and without the V cuts: those only add reasons to say no."""
    data = machines.casting_data()
    sections = {p: machines.judge_section(measures, p, data) for p in data['process_floor']}
    return {'casting_process': sections,
            'printers': {n: machines.judge_printer(measures, p, sections[p['pattern']])
                         for n, p in machines.pattern_machines().items()},
            'casters': {m['id']: machines.judge_caster(measures, m, sections) for m in data['machines']}}


def thin_metal(piece: Piece) -> tuple[list[str], list[str]]:
    """(refused, thin): walls and wires under the casting floors, or that no printer and casting machine can make.
    `machines` names only the thinnest wall and wire; thin: every place under a casting service's floor, by kind, as the
    sign-off's notes tell it."""
    karat = int(piece.order.karat.rstrip('k'))
    metal = _as_sent(piece.metal)
    cast, skin = castability.analyse(metal.triangles, kind=piece.order.kind, karat=karat, scale=1.0, stones=list(piece.stones))   # mm
    refused = _gauges(piece, metal, cast, karat)
    every = cast['checks'].get('thickness', {}).get('wall_places', [])
    if len(every) > 3:                                # the line above names the three largest
        refused += [f'casting: thickness, place {i} of {len(every)}: {p}' for i, p in enumerate(every, 1)]
    if skin is None:                                  # no closed solid: refused above, and there is no skin to measure
        return refused, []
    refused += machines.no_route(_machine_answers(machines.measure(skin, metal)))
    return refused, [line for line in cast['risky'] if line.startswith('RISKY:')]     # the sign-off's own lines


# ------------------------------------------------------------------------------------------------------- the run

def quick_check(piece: Piece, tell: Callable[[str], None] = lambda line: None) -> QuickReport:
    """tell: is given each finding as soon as it is known, the quick checks first."""
    rep, places = QuickReport(), Places(piece)

    def named(lines: list[str]) -> list[str]:
        return [places.named(line) for line in lines]
    checks = {'bodies and overlap': lambda: (named(stray_and_overlap(piece)), []),
              'coarse turns': lambda: (named(coarse_turns(piece.metal, piece.stones)), []),
              'nicks': lambda: (named(nicked(piece.metal)), []),
              'fills': lambda: (buried_or_loose(piece), []),                   # each names itself
              'thin metal': lambda: map(named, thin_metal(piece)),
              'stone gaps': lambda: stone_gap.problems(piece.stones),      # each names its two stones
              'walls and holes': lambda: (named(walls_and_holes(piece)), [])}      # last: the slowest
    for name, check in checks.items():
        started = time.time()
        refused, thin = check()
        rep.seconds[name] = round(time.time() - started, 1)
        rep.refused += refused
        rep.thin += thin
        tell(f'{name}: {"refused" if refused else "ok"} ({rep.seconds[name]:.0f} s)')
        for line in refused:
            tell(f'  REFUSED {line}')
        for line in thin:
            tell(f'  thin    {line}')
    return rep


def light_check(piece: Piece) -> list[str]:
    """The second weight's metal: bodies, drain, walls and holes, the places named."""
    places = Places(piece)
    return [places.named(line) for line in (*stray_and_overlap(piece), *walls_and_holes(piece))]


def main(build_py: str, photo: str) -> int:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
    from bench_exam import load_build
    started = time.time()
    build = load_build(Path(build_py).resolve().parent)
    piece = build(Path(photo).resolve())
    print(f'built in {time.time() - started:.0f} s: {len(piece.metal.faces):,} faces', flush=True)
    rep = quick_check(piece, lambda line: print(line, flush=True))
    print(f'{len(rep.refused)} refused in {sum(rep.seconds.values()):.0f} s'
          + ('' if rep.refused else ': run the full sign-off, this is not one'))
    light_refused = []
    if 'light' in inspect.signature(build).parameters:
        started = time.time()                             # second, so that the standard's answer is not kept waiting
        light = build(Path(photo).resolve(), light=True)
        if abs(light.metal.volume - piece.metal.volume) > 1e-3:
            light_refused = light_check(light)
            print(f'light version: {"refused" if light_refused else "ok"} ({time.time() - started:.0f} s)')
            for line in light_refused:
                print(f'  REFUSED {line}')
    print('\n'.join(['not checked:', *(f'  {what}' for what in NOT_CHECKED)]))
    return 1 if rep.refused or light_refused else 0


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit('usage: python -m bench.quick_check <piece folder>/build.py <photo>')
    sys.exit(main(*sys.argv[1:]))
