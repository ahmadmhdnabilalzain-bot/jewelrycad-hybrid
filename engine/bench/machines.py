"""Which machines can make this piece: the metal measured once, then judged against each pattern printer / wax machine
and each casting machine.

    rep = table(metal, order)                    # metal: the written piece (trimesh); order: bench.checklist.Order
    rep['printers']['formlabs_form3']  ->  {'answer': 'yes' | 'no', 'why': [...], 'unknown': [...]}

The limits come from knowledge/expert/gold_production (printer_profiles.yaml, casting_machines.yaml), each with its
source. A limit no source states is not invented: the quantity is listed under `unknown`, and `yes` means "nothing that
is known speaks against it". Page: agent/skills/machines.md.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import yaml

import castability
import printers

CASTING_YAML = printers.PROFILES_YAML.with_name('casting_machines.yaml')
QUANTITIES = ('wall', 'wire', 'gap', 'detail')
TOLERANCE_MM = 0.01          # the measurement's own noise (sample spacing): a section this close to a limit meets it
GAP_REACH_MM = 1.0           # gaps wider than twice this are not looked for: every machine resolves them
FACING = {'gap': -0.8, 'detail': -0.5}   # cosine between the two walls: parallel slots; steep grooves too
ROD_CLASSES, WALL_CLASSES = (0, 3), (1, 2, 4)   # castability.classify_regions: wire, prong / plate, structural, shank


# ---------------------------------------------------------------------------------------------------- measuring

def _patch_area(graph, mask, area) -> np.ndarray:
    """Per connected patch of the samples in mask: its area, indexed by patch label (labels returned too)."""
    labels, n = castability._components(graph, mask)
    return labels, np.bincount(labels[mask], weights=area[mask], minlength=n)


def _thinnest(F, graph, mask, value) -> dict | None:
    """The smallest value that a connected patch of at least MIN_PATCH_AREA reaches, and where: one stray sample at a
    sharp edge is not a thin spot. Binary search, because the patch area only grows with the threshold."""
    if not mask.any():
        return None
    steps = np.unique(np.round(value[mask], 3))
    lo, hi, found = 0, len(steps) - 1, None
    while lo <= hi:
        mid = (lo + hi) // 2
        thin = mask & (value <= steps[mid] + 5e-4)
        labels, areas = _patch_area(graph, thin, F['A'])
        if len(areas) and areas.max() >= castability.MIN_PATCH_AREA:
            here = labels == int(areas.argmax())
            found = {'mm': round(float(steps[mid]), 3), 'at': np.round(F['P'][here].mean(0), 2).tolist()}
            hi = mid - 1
        else:
            lo = mid + 1
    return found


def _outside_widths(F) -> tuple[np.ndarray, np.ndarray]:
    """Per sample: the width of the empty space in front of it, and the cosine between it and the wall across."""
    P, N, tree = F['P'], F['N'], F['tree']
    radius, centre = castability.shrinking_ball(P, -N, tree, GAP_REACH_MM)
    _, near = tree.query(centre, k=8, workers=-1)
    near = np.minimum(near, len(P) - 1)
    off = np.linalg.norm(P[near] - centre[:, None, :], axis=2)
    across = np.einsum('ikj,ij->ik', N[near], N)
    touching = (off <= radius[:, None] * 1.15) & (near != np.arange(len(P))[:, None])
    across = np.where(touching, across, 1.0)
    pick = across.argmin(1)
    row = np.arange(len(P))
    # the ball overshoots a narrow slot by s^2 / gap when the sample across sits s to the side; the height of that
    # sample above this wall does not
    height = np.einsum('ij,ij->i', P[near[row, pick]] - P, N)
    width = np.where((height > 0) & (across[row, pick] < 1.0), np.minimum(height, 2 * radius), 2 * radius)
    return width, across[row, pick]


def _narrowest_groove(F, graph, width, mask) -> dict | None:
    """The narrowest groove: per connected patch the area-median width (a groove's floor closes to nothing, so its
    smallest width says nothing), then the narrowest patch."""
    if not mask.any():
        return None
    labels, areas = _patch_area(graph, mask, F['A'])
    best = None
    for patch in np.flatnonzero(areas >= castability.MIN_PATCH_AREA):
        here = np.flatnonzero(labels == patch)
        order = here[np.argsort(width[here])]
        half = np.searchsorted(np.cumsum(F['A'][order]), areas[patch] / 2)
        mm = float(width[order[min(half, len(order) - 1)]])
        if best is None or mm < best['mm']:
            best = {'mm': round(mm, 3), 'at': np.round(F['P'][here].mean(0), 2).tolist()}
    return best


def measure(field) -> dict:
    """field: the thickness field of castability.analyse. Returns {wall, wire, gap, detail} (each {mm, at} or None:
    the piece has none) and size_mm."""
    graph = castability.sample_graph(field)
    thickness, classes = field['T'], field['cls']
    width, cosine = _outside_widths(field)
    open_space = width < 2 * GAP_REACH_MM - 1e-6
    out = {'wall': _thinnest(field, graph, np.isin(classes, WALL_CLASSES), thickness),
           'wire': _thinnest(field, graph, np.isin(classes, ROD_CLASSES), thickness)}
    for name, facing in FACING.items():
        out[name] = _narrowest_groove(field, graph, width, open_space & (cosine < facing))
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


def printer_limits(profile: dict) -> dict:
    """{quantity: (mm, basis)} for one machine: the maker's figures, and for pixel machines the 2 x pixel rule."""
    limits = {q: (float(v['mm']), v['basis']) for q, v in (profile.get('minimums') or {}).items()}
    if profile.get('pixel_rule', True):
        pixel = printers.FLOOR * profile['xy_um'] / 1000
        for q in QUANTITIES:
            if q not in limits or limits[q][0] < pixel:
                limits[q] = (round(pixel, 3), f"{printers.FLOOR:g} x the {profile['xy_um']:g} µm pixel")
    return limits


def judge_printer(measures: dict, profile: dict) -> dict:
    why, unknown = [], []
    size, room = sorted(measures['size_mm']), sorted(profile['build_mm'])
    if any(s > r for s, r in zip(size, room)):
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
    return {'answer': 'no' if why else 'yes', 'why': why, 'unknown': unknown}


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
    return {'answer': 'no' if why else 'yes', 'why': why, 'risks': risks}


def judge_caster(measures: dict, machine: dict) -> dict:
    why, unknown = [], []
    a, b, c = measures['size_mm']
    height, diameter = machine.get('flask_h_mm'), machine.get('flask_dia_mm')
    if height is None or diameter is None:
        unknown.append('flask size not fully published')
    # the best of the three ways to stand the piece: two extents across the flask, the third along it
    across = min(float(np.hypot(x, y)) for x, y, z in ((a, b, c), (a, c, b), (b, c, a)) if height is None or z <= height)
    if diameter is not None and across > diameter:
        why.append(f"size {measures['size_mm']} mm does not fit a {diameter:g} mm flask")
    if machine.get('min_section_mm') is None:
        unknown.append('no maker figure for the thinnest section it fills')
    return {'answer': 'no' if why else 'yes', 'why': why, 'unknown': unknown, 'method': machine['method'],
            'stone_in_place': machine['stone_in_place']}


def table(metal, order, field=None) -> dict:
    """field: the thickness field of a castability.analyse run already made on this metal (it is measured once).
    None: analyse it here. A piece that cannot be measured gets `no` from every machine."""
    if field is None:
        field = castability.analyse(metal.triangles, kind=order.kind, karat=int(order.karat.rstrip('k')))[1]
    data = casting_data()
    machines, casters = pattern_machines(), {m['id']: m for m in data['machines']}
    if field is None:
        refused = {'answer': 'no', 'why': ['not measured: the mesh has no closed solid'], 'unknown': []}
        return {'measures': None, 'printers': {n: dict(refused) for n in machines},
                'casting_process': {p: dict(refused) for p in data['process_floor']},
                'casters': {n: dict(refused) for n in casters}}
    measures = measure(field)
    return {'measures': measures,
            'printers': {n: judge_printer(measures, p) for n, p in machines.items()},
            'casting_process': {p: judge_section(measures, p, data) for p in data['process_floor']},
            'casters': {n: judge_caster(measures, m) for n, m in casters.items()}}
