"""What is not one plain polished gold: plated areas, enamel and stone inlays, and how each thing looks in a picture.

    look = material('emerald')                       # a stone, a gold, a plating or an enamel, as render/bench_look.py takes it
    plain, dressed = areas(metal, plated)            # the metal with its plated areas cut out as bodies of their own
    problems = fill_problems(metal, fills)           # enamel that runs into the metal, or lies in no cell
    problems += bought_problems(metal, fills, findings)          # a pearl or a bought part that the gold cuts into

A plated area is given as a closed mesh round the skin that is plated, one per casting: the pavé field of a butterfly, a
panther's coat. 'oxidised' is the soft black in a relief's recesses, 'antiqued' the brown of old gold: `relief.recess` or
`heightmap.tiles` gives the mesh, bright edges left out.
Fills (enamel, onyx, mother-of-pearl) are laid in after casting: they go on the 3DM's Inlays layer, never into the STL.
Their cells are cut into `metal` by build.py.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import trimesh

sys.path.append(str(Path(__file__).resolve().parents[2] / 'render'))
import library  # noqa: E402

GOLD = {'yellow': (1.0, .72, .33), 'rose': (.93, .62, .48), 'white': (.88, .88, .87)}       # as the pictures draw it
PLATING = {'rhodium': GOLD['white'], 'black_rhodium': (.075, .075, .08), 'yellow_gold': GOLD['yellow'],
           'rose_gold': GOLD['rose'], 'oxidised': (.022, .021, .020), 'antiqued': (.095, .055, .030),
           'satin_yellow': GOLD['yellow']}
ROUGH = {'oxidised': .42, 'antiqued': .40, 'satin_yellow': .30}   # soft, never a mirror; every other metal is polished
POLISHED = .08
AFTER = {'oxidised': 'blackened in the recesses, the raised parts rubbed bright again',
         'satin_yellow': 'brushed to a satin, not mirror polished',
         'antiqued': 'brown patina left in the recesses, the raised parts rubbed bright again'}   # what the workshop does, where it
#                                                                                           is not a plating
ENAMEL = {'black': (.006, .006, .007), 'white': (.80, .79, .76), 'red': (.36, .012, .012), 'green': (.01, .12, .045),
          'blue': (.012, .03, .22), 'light_blue': (.12, .38, .60), 'turquoise': (.03, .42, .43), 'pink': (.72, .22, .30), 'purple': (.13, .016, .26),
          'orange': (.68, .15, .02), 'yellow': (.76, .48, .03), 'brown': (.09, .032, .012), 'grey': (.20, .20, .21),
          # painted and encrusted enamel runs through a scale of tones: pale on the raised parts, dark in the hollows
          'ice_blue': (.53, .69, .88), 'sky_blue': (.33, .50, .76), 'cornflower': (.19, .33, .58), 'denim_blue': (.10, .19, .42),
          'navy': (.030, .065, .21), 'midnight': (.007, .012, .035), 'forest_green': (.009, .035, .013), 'moss_green': (.045, .075, .040),
          'clear_flux': (.26, .23, .11),                                  # clear over gold: the metal shows through
          'painted': (.16, .33, .66)}                                     # tones that run: the mesh carries its own vertex colours
# clear coloured enamel: what is left of white light that goes down to the gold and back. The engraved floor shines through
CLEAR_ENAMEL = {'clear_green': (.06, .42, .10), 'clear_red': (.55, .02, .02), 'clear_yellow': (.95, .62, .07), 'clear_blue': (.05, .14, .55)}
CLEAR_WAY_MM = 0.6                            # the way of that light: a cell 0.3 deep, down and back
SEEN_THROUGH = library.GEM_COLOUR_MM          # mm of stone behind a facet's colour: its own depth, matched by eye
LAID_IN = 0.02                                # a fill may share this much of its volume with the metal (facets)
TOUCH_MM = 0.2                                # a fill this far or farther from the metal and every finding is loose
# a bought part is never cut to fit. Measured on our pieces (30 December): parts that only rest on the gold share up to
# 0.0002 mm3 (facets), the smallest real cut found was 0.008 mm3; drilled pearls in their seats have 0 mm2 of skin on the
# gold, the two that the parrot's mount had trimmed 35 and 60 mm2
BOUGHT_IN_GOLD_MM3 = 0.001
ON_SKIN_MM = 0.004                            # nearer than this to the gold is on it: a glued joint keeps 0.02 or more
CUT_SKIN_MM2 = 0.5
SKIN_POINTS = 20_000


def material(name: str) -> dict:
    """Shader inputs for a gold colour, a plating, `enamel_<colour>` or any stone of render/library.py."""
    key = str(name).lower().strip().replace(' ', '_').replace('-', '_')
    metal = GOLD.get(key) or PLATING.get(key)
    if metal:
        return {'Base Color': (*metal, 1), 'Metallic': 1, 'Roughness': ROUGH.get(key, POLISHED)}
    if key[7:] in CLEAR_ENAMEL and key.startswith('enamel_'):
        return clear_enamel(key[7:])
    if key.startswith('enamel_'):
        colour = ENAMEL.get(key[7:])
        if colour is None:
            raise ValueError(f'no enamel {key[7:]!r}; known: {sorted(ENAMEL | CLEAR_ENAMEL)}')
        return {'Base Color': (*colour, 1), 'Roughness': .04, 'IOR': 1.52, 'Coat Weight': .5}
    if key.endswith('_cz') and key not in library.GEMS:            # zirconia in another stone's colour
        cz, colour = library.gem('cubic_zirconia'), library.gem(key[:-3])
        stone = cz | {k: colour[k] for k in ('absorb', 'density') if k in colour}
    else:
        stone = library.gem(key)
    if 'body' in stone:
        return {'Base Color': (*stone['body'], 1), 'Roughness': stone['roughness'], 'IOR': stone['n']}
    through = tuple(round(a ** (stone['density'] * SEEN_THROUGH), 4) for a in stone['absorb'])
    return {'Base Color': (*through, 1), 'Roughness': 0, 'IOR': stone['n'], 'Transmission Weight': 1}


def clear_enamel(colour: str) -> dict:
    """Shader inputs for clear coloured enamel: glass that the gold under it is seen through, in the enamel's colour."""
    left = CLEAR_ENAMEL[colour]
    return {'Base Color': (*left, 1), 'Roughness': 0, 'IOR': 1.52, 'Transmission Weight': 1}


def clear_absorb(colour: str) -> tuple:
    """What one mm of clear enamel lets through (r, g, b), for the renderer that colours by depth."""
    return tuple(c ** (1 / CLEAR_WAY_MM) for c in CLEAR_ENAMEL[colour])


def areas(metal: trimesh.Trimesh, plated) -> tuple[trimesh.Trimesh, list[tuple[str, trimesh.Trimesh]]]:
    """(the metal left plain, [(plating, its body)]). Exact cuts, for pictures only: the casting is never divided."""
    import seats
    left, out = seats.trimesh_to_manifold(metal) if len(plated) else None, []
    for name, region in plated:
        if name not in PLATING:
            raise ValueError(f'no plating {name!r}; known: {sorted(PLATING)}')
        body, left = left.split(seats.trimesh_to_manifold(region))
        if body.is_empty():
            raise ValueError(f'the {name} area holds no metal: it must be a closed mesh round the skin that is plated')
        out.append((name, seats.manifold_to_trimesh(body)))
    return (seats.manifold_to_trimesh(left) if out else metal), out


def plating_lines(plated) -> list[str]:
    """What the workshop does after casting, one line per plating: for the factory page and the spec sheet."""
    count: dict = {}
    for name, _ in plated:
        count[name] = count.get(name, 0) + 1
    return [f'{name.replace("_", " ")}: {AFTER[name]}: {n} area(s), see the picture' if name in AFTER else
            f'{name.replace("_", " ")} plate: {n} area(s), mask the rest; see the picture' for name, n in count.items()]


def _finding_solid(name: str, mesh: trimesh.Trimesh):
    import seats
    try:
        return seats.trimesh_to_manifold(mesh)
    except ValueError as e:
        raise ValueError(f'fill check: finding {name} ({len(mesh.faces)} faces): {e}') from e


def held_findings(metal_solid, findings) -> tuple[list, list[str]]:
    """(solids of the bought parts that hang together with the metal, names of those that float). A part is held when it
    touches the metal or another held part, so a chain of bought parts counts and a loose one holds nothing."""
    loose = [(name, _finding_solid(name, mesh)) for name, mesh in findings]
    held, reach = [], [metal_solid]
    while reach:
        holder = reach.pop()
        touching = [f for f in loose if f[1].min_gap(holder, TOUCH_MM) < TOUCH_MM]
        loose = [f for f in loose if f not in touching]
        held += [solid for _, solid in touching]
        reach += [solid for _, solid in touching]
    return held, [name for name, _ in loose]


def fill_problems(metal: trimesh.Trimesh, fills, findings=()) -> list[str]:
    """What is wrong with the fills. findings: bought parts in place, (name, mesh): a fill that touches one is held, if
    that part is itself held by the metal (directly or through other bought parts)."""
    import seats
    if not len(fills):
        return []
    solid = seats.trimesh_to_manifold(metal)
    held, floating = held_findings(solid, findings)
    return [said for fill in fills for said in fill_problem(solid, held, floating, fill)]


def fill_problem(solid, held, floating, fill) -> list[str]:
    """One fill's. solid: the metal, or all of it near the fill; held, floating: `held_findings` of the WHOLE metal."""
    import seats
    name, mesh = fill
    material(name)                                                            # an unknown name raises here
    body = seats.trimesh_to_manifold(mesh)
    shared = (body ^ solid).volume() / max(body.volume(), 1e-9)
    if shared > LAID_IN:
        return [f'fill {name}: {100 * shared:.0f} % of it lies in solid metal: cut its cell first']
    if shared <= 0 and all(body.min_gap(holder, TOUCH_MM) >= TOUCH_MM for holder in (solid, *held)):    # an overlap is a touch
        loose = f' (not counted, they float themselves: {", ".join(floating)})' if floating else ''
        return [f'fill {name}: touches no metal and no finding within {TOUCH_MM} mm{loose}']
    return []


def _place(solid) -> list[float]:
    box = np.array(solid.bounding_box()).reshape(2, 3)
    return [round(float(v), 1) for v in box.mean(0)]


def _on_skin(metal: trimesh.Trimesh, part: trimesh.Trimesh) -> tuple[float, list[float]]:
    """(mm2 of the part's skin that has gold right outside it, the middle of that area): the face where a part was cut by
    the gold itself. A sample of SKIN_POINTS faces, by area, on a fine part."""
    import rays
    near = np.flatnonzero(((part.triangles_center > metal.bounds[0] - .1)
                           & (part.triangles_center < metal.bounds[1] + .1)).all(1))
    if not len(near):
        return 0.0, []
    weight = part.area_faces[near]
    if len(near) > SKIN_POINTS:
        total = weight.sum()
        near = near[np.random.default_rng(0).choice(len(near), SKIN_POINTS, p=weight / total)]
        weight = np.full(SKIN_POINTS, total / SKIN_POINTS)
    out = part.triangles_center[near] + ON_SKIN_MM * part.face_normals[near]
    way = np.tile((0.5773, 0.5774, 0.5775), (len(out), 1))
    far, normal = rays.first_hit(metal, out, way)
    inside = np.isfinite(far) & (np.einsum('ij,ij->i', normal, way) > 0)          # the first wall is met from within
    if not inside.any():
        return 0.0, []
    at = np.average(part.triangles_center[near][inside], axis=0, weights=weight[inside])
    return float(weight[inside].sum()), [round(float(v), 1) for v in at]


def bought_problems(metal: trimesh.Trimesh, fills=(), findings=()) -> list[str]:
    """Every bought part against the metal by solids: the findings and the pearls among the fills (a faceted stone has its
    seat, `gem_fit`; enamel and cut inlays are made to fit their cells, `fill_problems`). A drilled hole and a cup are
    where the part has no gold, so any gold in the part's own solid is a fault. A pearl is checked once more: one that was
    trimmed to the gold before it got here shares nothing with it, but its skin lies on the gold."""
    import seats
    parts = [*findings, *((name, mesh) for name, mesh in fills if name == 'pearl')]
    if not parts:
        return []
    try:
        gold = seats.trimesh_to_manifold(metal)
    except ValueError as e:
        return [f'bought parts: not checked, the metal is no closed solid ({e})']
    out = []
    for name, mesh in parts:
        try:
            solid = seats.trimesh_to_manifold(mesh)
        except ValueError as e:
            out.append(f'bought part {name}: no closed solid ({e}), so nobody can say whether the gold cuts into it')
            continue
        shared = solid ^ gold
        if shared.volume() > BOUGHT_IN_GOLD_MM3:
            most = max(shared.decompose(), key=lambda m: m.volume())
            out.append(f'bought part {name}: {shared.volume():.3f} mm3 of it stands in the gold, most at {_place(most)}: '
                       'cut its recess/hole in the metal or move it')
        elif name == 'pearl' and solid.min_gap(gold, 2 * ON_SKIN_MM) < 2 * ON_SKIN_MM:
            area, at = _on_skin(metal, mesh)
            if area > CUT_SKIN_MM2:
                out.append(f'bought part pearl: {area:.1f} mm2 of its skin lies on the gold at {at}: it was cut to the '
                           'shape of the gold, or has no room for the adhesive; model the whole bought pearl with a gap')
    return out


def fill_table(fills) -> list[tuple[str, trimesh.Trimesh, dict]]:
    """Fills as export.deliver takes them."""
    out = []
    for i, (name, mesh) in enumerate(fills):
        face, volume = float(mesh.area) / 2, abs(float(mesh.volume))              # a thin tile: its face is half its skin
        out.append((f'{name} {i + 1}', mesh, {'material': name, 'area_mm2': round(face, 2),
                                              'volume_mm3': round(volume, 3), 'depth': round(volume / face, 2)}))
    return out
