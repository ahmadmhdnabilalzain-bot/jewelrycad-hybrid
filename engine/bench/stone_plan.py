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

import export
import factory_notes
import gem_weight
import manifold3d as m3d
import numpy as np
import seat_rules
import seats
import stone_policy
from cad import quality

from bench import stone_gap

CLIP_SHARE = 0.005          # stone volume inside metal: above this the stone does not press into a printed seat
HOLE_R, HOLE_LEN = 0.12, 0.35       # mm: the investment's way to the culet, probed just under it
COLOURED = ('ruby', 'sapphire', 'emerald')      # gems that zirconia of the same colour stands in for
GAP_SLACK = 0.002           # mm
OVER_SHARE = 0.96           # of the girdle outline: metal inside it, above the girdle, is over the crown
SEAT_CLEAR_MM = 0.02        # how far inside its outline metal may stand before it is in the stone's way
HANG_MM3 = 1e-3             # claw metal reaching in over the girdle past what stands under it: the stone cannot drop in
SEARCH_MM = 2.0             # mm: how far a refusal looks for where the stone would sit
SEARCH_STEP = 0.02          # mm
DEEPEST = 0.3               # mm: no stone is drawn deeper than this below its seat, whatever its size (our judgement, no source: under 0.4)
BEADS = ('pave', 'bead')    # beads lean over the girdle as cast; the bur of the stone's size cuts them (BENCH_TOOL)
SHRINK = ('the metal shrinks about 1 % in casting (alloy.shrink.allowance.morris); the files are true size, scaled on '
          'request (export shrink_factor)')
BENCH_TOOL = {      # what the setter cuts the seat with, bur diameter against the stone's
    'prong': '90 degree bearing bur, about 0.4 x stone (SPB-015, SPB-017), a third into each prong (SPB-002)',
    'pave': 'setting bur of the stone size, or slightly under (PV012, PV-036)',
    'cluster': '90 degree bearing bur, about 0.4 x stone (SPB-015, SPB-017), a third into each shared prong (SPB-002)',
    'bezel': 'setting bur of the stone size, then the lip is pushed over (BZ-023)',
}
TURNED_MM = 0.6             # a lip behind a stone stands this close to its outline; gold further off is not turned in over it (ours)
FLAT_TOOL = {       # a flat-backed stone lies on a flat floor: a round bur would cut a pointed or hollow seat under it, and it cracks
    'bezel': 'flat-ended bur or flat graver to level the seat, no round setting bur; the stone flat side down, then the lip is '
             'pushed over its edge all round (decisions/bezel.yaml bezel_cabochon, decisions/turkish.yaml tr_rose_cut)',
    None: 'flat-ended bur or flat graver to level the seat, no round setting bur; the stone flat side down '
          '(decisions/turkish.yaml tr_rose_cut)',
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


def _closed_over(man: m3d.Manifold, stone) -> bool:
    """Metal stands above the girdle, inside the girdle's own outline: tips that close over the crown."""
    x, y, axis = export._frame(stone)
    length, width = stone.dims
    d = float(min(stone.dims))
    outline = m3d.CrossSection([(OVER_SHARE * export.girdle_outline(stone, 48)).tolist()])
    frame = np.column_stack([x, y, axis, np.asarray(stone.position, float) + axis * 0.05 * d])
    over = m3d.Manifold.extrude(outline, 0.5 * d).transform(frame)
    return (man ^ over).volume() > 1e-4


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
        if not _closed_over(man, s):
            out.append(f'{tag}: nothing closes over its crown; it lifts out in the flask (ST-E06)')
    gap = stone_policy.SEAT['cip_girdle_gap_mm']
    for p in stone_gap.close_pairs(stones, gap):      # the stones' own outlines, not circles of their width
        if p.gap < gap - GAP_SLACK:
            out.append(f'stones {p.i} and {p.j}: girdles {p.gap:.2f} mm apart, cast in place needs {gap} (CIP-029/030)')
    return out


def _spread(part: m3d.Manifold, stone) -> float:
    """The widest angle about the stone's axis with no vertex of `part` in it, degrees (360: no part)."""
    x, y, _ = export._frame(stone)
    rel = np.asarray(part.to_mesh().vert_properties)[:, :3] - np.asarray(stone.position, float)
    return quality.max_angular_gap(np.arctan2(rel @ y, rel @ x))


def _overhang(man, stone) -> float:
    """mm3 of metal above the girdle, inside its outline, that nothing under the girdle carries: claws or beads already
    bent over, wherever the stone is drawn among them."""
    x, y, axis = export._frame(stone)
    d = float(min(stone.dims))
    frame = np.column_stack([x, y, axis, np.asarray(stone.position, float)])
    local = man.transform(np.linalg.inv(np.vstack([frame, [0, 0, 0, 1]]))[:3])
    outline = m3d.CrossSection([(OVER_SHARE * export.girdle_outline(stone, 48)).tolist()])
    bottom = 0.5 * quality.GIRDLE * d - 0.1 * d
    carried = local.slice(bottom).offset(GAP_SLACK * 10, m3d.JoinType.Miter, 2.0)
    above = m3d.Manifold.extrude(outline, 0.55 * d).translate((0, 0, 0.5 * quality.GIRDLE * d))
    return (((local ^ above) - m3d.Manifold.extrude(carried, 0.7 * d).translate((0, 0, bottom))).volume())


def way_in(man, stone) -> float:
    """mm3 of metal, as cast, straight over the girdle inside the cut outline less the seat's clearance: what the stone
    meets on its way down. Nothing under it excuses it (`_overhang` shrinks the outline by 4 % and forgives metal that
    stands on metal: a claw rising from a ledge through a corner read 0). `_way_notes` names it; nothing refuses by it."""
    x, y, axis = export._frame(stone)
    d = float(min(stone.dims))
    frame = np.column_stack([x, y, axis, np.asarray(stone.position, float)])
    local = man.transform(np.linalg.inv(np.vstack([frame, [0, 0, 0, 1]]))[:3])
    outline = m3d.CrossSection([export._outline(stone.shape, *stone.dims, 96).tolist()])
    outline = outline.offset(-SEAT_CLEAR_MM, m3d.JoinType.Miter, 2.0)
    return (local ^ m3d.Manifold.extrude(outline, 0.5 * d).translate((0, 0, 0.5 * quality.GIRDLE * d))).volume()


def _first(test) -> float | None:
    """The smallest move, in SEARCH_STEP steps up to SEARCH_MM, that passes `test`."""
    for h in np.arange(1, int(SEARCH_MM / SEARCH_STEP) + 1) * SEARCH_STEP:
        if test(float(h)):
            return float(h)
    return None


def _floats(man, seat, axis, stone) -> str:
    """How far a stone that nothing bears sits from the seat it would rest on, and which way to move it."""
    drop = _first(lambda h: h > quality.STONE['contact_mm']
                  and _spread(man ^ seat.translate(tuple(-h * axis)), stone) <= quality.STONE['max_gap_deg'])
    if drop is None:
        return f'no seat bears it, nothing all round within {SEARCH_MM:g} mm under it'
    return f'no seat bears it, it floats {drop:.2f} mm: move it down its axis by that, or cut its seat there'


def _sits_high(man, stone) -> float:
    """mm the stone, drawn where it is, stands above its first touch of the metal (a bearing stone: under contact_mm)."""
    axis = export._frame(stone)[2]
    half = 0.5 * quality.GIRDLE * min(stone.dims)
    seat = _body(stone).trim_by_plane(tuple(-axis), -float(np.asarray(stone.position, float) @ axis + half))
    lo, hi = 0.0, quality.STONE['contact_mm']
    for _ in range(7):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if (man ^ seat.translate(tuple(-mid * axis))).volume() > 1e-6 else (mid, hi)
    return hi


def _depth(man, stone) -> float | None:
    """mm the stone is drawn below where the metal under its girdle lets it rest: the rise up its axis that frees it
    of that metal. Claws and beads above the girdle are not counted. None: not freed within SEARCH_MM."""
    axis = export._frame(stone)[2]
    plane = -float(np.asarray(stone.position, float) @ axis - 0.5 * quality.GIRDLE * min(stone.dims))
    body = _body(stone)
    under, low = body.trim_by_plane(tuple(-axis), plane), man.trim_by_plane(tuple(-axis), plane)

    def free(h: float) -> bool:
        return (low ^ under.translate(tuple(h * axis))).volume() <= 1e-4 * body.volume()
    if free(0.0):
        return 0.0
    if (hi := _first(free)) is None:
        return None
    lo = hi - SEARCH_STEP
    for _ in range(5):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if free(mid) else (mid, hi)
    return hi


def depth_limit(stone) -> float:
    """mm of that rise a setter's seat may take, for every setting: the depth seats.py draws a seat under the girdle
    for a stone of this width (`girdle_height`: the pavilion rests on the cone rim and the bur cuts from there) plus the
    seat's fit tolerance (cad.quality.STONE `contact_mm`), and never past DEEPEST."""
    return min(seats.girdle_height(float(min(stone.dims))) + quality.STONE['contact_mm'], DEEPEST)


def _seat_fault(man, stone) -> str | None:
    """Why a setter's stone would not come to rest where the piece draws it (cad.quality.STONE's tolerances): no
    bearing all round within `contact_mm` under it, drawn below its seat past `depth_limit`, or nothing beside the girdle for
    the setter to push over it."""
    x, y, axis = export._frame(stone)
    at = np.asarray(stone.position, float)
    half = 0.5 * quality.GIRDLE * min(stone.dims)
    body = _body(stone)
    seat = body.trim_by_plane(tuple(-axis), -float(at @ axis + half))       # the girdle and all below it
    if not quality.wall_setting(stone.setting) and stone.setting not in BEADS and _overhang(man, stone) > HANG_MM3:
        return 'claws or beads already reach in over its girdle; a setter cannot put the stone in'
    buried = (man ^ seat).volume() / body.volume()
    if buried > quality.STONE['sunk']:
        return f'{100 * buried:.1f} % of it, below the girdle, is inside metal (limit {100 * quality.STONE["sunk"]:g} %)'
    deep, limit = _depth(man, stone), depth_limit(stone)
    if deep is None or deep > limit:
        how = f'more than {SEARCH_MM:g} mm' if deep is None else f'{deep:.2f} mm'
        return (f'it is drawn {how} below its seat (the bur takes at most {limit:.2f} mm on a stone this size); move '
                f'it up its axis by {how}, or cut its seat there')
    drop = quality.STONE['contact_mm']
    if _spread(man ^ seat.translate(tuple(-drop * axis)), stone) > quality.STONE['max_gap_deg']:
        return _floats(man, seat, axis, stone)
    outline = export.girdle_outline(stone, 96)
    reach = max(0.6, 0.2 * min(stone.dims))
    beside = (m3d.CrossSection([outline.tolist()]).offset(reach, m3d.JoinType.Round, 2.0, 96)
              - m3d.CrossSection([(0.98 * outline).tolist()]))
    frame = np.column_stack([x, y, axis, at + axis * (half + holder_rise(stone))])
    wall = m3d.Manifold.extrude(beside, 0.5 * min(stone.dims)).transform(frame)
    if _spread(man ^ wall, stone) > quality.STONE['max_gap_deg']:
        return 'no claw, bead or wall stands beside its girdle for the setter to push over it'
    return None


def _behind_fault(man, stone) -> str | None:
    """`_seat_fault` for a flat-backed stone put in from the back of the piece (extra['from_behind']), as cast: gold in
    front bears it all round, nothing stands in its way behind, and a wall stands there to be turned in over its back."""
    if stone.shape != 'cabochon':
        return 'only a flat-backed stone is set from behind'
    x, y, axis = export._frame(stone)
    at = np.asarray(stone.position, float)
    body = _body(stone)
    buried = (man ^ body).volume() / body.volume()
    if buried > quality.STONE['sunk']:
        return f'{100 * buried:.1f} % of it is inside metal (limit {100 * quality.STONE["sunk"]:g} %)'
    drop = quality.STONE['contact_mm']
    if _spread(man ^ body.translate(tuple(drop * axis)), stone) > quality.STONE['max_gap_deg']:
        return f'set from behind, but no gold in front stops it all round within {drop:g} mm'
    outline = m3d.CrossSection([export.girdle_outline(stone, 96).tolist()])
    back = np.column_stack([x, -y, -axis, at])
    deep = 0.5 * min(stone.dims)
    mirrored = outline.scale((1, -1))
    way = m3d.Manifold.extrude(mirrored.offset(-SEAT_CLEAR_MM, m3d.JoinType.Miter, 2.0), deep).transform(back)
    if (shut := (man ^ way).volume()) > 1e-4 * body.volume():
        return f'set from behind, but {shut:.2f} mm3 of gold stand behind its back; a setter cannot put the stone in'
    beside = mirrored.offset(TURNED_MM, m3d.JoinType.Round, 2.0, 96) - mirrored
    wall = m3d.Manifold.extrude(beside, deep).translate((0, 0, quality.STONE['wall_rise_mm'])).transform(back)
    if _spread(man ^ wall, stone) > quality.STONE['max_gap_deg']:
        return 'set from behind, but no wall stands behind its back for the setter to turn in over it'
    return None


def holder_rise(stone) -> float:
    """mm the metal beside a stone must still stand over its girdle. A claw stone has no other bound on how high it is
    drawn (the setter cuts its bearing in the claws), so its claws must reach the set position of rule PR-004
    (bench_setting prong_length_above_girdle.set_over_girdle); a wall or a bead is closed over from `wall_rise_mm`."""
    if stone.setting != 'prong':
        return quality.STONE['wall_rise_mm']
    rule = seat_rules.bench()['prong_head']['prong_length_above_girdle']
    return rule['set_over_girdle']['small' if min(stone.dims) < rule['small_below'] else 'value']


def _high_notes(man, stones) -> list[str]:
    """Stones that bear on their seat and are drawn a little above it."""
    return [f'stone {i} ({s.shape} {min(s.dims):g} mm) is drawn {high:.2f} mm above its seat; the setter seats it there'
            for i, s in enumerate(stones) if (high := _sits_high(man, s)) > SEARCH_STEP]


def _after_problems(man, stones) -> list[str]:
    """Seats a setter cannot use: closed over an absent stone's crown, or not at the stone."""
    out = []
    for i, s in enumerate(stones):
        body = _body(s)
        tag = f'stone {i} ({s.shape} {min(s.dims):g} mm)'
        if s.extra.get('from_behind'):
            out += [f'{tag}: {fault}'] if (fault := _behind_fault(man, s)) else []
        elif (man ^ body).volume() / body.volume() <= 1e-4 and _closed_over(man, s):
            out.append(f'{tag}: the seat is cut for casting in place (snug body, tips closed over); a setter cannot '
                       'put the stone in')
        elif fault := _seat_fault(man, s):
            out.append(f'{tag}: {fault}')
    return out


def _tool(stone) -> str:
    """What the setter cuts this stone's seat with, by its back and its setting."""
    if stone.extra.get('from_behind'):
        return ('no bur: the stone goes in from the back of the piece, flat side last, against the gold cast in front of it; '
                'the lip behind it is then turned in over its back with a burnisher')
    if stone.shape == 'cabochon':
        return FLAT_TOOL.get(stone.setting, FLAT_TOOL[None])
    return BENCH_TOOL.get(stone.setting, 'setting bur of the stone size (PV012)')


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
            'tool': PRINT_TOOL if before else _tool(stone),
            'seat_allowance_mm': rule['seat_params']['fit_mm'], 'heat': _heat(rule), 'shrinkage': SHRINK,
        }
    return list(out.values())


def _way_notes(man, stones) -> list[str]:
    """A line per claw-set stone with metal rising from below inside its cut outline, over the girdle. Named, not
    refused: the tool's own claw head reads 0.096 mm3 (the bur's to cut), a claw through a corner 0.087."""
    out = []
    for i, s in enumerate(stones):
        if not quality.wall_setting(s.setting) and s.setting not in BEADS and (v := way_in(man, s)) > HANG_MM3:
            out.append(f'stone {i} ({s.shape} {min(s.dims):g} mm): {v:.3f} mm3 of metal stands over its girdle inside its cut outline; the setter '
                       'must cut or open it, or the stone does not go in')
    return out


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
    if not before_casting and not problems:
        notes += _high_notes(man, stones)
    notes += [f'{k}: no rule in the knowledge; the setter decides how it is held' for k in unknown]
    if stone_type == 'cz':              # zirconia comes in every colour: a named gem is usually a colour meant, not a gem
        notes[:0] = [f"{sum(s.material == m for s in stones)} x {m} are planned and weighed as natural stones though the "
                     f"order is zirconia: if only the colour is meant, write material='{m}_cz'"
                     for m in sorted({s.material for s, k in zip(stones, kinds) if k in COLOURED})]
    if not before_casting and not unknown and all(rules_for(s, k, karat, colour)['cast_in_place'] for s, k in known):
        notes.append('these stones could also be cast in place: that needs seats cut for it (before_casting=True)')
    if not before_casting and not problems:
        notes += _way_notes(man, stones)
    return {'stone_type': stone_type, 'cast_in_place': before_casting, 'problems': problems,
            'rows': rows(known, rules),
            'casting': None if problems else factory_notes.casting_schedule(rules),
            'steps': list(dict.fromkeys(step for r in rules for step in r['deliverables']['factory_steps'])),
            'notes': notes}
