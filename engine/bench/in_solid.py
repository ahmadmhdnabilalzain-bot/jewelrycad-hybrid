"""Is what the reading lists in the finished metal? (audit 2026-12-23, CC-06)

    problems(reading, metal, piece.element_metal, piece.fills, piece.plated, piece.findings) -> ['element ...: ...']

`reading.differences` holds the script's own counts against the reading; this holds each element against the solid that
was written. `element_metal`: (name or words, closed mesh) for each copy of each element, as the script built it: the
element's own metal, or, for a cut (engraving, a hammered or florentine skin, engraved letters), the solid it removed.
An element that nothing here can show is refused by name.
"""
from __future__ import annotations

import seats
import trimesh

from bench import reading as R

PRESENT = 0.8           # a claimed body's share inside the metal: seats, windows and the finger hole may take the rest
EMPTY = 0.2             # a cut's share left inside the metal
SAME = 0.8              # two claims that share this much of each other are one piece of metal
MIN_MM3 = 0.01          # below this a claim is nothing a caster would see
TOUCH_MM = 0.03         # a cut's surface this close to the metal's is a wall of it
WALLED = 0.4            # share of a cut's surface that must be a wall: a body lying on the skin has one side
SHOWN = 0.02            # share of a solid element's surface that must be the metal's surface: less and nobody sees it
AIR = ('engraving.hand', 'engraving.bright_cut', 'engraving.laser', 'engraving.machine', 'texture.hammered',
       'texture.florentine')
RAISED_OR_CUT = ('motif.lettering', 'engraving.relief_cast')
FINISHED_AFTER = {'texture.satin_brushed': ('satin_yellow',), 'texture.sandblasted': ('satin_yellow',),
                  'texture.oxidised': ('oxidised', 'antiqued')}      # done at the bench: a plated area says where
BOUGHT = ('finding.', 'chain.', 'bail.')      # may be bought and placed as a finding instead of cast
OPENINGS = {'openwork.lattice': 2, 'openwork.pierced_sheet': 2, 'openwork.motif_frame': 1}     # ways through


def _bodies(meshes: list[trimesh.Trimesh], name: str) -> list:
    out = [b for m in meshes for b in seats.trimesh_to_manifold(m).decompose()]
    if not out:
        raise ValueError(f'element {name!r}: its solid is not a closed mesh')
    return out


def _walled(cut, metal: trimesh.Trimesh) -> float:
    """The share of a removed body's surface that the metal's surface runs along."""
    body = seats.manifold_to_trimesh(cut)
    points = trimesh.sample.sample_surface(body, 400, seed=0)[0]
    return float((trimesh.proximity.closest_point(metal, points)[1] <= TOUCH_MM).mean())


def _one(name: str, kinds: set[str], count: int, claimed: list, solid, metal) -> str | None:
    """What is wrong with the solids claimed for one element."""
    if not claimed:
        return 'no solid of it was given (Piece.element_metal), so nothing shows it was built'
    present, cut = [], []
    for body in claimed:
        if body.volume() < MIN_MM3:
            continue
        inside = (body ^ solid).volume() / body.volume()
        if inside >= PRESENT:
            if len(present) >= count or _walled(body, metal) >= SHOWN:     # the measure is slow: only as many as needed
                present.append(body)
        elif inside <= EMPTY and _walled(body, metal) >= WALLED:
            cut.append(body)
    if kinds & set(AIR):
        found, what = cut, 'cut into the metal'
    elif kinds & set(RAISED_OR_CUT):
        found, what = present + cut, 'in the metal or cut into it'
    else:
        found, what = present, 'in the finished metal'
    if len(found) < count:
        return f'{len(found)} of {count} {what} (a solid for each copy, at least {MIN_MM3} mm3)'
    holes = max((OPENINGS[k] for k in kinds if k in OPENINGS), default=0)
    if holes and (through := sum(b.genus() for part in found for b in (part ^ solid).decompose())) < holes:
        return f'openwork with {through} ways through its metal, needs {holes}'
    return None


def problems(reading: R.Reading, metal: trimesh.Trimesh, element_metal=(), fills=(), plated=(), findings=()) -> list[str]:
    wanted: dict[str, tuple[set, int]] = {}
    for e in reading.elements:
        name = e.words if e.name == R.OUTSIDE else e.name
        kinds, count = wanted.get(name, (set(), 0))
        wanted[name] = kinds | {e.name, e.technique}, count + e.count
    solid = seats.trimesh_to_manifold(metal)
    claims = {name: _bodies([m for n, m in element_metal if n == name], name)
              for name in wanted if any(n == name for n, _ in element_metal)}
    out = [f'element_metal names {n!r}, which reading.yaml does not list' for n in sorted({n for n, _ in element_metal} - set(wanted))]
    for name, (kinds, count) in wanted.items():
        if any(k.startswith('enamel.') for k in kinds) and not any(n.startswith('enamel_') for n, _ in fills):
            out.append(f'element {name!r}: the reading lists enamel and the piece has no enamel fill (Piece.fills)')
        if after := [a for k in kinds for a in FINISHED_AFTER.get(k, ())]:
            if not any(n in after for n, _ in plated):
                out.append(f'element {name!r}: no {" or ".join(dict.fromkeys(after))} area in Piece.plated shows where it goes')
            continue
        if findings and name.startswith(BOUGHT) and name not in claims:
            continue
        if fault := _one(name, kinds, count, claims.get(name, []), solid, metal):
            out.append(f'element {name!r}: {fault}')
    names = list(claims)
    for i, a in enumerate(names):
        for b in names[:i]:
            shared = sum((x ^ y).volume() for x in claims[a] for y in claims[b])
            if shared > SAME * max(sum(x.volume() for x in claims[a]), sum(y.volume() for y in claims[b])):
                out.append(f'elements {b!r} and {a!r}: the same metal is claimed for both')
    return out
