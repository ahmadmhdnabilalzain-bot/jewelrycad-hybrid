"""Which machines can make this piece: the metal measured once, then judged against each pattern printer / wax machine
and each casting machine.

    rep = table(metal, order)                    # metal: the written piece (trimesh); order: bench.checklist.Order
    rep['printers']['formlabs_form3']  ->  {'answer': 'yes' | 'no', 'why': [...], 'unknown': [...]}

The limits come from knowledge/expert/gold_production (printer_profiles.yaml, casting_machines.yaml), each with its
source. A limit no source states is not invented: the quantity is listed under `unknown`, and `yes` means "nothing that
is known speaks against it". Page: agent/skills/machines.md.
"""
from __future__ import annotations

import collections
import contextlib

import manifold3d as m3d
import numpy as np
import yaml
from scipy.spatial import cKDTree

import castability
import printers

from . import cuts, side_by_side

CASTING_YAML = printers.PROFILES_YAML.with_name('casting_machines.yaml')
SAMPLING_GB_PER_MFACE = 1.5   # one more sampling of the skin beside (measured: rehearsal_r1)
SEEDS = 3                    # samplings of the skin that a crevice is looked for in
BORDERLINE = 0.5             # `too_fine` also names crevices of this share of the smallest patch that counts: the next mesh
                             # of the same piece (written, read, simplified) may put them over it
SAME_PLACE_MM = 0.4          # two finds nearer than this are one crevice
QUANTITIES = ('wall', 'wire', 'gap', 'detail')
TOLERANCE_MM = 0.01          # the measurement's own noise (sample spacing): a section this close to a limit meets it
GAP_REACH_MM = 1.0           # gaps wider than twice this are not looked for: every machine resolves them
FACING = {'gap': -0.8, 'detail': -0.5}   # cosine between the two walls: parallel slots; steep grooves too
ROD_CLASSES, WALL_CLASSES = (0, 3), (1, 2, 4)   # castability.classify_regions: wire, prong / plate, structural, shank
SPOT_AREA_MM2 = 0.05         # a thin spot this small (a short pin, a prong tip) is reported as a risk, not a refusal
ROWS = 400_000               # samples measured at a time (`_by_rows`)
OPEN_GROOVES = 'engraved lines with walls open wider than 60 degrees are not measured'       # `measure` alone: no mesh
ROUND_GROOVES = 'engraved lines with a round floor, open wider than 60 degrees, are not measured'


# ---------------------------------------------------------------------------------------------------- measuring

def _patch_area(graph, mask, area) -> np.ndarray:
    """Per connected patch of the samples in mask: its area, indexed by patch label (labels returned too)."""
    labels, n = castability._components(graph, mask)
    return labels, np.bincount(labels[mask], weights=area[mask], minlength=n)


def _thinnest(F, graph, mask, value, min_area=castability.MIN_PATCH_AREA) -> dict | None:
    """The smallest value that a connected patch of at least min_area reaches, and where: one stray sample at a
    sharp edge is not a thin spot. Binary search, because the patch area only grows with the threshold."""
    if not mask.any():
        return None
    steps = np.unique(np.round(value[mask], 3))
    lo, hi, found = 0, len(steps) - 1, None
    while lo <= hi:
        mid = (lo + hi) // 2
        thin = mask & (value <= steps[mid] + 5e-4)
        labels, areas = _patch_area(graph, thin, F['A'])
        if len(areas) and areas.max() >= min_area:
            here = labels == int(areas.argmax())
            found = {'mm': round(float(steps[mid]), 3), 'at': np.round(F['P'][here].mean(0), 2).tolist()}
            hi = mid - 1
        else:
            lo = mid + 1
    return found


def _by_rows(count: int, step) -> tuple:
    """step(rows) -> arrays, over ROWS samples at a time and joined: eight neighbours of three million samples at once are
    several GB."""
    parts = [step(slice(a, a + ROWS)) for a in range(0, count, ROWS)]
    return tuple(np.concatenate(column) for column in zip(*parts))


def _through(F) -> np.ndarray:
    """Per sample: does a wall of its thickness stand behind it, with a face across that looks the other way? The
    flank of a raised V or a filleted ridge has none: its section widens into the metal below, so it is not a wall."""
    P, N, T, tree = F['P'], F['N'], F['T'], F['tree']

    def step(rows):
        opposite = P[rows] - N[rows] * T[rows, None]
        _, near = tree.query(opposite, k=8, workers=-1)
        near = np.minimum(near, len(P) - 1)
        offset = P[near] - opposite[:, None, :]
        off_plane = np.abs(np.einsum('ikj,ikj->ik', offset, N[near]))
        close = np.linalg.norm(offset, axis=2) <= T[rows, None]
        facing = np.einsum('ikj,ij->ik', N[near], N[rows]) < FACING['detail'] - 0.2
        return ((close & facing & (off_plane <= 0.15 * T[rows, None])).any(1),)
    return _by_rows(len(P), step)[0]


def _outside_widths(F) -> tuple[np.ndarray, np.ndarray]:
    """Per sample: the width of the empty space in front of it, and the cosine between it and the wall across."""
    P, N, tree = F['P'], F['N'], F['tree']
    radii, centres = castability.shrinking_ball(P, -N, tree, GAP_REACH_MM)

    def step(rows):
        radius, centre = radii[rows], centres[rows]
        own = np.arange(len(P))[rows]
        _, near = tree.query(centre, k=8, workers=-1)
        near = np.minimum(near, len(P) - 1)
        off = np.linalg.norm(P[near] - centre[:, None, :], axis=2)
        across = np.einsum('ikj,ij->ik', N[near], N[rows])
        touching = (off <= radius[:, None] * 1.15) & (near != own[:, None])
        across = np.where(touching, across, 1.0)
        pick = across.argmin(1)
        row = np.arange(len(own))
        # the ball overshoots a narrow slot by s^2 / gap when the sample across sits s to the side; the height of that
        # sample above this wall does not
        height = np.einsum('ij,ij->i', P[near[row, pick]] - P[rows], N[rows])
        width = np.where((height > 0) & (across[row, pick] < 1.0), np.minimum(height, 2 * radius), 2 * radius)
        return width, across[row, pick]
    return _by_rows(len(P), step)


def _grooves(F, graph, width, mask, min_area=castability.MIN_PATCH_AREA) -> list[dict]:
    """Every engraved groove, crevice and slit, narrowest first: per connected patch the area-median width (a groove's
    floor closes to nothing, so its smallest width says nothing)."""
    if not mask.any():
        return []
    labels, areas = _patch_area(graph, mask, F['A'])
    out = []
    for patch in np.flatnonzero(areas >= min_area):
        here = np.flatnonzero(labels == patch)
        order = here[np.argsort(width[here])]
        half = np.searchsorted(np.cumsum(F['A'][order]), areas[patch] / 2)
        out.append({'mm': round(float(width[order[min(half, len(order) - 1)]]), 3), 'at': np.round(F['P'][here].mean(0), 2).tolist()})
    return sorted(out, key=lambda g: g['mm'])


def _all_grooves(metal, first=None, min_area=castability.MIN_PATCH_AREA) -> list[dict]:
    """`_grooves` over SEEDS samplings of the skin, narrowest first, each place once. A crevice between a bead and a wall
    covers about as much as the smallest patch that counts, so one sampling finds it and the next does not: the same
    file was a yes and a no on seven printers. first: the thickness field already measured (seed 0).
    The metal is read once and only its skin is sampled: a whole `castability.analyse` for each sampling read a pave ring
    of 1.6 M faces three times over, and measured walls and flow that nobody asked for."""
    # not metal.triangles, which the mesh would keep: 0.14 GB that is needed only here
    bodies = castability.solid_bodies(metal.vertices.view(np.ndarray)[metal.faces])

    def sampled(seed: int) -> list[dict]:
        field = first if seed == 0 and first is not None else castability.skin_samples(bodies, seed=seed)[0]
        width, cosine = _outside_widths(field)
        mask = (width < 2 * GAP_REACH_MM - 1e-6) & (cosine < FACING['detail'])
        return _grooves(field, castability.sample_graph(field), width, mask, min_area)

    # the samplings are independent: the later ones run beside the first where there is memory for them
    gb = SAMPLING_GB_PER_MFACE * len(metal.faces) / 1e6
    with contextlib.ExitStack() as running:
        later = [running.enter_context(side_by_side.start(lambda s=s: sampled(s), f'sampling {s}', gb))
                 for s in range(1, SEEDS)]
        found = sampled(0)
        for branch in later:
            found += branch.result()
    out = []
    for g in sorted(found, key=lambda g: g['mm']):
        if all(np.linalg.norm(np.subtract(g['at'], h['at'])) > SAME_PLACE_MM for h in out):
            out.append(g)
    return out


def too_fine(metal, order, limit_mm: float) -> list[dict]:
    """All grooves and crevices narrower than limit_mm at once, narrowest first: [{mm, at}]. A sign-off names only the
    narrowest and takes minutes; this takes one. limit_mm: twice the pixel of the printer that says no (its 'why' gives
    the figure). Most are chance crevices between a bead, a seat and a wall: close or widen them, then ask again. Open V
    cuts are left out (`cuts.find` lists them): `crevices.close` fills what is named here, and must not fill an engraving."""
    found = _all_grooves(metal, min_area=BORDERLINE * castability.MIN_PATCH_AREA)
    return [g for g in found if g['mm'] < limit_mm]


def _thin_limits() -> dict:
    """{'wall', 'wire'}: the thickest section that some printer or process still says no to."""
    printed = [printer_limits(p) for p in pattern_machines().values()]
    floors = casting_data()['process_floor'].values()
    return {q: max([x[q][0] for x in printed if q in x] + [x[key][0] for x in floors]) for q, key in
            (('wall', 'wall_mm'), ('wire', 'filigree_mm'))}


def _second_look(metal, field, through, out: dict) -> None:
    """A wall or wire figure that some machine could refuse is not left to which samples fell where: a patch of about
    MIN_PATCH_AREA holds some 25 of them, and rg230's .33 lip was read as .54 in five samplings of six. The skin is
    sampled again, NEAR_TIMES as closely round every place that reads under the limits, and that reading counts."""
    limits = _thin_limits()
    kinds = {'wall': WALL_CLASSES, 'wire': ROD_CLASSES}
    thin = {q: through & np.isin(field['cls'], c) & (field['T'] < limits[q]) for q, c in kinds.items()}
    at = field['P'][thin['wall'] | thin['wire']]
    if not len(at):
        return
    # the written metal is closed as a rule: building the solid anew takes 106 s on 1.5 M faces
    # (not metal.triangles, which the mesh would keep)
    solid = m3d.Manifold(m3d.Mesh(np.asarray(metal.vertices, np.float32), np.asarray(metal.faces, np.uint32)))
    bodies = [solid] if solid.status() == m3d.Error.NoError and not solid.is_empty() \
        else castability.solid_bodies(metal.vertices.view(np.ndarray)[metal.faces])
    again = castability.thickness_field(bodies, near=at)
    graph = castability.sample_graph(again)
    again['cls'] = castability.classify_regions(again, graph, None)[0]
    graph = castability.sample_graph(again)
    close = np.isfinite(cKDTree(at).query(again['P'], distance_upper_bound=castability.NEAR_MM / 2, workers=-1)[0])
    stands = _through(again) & close
    for q, classes in kinds.items():
        found = _thinnest(again, graph, stands & np.isin(again['cls'], classes), again['T'])
        if found and found['mm'] < limits[q]:
            out[q] = found
        elif out[q] and out[q]['mm'] < limits[q]:      # the first sampling's thin place did not stand up
            rest = through & np.isin(field['cls'], classes) & ~thin[q]
            out[q] = _thinnest(field, castability.sample_graph(field), rest, field['T'])


def measure(field, metal=None) -> dict:
    """metal: the mesh `field` was sampled from, for a second look at thin places (`_second_look`).
    field: the thickness field of castability.analyse. Returns {wall, wire, gap, detail, spot} (each {mm, at} or
    None: the piece has none) and size_mm. gap: the narrowest place a slot reaches, because where it closes it fuses.
    spot: the thinnest patch of at least SPOT_AREA_MM2, any shape."""
    graph = castability.sample_graph(field)
    thickness, classes = field['T'], field['cls']
    width, cosine = _outside_widths(field)
    open_space = width < 2 * GAP_REACH_MM - 1e-6
    through = _through(field)
    out = {'wall': _thinnest(field, graph, through & np.isin(classes, WALL_CLASSES), thickness),
           'wire': _thinnest(field, graph, through & np.isin(classes, ROD_CLASSES), thickness)}
    out['gap'] = _thinnest(field, graph, open_space & (cosine < FACING['gap']), width)
    out['detail'] = next(iter(_grooves(field, graph, width, open_space & (cosine < FACING['detail']))), None)
    if metal is not None:
        _second_look(metal, field, through, out)
    out['spot'] = _thinnest(field, graph, through, thickness, SPOT_AREA_MM2)
    out['size_mm'] = np.ptp(field['P'], 0).round(2).tolist()
    return out


# ---------------------------------------------------------------------------------------------------- judging

def casting_data() -> dict:
    return yaml.safe_load(CASTING_YAML.read_text(encoding='utf-8'))


def pattern_machines() -> dict:
    """The printers and wax machines of the table (profiles kept only for old jobs are left out)."""
    return {name: p for name, p in printers.PROFILES.items() if p.get('table')}


def _short(quantity, found, limit, basis) -> str:
    return f"{quantity} {found['mm']:.2f} mm at {found['at']} is under {limit:g} mm ({basis})"


def _spot_risk(measures: dict, limit: float | None) -> list:
    spot = measures['spot']
    if limit is None or spot is None or spot['mm'] >= limit - TOLERANCE_MM:
        return []
    return [f"a small spot {spot['mm']:.2f} mm at {spot['at']} is under {limit:g} mm: a short pin, a tip or a sharp edge"]


def _cut_said(cut: dict) -> str:
    return (f"{cut['mm']:.2f} mm wide at half its depth ({cut['surface_mm']:.2f} mm at the surface, {cut['open_deg']} degrees "
            f"open) at {cut['at']}")


def _judge_cuts(measures: dict, limit: tuple | None) -> tuple[list, list]:
    """(why, unknown) for the open engraved cuts. limit: the machine's smallest detail (mm, basis), None where no maker
    states one: a line narrower than that at half its depth closes over the deeper half (bench.cuts)."""
    if 'cut' not in measures:
        return [], [OPEN_GROOVES]
    why, unknown, cut = [], [ROUND_GROOVES], measures['cut']
    if limit is None:
        return why, unknown + (['no maker figure for the smallest detail'] if cut and not measures['detail'] else [])
    if cut and cut['mm'] < limit[0] - TOLERANCE_MM:
        why.append(f'V cut {_cut_said(cut)} is under {limit[0]:g} mm ({limit[1]})')
    narrow = [c for c in measures['unmeasured_cuts'] if c['mm'] < limit[0] - TOLERANCE_MM]
    if narrow:
        unknown.append(f'{len(narrow)} narrow mark(s) too open or too round for a V cut, not judged: the narrowest '
                       f'{_cut_said(narrow[0])}')
    return why, unknown


def printer_limits(profile: dict) -> dict:
    """{quantity: (mm, basis)} for one machine: the maker's figures, and for pixel machines the 2 x pixel rule."""
    limits = {q: (float(v['mm']), v['basis']) for q, v in (profile.get('minimums') or {}).items()}
    if profile.get('pixel_rule', True):
        pixel = printers.FLOOR * profile['xy_um'] / 1000
        for q in QUANTITIES:
            if q not in limits or limits[q][0] < pixel:
                limits[q] = (round(pixel, 3), f"{printers.FLOOR:g} x the {profile['xy_um']:g} µm pixel")
    return limits


def fits_build(size_mm, build_mm) -> bool:
    """Does the box go into the build volume, turned as suits it."""
    return all(s <= r for s, r in zip(sorted(size_mm), sorted(build_mm)))


def flask_refusal(size_mm, machine: dict) -> str | None:
    """Why the machine's largest flask does not take it: the best of the three ways to stand the piece, two extents across
    the flask and the third along it. None: it fits, or the flask is not published."""
    a, b, c = size_mm
    height, diameter = machine.get('flask_h_mm'), machine.get('flask_dia_mm')
    stood = [float(np.hypot(x, y)) for x, y, z in ((a, b, c), (a, c, b), (b, c, a)) if height is None or z <= height]
    if not stood:
        return f"size {size_mm} mm: every way of standing it is taller than the {height:g} mm flask"
    if diameter is not None and min(stood) > diameter:
        return f"size {size_mm} mm does not fit a {diameter:g} mm flask"
    return None


def judge_printer(measures: dict, profile: dict, section: dict) -> dict:
    """section: judge_section for the machine's pattern. A machine that prints it says `yes`, and still names what may
    not cast from that pattern."""
    why, unknown = [], []
    if not fits_build(measures['size_mm'], profile['build_mm']):
        why.append(f"size {measures['size_mm']} mm does not fit the build volume {profile['build_mm']} mm")
    limits = printer_limits(profile)
    for q in QUANTITIES:
        found = measures[q]
        if found is None:
            continue
        if q not in limits:
            unknown.append(f'no maker figure for the smallest {q}')
        elif found['mm'] < limits[q][0] - TOLERANCE_MM:
            why.append(_short(q, found, *limits[q]))
    for told, more in zip((why, unknown), _judge_cuts(measures, limits.get('detail'))):
        told += more
    risks = _spot_risk(measures, limits.get('wire', (None,))[0])
    risks += [f'casting: {r}' for r in section['why'] + section['risks']]
    return {'answer': 'no' if why else 'yes', 'why': why, 'risks': risks, 'unknown': unknown}


def judge_section(measures: dict, pattern: str, data: dict) -> dict:
    """The casting process itself, whatever the machine: under the lowest reported section it is too thin; inside the
    reported range it depends on how large the thin area is, and the answer says so."""
    floor = data['process_floor'][pattern]
    why, risks = [], []
    for q, key in (('wall', 'wall_mm'), ('wire', 'filigree_mm')):
        found, (low, high) = measures[q], floor[key]
        if found is None:
            continue
        if found['mm'] < low - TOLERANCE_MM:
            why.append(_short(q, found, low, floor['source']))
        elif found['mm'] < high - TOLERANCE_MM:
            risks.append(f"{q} {found['mm']:.2f} mm at {found['at']}: inside the {low:g}-{high:g} mm range where the "
                         f"fill depends on the thin area")
    risks += _spot_risk(measures, floor['filigree_mm'][0])
    return {'answer': 'no' if why else 'yes', 'why': why, 'risks': risks}


def judge_caster(measures: dict, machine: dict, sections: dict) -> dict:
    """sections: judge_section per pattern. A piece that no pattern's casting can fill is refused by every caster."""
    why, risks, unknown = [], [], []
    filled = [p for p, s in sections.items() if s['answer'] == 'yes']
    if not filled:
        why += [w for s in sections.values() for w in s['why']]
    elif len(filled) < len(sections):
        risks.append(f"fills only from {' / '.join(filled)} patterns")
    risks += [f'{p} pattern: {r}' for p, s in sections.items() if s['answer'] == 'yes' for r in s['risks']]
    if machine.get('flask_h_mm') is None or machine.get('flask_dia_mm') is None:
        unknown.append('flask size not fully published')
    if refused := flask_refusal(measures['size_mm'], machine):
        why.append(refused)
    claim = machine.get('min_section_mm')
    if claim is None:
        unknown.append('no maker figure for the thinnest section it fills')
    else:
        why += [_short(q, measures[q], claim, 'maker claim') for q in ('wall', 'wire')
                if measures[q] and measures[q]['mm'] < claim - TOLERANCE_MM]
    return {'answer': 'no' if why else 'yes', 'why': why, 'risks': risks, 'unknown': unknown, 'method': machine['method'],
            'stone_in_place': machine['stone_in_place']}


def table(metal, order, field=None) -> dict:
    """field: the thickness field of a castability.analyse run already made on this metal (it is measured once).
    None: analyse it here. A piece that cannot be measured gets `no` from every machine."""
    if field is None:
        field = castability.analyse(metal.triangles, kind=order.kind, karat=int(order.karat.rstrip('k')),
                                    scale=1.0)[1]          # the written piece is in mm; never guess cm
    data = casting_data()
    machines, casters = pattern_machines(), {m['id']: m for m in data['machines']}
    if field is None:
        refused = {'answer': 'no', 'why': ['not measured: the mesh has no closed solid'], 'unknown': []}
        return {'measures': None, 'printers': {n: dict(refused) for n in machines},
                'casting_process': {p: dict(refused) for p in data['process_floor']},
                'casters': {n: dict(refused) for n in casters}}
    measures = measure(field, metal)
    measures['detail'] = next(iter(_all_grooves(metal, field)), None)
    short: list = []
    found, unmeasured = cuts.find(metal, short=short)
    coarsest = max(limit['detail'][0] for p in machines.values() if 'detail' in (limit := printer_limits(p)))
    measures['cut'] = next(iter(found), None)
    measures['short_cuts'] = [c for c in short if c['mm'] < min(coarsest, (measures['cut'] or {'mm': coarsest})['mm'])]
    measures['unmeasured_cuts'] = [c for c in unmeasured if c['mm'] < coarsest]
    sections = {p: judge_section(measures, p, data) for p in data['process_floor']}
    return {'measures': measures,
            'printers': {n: judge_printer(measures, p, sections[p['pattern']]) for n, p in machines.items()},
            'casting_process': sections,
            'casters': {n: judge_caster(measures, m, sections) for n, m in casters.items()}}


def of_parts(tables: dict[str, dict]) -> dict:
    """The answers for a piece cast in parts, {part: `table`}: a machine takes the piece only if it takes every part,
    and each reason names the part it is about. The joined body is cast by nobody, so none of its answers is here."""
    out: dict = {'measures': None, 'parts': {part: {'printers': len(usable_printers(t)),
                                                 'casters': sum(a['answer'] == 'yes' for a in t['casters'].values())}
                                          for part, t in tables.items()}}
    for group in ('printers', 'casting_process', 'casters'):
        out[group] = {}
        for key, first in next(iter(tables.values()))[group].items():
            every = [(part, t[group][key]) for part, t in tables.items()]
            worst = dict(first, answer='no' if any(a['answer'] != 'yes' for _, a in every) else 'yes')
            for told in ('why', 'risks', 'unknown'):
                if told in first:
                    worst[told] = list(dict.fromkeys(x if told == 'unknown' else f'part {part}: {x}'
                                                     for part, a in every for x in a[told]))
            out[group][key] = worst
    return out


def usable_printers(answers: dict) -> list[str]:
    """The printers whose pattern casting can also fill. A printer's own `yes` says only that it can print the piece: a wax
    printer is no use to a piece that fills from resin alone. answers: `table`."""
    patterns = pattern_machines()
    return [n for n, a in ((printers.current_name(n), a) for n, a in answers['printers'].items())
            if a['answer'] == 'yes' and answers['casting_process'][patterns[n]['pattern']]['answer'] == 'yes']


def short_line(measures: dict) -> list[str]:
    """The engraved cuts too short to be judged, narrower than any that is: told, as the same nook beside a bead was read
    as 0.11 mm, 0.2 mm or not at all when a pocket moved 0.03 mm."""
    short = measures.get('short_cuts') or []
    if not short:
        return []
    narrow = min(short, key=lambda c: c['mm'])
    return [f'{len(short)} engraved cut{"s" if len(short) > 1 else ""} too short to be judged (walls under '
            f'{castability.MIN_PATCH_AREA} mm2), the narrowest {narrow["mm"]:.2f} mm at {narrow["at"]}: a small change '
            'elsewhere can bring one over, and the machine answers move with it']


def said(answers: dict) -> str:
    """The table in one plain line, for the notes of the sign-off and the spec sheet: how many machines accept, and the one
    reason that the most of the others give, with its place. answers: `table`. A printer counts as `usable_printers`
    counts it: its own yes, and a pattern that casting can fill."""
    patterns, usable = pattern_machines(), usable_printers(answers)
    takes = [n for n, a in answers['casters'].items() if a['answer'] == 'yes']
    refused = [a['why'] or answers['casting_process'][patterns[name]['pattern']]['why']
               for name, a in ((printers.current_name(n), a) for n, a in answers['printers'].items()) if name not in usable]
    refused += [a['why'] for a in answers['casters'].values() if a['answer'] != 'yes']
    what = f"every one of the {len(answers['parts'])} parts" if answers.get('parts') else 'this piece'
    line = (f"machines: {len(usable)} of {len(answers['printers'])} printers and {len(takes)} of {len(answers['casters'])} "
            f'casting machines accept {what}.')
    # one reason per place and value: each machine adds its own limit behind it
    reasons = collections.Counter(r for why in refused for r in dict.fromkeys(
        w.split(' is under ')[0].split(' does not fit')[0].split(': every way')[0] for w in why))
    if parts := answers.get('parts'):      # the parts may go to different machines: say which one holds the count down
        worst, has = min(parts.items(), key=lambda p: (p[1]['printers'], p[1]['casters']))
        line += (f" Worst alone: part {worst}, {has['printers']} of {len(answers['printers'])} printers and "
                 f"{has['casters']} of {len(answers['casters'])} casting machines.")
        mine = [[w for w in why if w.startswith(f'part {worst}: ')] for why in refused]
        if any(mine):
            refused = [why for why in mine if why]
            reasons = collections.Counter(r for why in refused for r in dict.fromkeys(
                w.split(' is under ')[0].split(' does not fit')[0].split(': every way')[0] for w in why))
    if not reasons:
        return line
    reason, machines = reasons.most_common(1)[0]
    whole = next(w for why in refused for w in why if w.startswith(reason))
    tail = 'too fine for them' if ' is under ' in whole else 'too large for them'
    return f'{line} Most refuse for one reason ({machines} of the {len(refused)} that refuse): {reason}, {tail}.'


def no_route(answers: dict) -> list[str]:
    """Why nobody can make the piece: 'castable' names a machine, so a piece needs a printer whose pattern a casting
    machine can fill. Empty when there is such a pair. answers: `table`."""
    patterns = {n: p['pattern'] for n, p in pattern_machines().items()}
    filled = {p for p, a in answers['casting_process'].items() if a['answer'] == 'yes'}
    printed = {patterns[n] for n, a in answers['printers'].items() if a['answer'] == 'yes'}
    if usable_printers(answers) and any(a['answer'] == 'yes' for a in answers['casters'].values()):
        return []
    def why(answered) -> str:
        return '; '.join(sorted({w for a in answered for w in a['why']})[:3])
    if not printed:
        return [f'machines: no pattern machine prints it: {why(answers["printers"].values())}']
    if not filled:
        return [f'machines: no casting machine fills it: {why(answers["casting_process"].values())}']
    if not printed & filled:            # each half can be done, but by machines that do not go together
        unprinted = why(a for n, a in answers['printers'].items() if patterns[n] in filled)
        unfilled = why(a for p, a in answers['casting_process'].items() if p in printed)
        return [f'machines: only {" / ".join(sorted(printed))} patterns print it and only {" / ".join(sorted(filled))} patterns '
                f'fill, so put one side right. {" / ".join(sorted(filled))} printers: {unprinted}. '
                f'{" / ".join(sorted(printed))} casting: {unfilled}']
    return [f'machines: no casting machine takes it: {why(answers["casters"].values())}']
