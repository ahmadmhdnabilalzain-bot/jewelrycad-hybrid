"""Heights read off one photo's twins (`bench.twin_depth`), put into the start solids and into a cage.

In <job>/elements.yaml, beside `camera:` (which gives the lens):

    depth:
      mirror: true            # or turns: 6
      places:                 # a name -> the same place on every copy, photo px ([.nan, .nan] where a copy is hidden)
        base: [[412, 633], [655, 640]]
        tip:  [[420, 310], [610, 305]]
      zero: base              # the place that lies where the elements stand (z = 0)
      need_mm: 0.5            # a height that may be wrong by more than this is left out, by name
    elements:
      - {name: boss, shape: dome, points: [...], base: base, top: tip}    # z_mm and height_mm (a plate: thick_mm)

Flat pieces only: round a finger the zero of the piece is the finger's axis, which no twin marks.
"""
from __future__ import annotations

import math

import numpy as np

from . import cage, twin_depth

NEED_MM = 0.5


def heights(cam, depth: dict) -> tuple[dict, dict]:
    """depth: the block above. -> ({place: (z mm above `zero`, error mm)}, {place left out: its error mm}).
    Raises where `twin_depth.solve` refuses the view or the symmetry."""
    places, zero = depth.get('places') or {}, depth.get('zero')
    if zero not in places:
        raise ValueError(f'depth: "zero" names the place at z = 0, one of {sorted(places)}; got {zero!r}')
    names, need = list(places), float(depth.get('need_mm', NEED_MM))
    got = twin_depth.solve(cam, np.array([places[n] for n in names], float), mirror=bool(depth.get('mirror')),
                           turns=depth.get('turns'), face=bool(depth.get('face')),
                           click_px=float(depth.get('click_px', 1.5)), max_error_mm=need)
    base, kept, left = names.index(zero), {}, {}
    for i, name in enumerate(names):
        err = 0.0 if i == base else math.hypot(got.error_mm[i, 0], got.error_mm[base, 0])   # both ends of the height
        if err <= need:
            kept[name] = (float(got.points[i, 0, 2] - got.points[base, 0, 2]), float(err))
        else:
            left[name] = float(err)
    return kept, left


def apply(cam, spec: dict, parts: list) -> list[str]:
    """Give the start's parts their z_mm, height_mm or thick_mm from the places their elements name. -> lines for start.md."""
    depth = spec['depth']
    kept, left = heights(cam, depth)
    lines = ['', '## Heights from the twins (mm above ' + str(depth['zero']) + ')', '']
    lines += [f'- {n}: {z:.2f} +- {e:.2f}' for n, (z, e) in kept.items()]
    lines += [f'- {n}: left out, +- {e:.2f} is over the {depth.get("need_mm", NEED_MM)} needed' for n, e in left.items()]
    for element, part in zip(spec['elements'], parts):
        asked = {k: element[k] for k in ('base', 'top') if k in element}
        unknown = sorted(set(asked.values()) - set(kept) - set(left))
        if unknown:
            raise ValueError(f'element {part["name"]!r}: no place {", ".join(unknown)} in depth: places')
        if asked.get('base') in kept:
            part['args']['z_mm'] = round(kept[asked['base']][0], 3)
        if asked.get('top') in kept:
            key = {'dome': 'height_mm', 'plate': 'thick_mm'}.get(part['shape'])
            rise = kept[asked['top']][0] - part['args'].get('z_mm', 0.0) - (.3 if key == 'height_mm' else 0.0)   # start.solid's foot
            if not key or rise <= 0:
                raise ValueError(f'element {part["name"]!r}: top {asked["top"]!r} is for a dome or a plate and lies above its base')
            part['args'][key] = round(rise, 3)
        lines += [f'- **{part["name"]}: {k} {v!r} was left out, so this part keeps its own size**'
                  for k, v in asked.items() if v in left]
    return lines


def raise_rings(c: cage.Cage, kept: dict) -> list[str]:
    """Move every cage loop named like a kept place along z until its first point stands at that height. -> the loops moved."""
    if c.normal is not None and abs(c.normal[2]) > 1e-9:
        raise ValueError('the cage is mirrored across a plane that z leaves: heights would move both sides apart')
    moved = []
    for name, (z, _) in kept.items():
        if name in c.names:
            c.move(name, (0, 0, z - c.V[c.loop(name)[0], 2]))
            moved.append(name)
    return moved
