"""Grams before anything is modelled, from the sizes alone: a band or hoop, a hollow tube, a flat plate (18k yellow
unless said). Stones, heads, findings and texture are not in it: add them, and quote the real weight from the mesh.

    python -m bench.estimate band 17.3 2 1.2            finger hole, width, thickness
    python -m bench.estimate tube 50 6 0.6              inner diameter of the hoop, tube diameter, wall
    python -m bench.estimate plate 300 0.8 --open .4    face area mm2, thickness, share of it pierced away
"""
from __future__ import annotations

import argparse
import math

import weight

SECTIONS = {'flat': 1.0, 'round': math.pi / 4}   # area over width x thickness: a rectangle, an ellipse (or half-ellipse)


def _grams(volume: float, karat: str, colour: str) -> float:
    return volume * weight.density(karat, colour) / 1000


def _positive(**sizes: float) -> None:
    bad = {k: v for k, v in sizes.items() if not v > 0}
    if bad:
        raise ValueError(f'must be more than 0: {bad}')


def band(inner_d: float, width: float, thick: float, karat: str = '18k', colour: str = 'yellow',
         section: str = 'flat') -> float:
    """A ring, bangle or hoop of one section all round (a round wire: width = thick, section round)."""
    _positive(inner_d=inner_d, width=width, thick=thick)
    if section not in SECTIONS:
        raise ValueError(f'section must be one of {list(SECTIONS)}, not {section!r}')
    return _grams(SECTIONS[section] * width * thick * math.pi * (inner_d + thick), karat, colour)


def tube(inner_d: float, outer: float, wall: float, karat: str = '18k', colour: str = 'yellow') -> float:
    """A hoop or bangle of round hollow tube `outer` across; wall = half of it is solid."""
    _positive(inner_d=inner_d, outer=outer, wall=wall)
    if wall > outer / 2:
        raise ValueError(f'a wall of {wall} does not fit in a tube {outer} across')
    area = math.pi / 4 * (outer ** 2 - (outer - 2 * wall) ** 2)
    return _grams(area * math.pi * (inner_d + outer), karat, colour)


def plate(area: float, thick: float, karat: str = '18k', colour: str = 'yellow', open_share: float = 0.0) -> float:
    _positive(area=area, thick=thick)
    if not 0 <= open_share < 1:
        raise ValueError(f'the pierced share must be from 0 to under 1, not {open_share}')
    return _grams(area * (1 - open_share) * thick, karat, colour)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('shape', choices=('band', 'tube', 'plate'))
    p.add_argument('sizes', type=float, nargs='+', help='see the lines above')
    p.add_argument('--karat', default='18k')
    p.add_argument('--colour', default='yellow')
    p.add_argument('--section', default='flat', choices=list(SECTIONS))
    p.add_argument('--open', type=float, default=0.0)
    a = p.parse_args(argv)
    if len(a.sizes) != (2 if a.shape == 'plate' else 3):
        p.error(f'{a.shape} takes {2 if a.shape == "plate" else 3} sizes')
    if a.shape == 'band':
        grams = band(*a.sizes, karat=a.karat, colour=a.colour, section=a.section)
    elif a.shape == 'tube':
        grams = tube(*a.sizes, karat=a.karat, colour=a.colour)
    else:
        grams = plate(*a.sizes, karat=a.karat, colour=a.colour, open_share=a.open)
    print(f'{grams:.1f} g {a.karat} {a.colour}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
