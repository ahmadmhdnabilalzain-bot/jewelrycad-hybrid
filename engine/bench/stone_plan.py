"""The stones of an order: set before or after casting, what the factory is told, and whether the seats in the metal
are the ones that way needs.

    plan = stone_plan.plan(metal, stones, stone_type='cz', karat=18, colour='rose', before_casting=False)
    plan['problems']     # empty when the seats match the way; each line names the stone
    plan['casting']      # the stone-in-place schedule for the spec sheet, or None
    stones = stone_plan.marked(stones, 'cz', before_casting)     # the gems as the 3DM and the manifest carry them

The rules (which kinds, cuts, sizes and settings survive the flask, the schedule, the seat numbers) are
`engine/stone_policy.py`'s; this module only applies them to a finished piece and measures it.
"""
from __future__ import annotations

import dataclasses
import itertools

import manifold3d as m3d
import numpy as np

import export
import factory_notes
import gem_weight
import seats
import stone_policy

CLIP_SHARE = 0.005          # stone volume inside metal: above this the stone does not press into a printed seat
HOLE_R, HOLE_LEN = 0.12, 0.35       # mm: the investment's way to the culet, probed just under it
GAP_SLACK = 0.002           # mm
CROWN_SHARE = 0.96          # of the girdle: metal over the crown is looked for this far out, clear of a wall beside it
SHRINK = ('the metal shrinks about 1 % in casting (alloy.shrink.allowance.morris); the files are true size, scaled on '
          'request (export shrink_factor)')
BENCH_TOOL = {      # what the setter cuts the seat with, bur diameter against the stone's
    'prong': '90 degree bearing bur, about 0.4 x stone (SPB-015, SPB-017), a third into each prong (SPB-002)',
    'pave': 'setting bur of the stone size, or slightly under (PV012, PV-036)',
    'cluster': '90 degree bearing bur, about 0.4 x stone (SPB-015, SPB-017), a third into each shared prong (SPB-002)',
    'bezel': 'setting bur of the stone size, then the lip is pushed over (BZ-023)',
}
PRINT_TOOL = 'tweezers: the stone is pressed into its seat in the print before investing (CIP-035); no bur'


def kind(stone, ordered: str) -> str:
    """A stone's kind for the rules. A stone that names no material (export.Stone's 'diamond') is of the ordered kind."""
    return ordered if stone.material in ('diamond', ordered) else gem_weight.species(stone.material)


def rules_for(stone, stone_type: str, karat: int, colour: str, before_casting: bool | None = None) -> dict:
    """stone_policy's construction rules for one built stone; before_casting None: what the policy would choose."""
    cut = factory_notes.POLICY_CUT.get(stone.shape, stone.shape)
    return stone_policy.construction_rules(stone_type, cut, float(min(stone.dims)), karat, stone.setting,
                                           before_casting, gold_colour=colour)


def marked(stones, stone_type: str, before_casting: bool) -> list:
    """The stones carrying their kind and the way they are set: the 3DM layer name and the manifest read these."""
    return [dataclasses.replace(s, material=stone_type if s.material == 'diamond' else s.material,
                                extra={**s.extra, 'cast_in_place': before_casting}) for s in stones]


def _body(stone) -> m3d.Manifold:
    return seats.trimesh_to_manifold(export.gem_mesh(stone))


def _probe_under(stone) -> m3d.Manifold:
    """A thin rod from just under the culet, down the stone's axis."""
    axis = np.asarray(stone.direction, float)
    axis /= np.linalg.norm(axis)
    culet = float(np.dot(export.gem_mesh(stone).vertices - np.asarray(stone.position, float), axis).min())
    frame = seats.frame_at(np.asarray(stone.position, float) + axis * (culet - HOLE_LEN - 0.02), axis)
    return m3d.Manifold.cylinder(HOLE_LEN, HOLE_R, HOLE_R, 24).transform(frame[:3, :4])


def _over_crown(stone, section: m3d.CrossSection) -> m3d.Manifold:
    """The space over a stone's crown, `section` (length along x) wide, from just above the girdle."""
    x, y, axis = export._frame(stone)
    d = float(min(stone.dims))
    base = np.c_[x, y, axis, np.asarray(stone.position, float) + axis * 0.05 * d]
    return m3d.Manifold.extrude(section, 0.5 * d).transform(base)


def _crown_spaces(stone) -> list[m3d.Manifold]:
    """Where metal closes over a stone: inside its girdle outline, a hair in from the edge. The largest circle of the
    width is asked as well, so that no cut is judged more leniently than by that circle alone; not on a lozenge, whose
    sides run inside it: there a wall beside the stone would count as metal over it."""
    circle = m3d.CrossSection.circle(CROWN_SHARE * min(stone.dims) / 2, 48)
    if stone.shape == 'round':
        return [_over_crown(stone, circle)]
    cut = 'oval' if stone.shape == 'cabochon' else stone.shape
    outline = m3d.CrossSection([(CROWN_SHARE * export._outline(cut, *stone.dims)).tolist()])
    spaces = [outline] if stone.shape == 'lozenge' else [circle, outline]
    return [_over_crown(stone, s) for s in spaces]


def _metal_over(man: m3d.Manifold, stone) -> list[bool]:
    """For each space over the crown: whether metal stands in it (tips that close over the stone)."""
    return [(man ^ space).volume() > 1e-4 for space in _crown_spaces(stone)]


def _before_problems(man, stones, rules: list[dict]) -> list[str]:
    """What keeps a stone from being pressed into the print and cast round (CIP-029..034, ST-E06, ST-E08)."""
    out = []
    for i, (s, r) in enumerate(zip(stones, rules)):
        tag = f'stone {i} ({s.shape} {min(s.dims):g} mm)'
        if not r['cast_in_place']:
            out.append(f"{tag} may not be cast in place: {'; '.join(r['notes'])}")
            continue
        body = _body(s)
        clip = (man ^ body).volume() / body.volume()
        if clip > CLIP_SHARE:
            out.append(f'{tag}: {100 * clip:.1f} % of it is inside metal; a cast-in-place seat is cut to the stone '
                       f"(fit {r['seat_params']['fit_mm']} mm)")
        if (man ^ _probe_under(s)).volume() > 1e-4:
            out.append(f'{tag}: no hole under the culet; the investment cannot reach it (CIP-031/032)')
        if not all(_metal_over(man, s)):
            out.append(f'{tag}: nothing closes over its crown; it lifts out in the flask (ST-E06)')
    gap = stone_policy.SEAT['cip_girdle_gap_mm']
    for (i, a), (j, b) in itertools.combinations(enumerate(stones), 2):
        clear = float(np.linalg.norm(np.subtract(a.position, b.position))) - (min(a.dims) + min(b.dims)) / 2
        if clear < gap - GAP_SLACK:
            out.append(f'stones {i} and {j}: girdles {clear:.2f} mm apart, cast in place needs {gap} (CIP-029/030)')
    return out


def _after_problems(man, stones) -> list[str]:
    """Seats already closed over an absent stone's crown cannot be set at the bench."""
    out = []
    for i, s in enumerate(stones):
        body = _body(s)
        if (man ^ body).volume() / body.volume() <= 1e-4 and any(_metal_over(man, s)):
            out.append(f'stone {i} ({s.shape} {min(s.dims):g} mm): the seat is cut for casting in place (snug body, '
                       'tips closed over); a setter cannot put the stone in')
    return out


def _heat(rule: dict) -> str:
    if not rule['cast_in_place']:
        return 'the stone never sees the flask: it is set after casting'
    casting = rule['casting']
    return f"burnout {casting['burnout_max_c']} C max (ST-E07), flask {casting['flask_max_c']} C max at the pour (CIP-014)"


def rows(known, rules: list[dict]) -> list[dict]:
    """One line per kind of stone set (known: (stone, kind) pairs): how many, which way and why, what holds it, the tool and the seat allowance."""
    out: dict[tuple, dict] = {}
    for (stone, name), rule in zip(known, rules):
        key = (stone.shape, tuple(np.round(stone.dims, 2).tolist()), stone.setting, name)
        if key in out:
            out[key]['count'] += 1
            continue
        before = rule['cast_in_place']
        out[key] = {
            'kind': stone_policy.STONE_TYPES[name]['name'], 'shape': stone.shape, 'size_mm': list(key[1]), 'count': 1, 'setting': stone.setting,
            'set': 'before casting' if before else 'after casting',
            'why': rule['notes'] or ['set after casting: works for every stone, size and setting'],
            'tool': PRINT_TOOL if before else BENCH_TOOL.get(stone.setting, 'setting bur of the stone size (PV012)'),
            'seat_allowance_mm': rule['seat_params']['fit_mm'], 'heat': _heat(rule), 'shrinkage': SHRINK,
        }
    return list(out.values())


def plan(metal, stones, stone_type: str, karat: int, colour: str, before_casting: bool) -> dict:
    """The stone plan of a piece; metal: the trimesh that is delivered."""
    if stone_type not in stone_policy.STONE_TYPES:
        raise ValueError(f'the order names no known stone: {stone_type!r}; known: {sorted(stone_policy.STONE_TYPES)}')
    if not stones:
        return {'stone_type': None, 'cast_in_place': False, 'rows': [], 'problems': [], 'casting': None, 'steps': [],
                'notes': []}
    kinds = [kind(s, stone_type) for s in stones]
    unknown = sorted({k for k in kinds if k not in stone_policy.STONE_TYPES})
    if unknown and before_casting:
        return {'stone_type': stone_type, 'cast_in_place': True, 'rows': [], 'casting': None, 'steps': [], 'notes': [],
                'problems': [f'no rule says that {k} survives the flask: set it after casting' for k in unknown]}
    known = [(s, k) for s, k in zip(stones, kinds) if k not in unknown]
    rules = [rules_for(s, k, karat, colour, before_casting) for s, k in known]
    man = seats.trimesh_to_manifold(metal)
    problems = _before_problems(man, stones, rules) if before_casting else _after_problems(man, stones)
    notes = list(dict.fromkeys(n for r in rules for n in r['notes']))
    notes += [f'{k}: no rule in the knowledge; the setter decides how it is held' for k in unknown]
    if not before_casting and not unknown and all(rules_for(s, k, karat, colour)['cast_in_place'] for s, k in known):
        notes.append('these stones could also be cast in place: that needs seats cut for it (before_casting=True)')
    return {'stone_type': stone_type, 'cast_in_place': before_casting, 'problems': problems,
            'rows': rows(known, rules),
            'casting': None if problems else factory_notes.casting_schedule(rules),
            'steps': list(dict.fromkeys(step for r in rules for step in r['deliverables']['factory_steps'])),
            'notes': notes}
