"""Estimated carats of a delivered stone: the trade's weight formulas, at the density of the ordered material.

    carats('emerald', 7.0, 5.0, depth_mm=3.1, material='cubic_zirconia', mesh_mm3=...)

ct = length x width x depth x factor (round and oval: average diameter squared), the factors and their dependence on
length / width from knowledge/expert/gems_settings/cuts_mm_carat.csv (weight_factor rows, for diamond). A shape without
a factor (cabochon) is its solid's volume. Real stones differ by about 10 %: girdle, bulge and depth vary."""
from __future__ import annotations

import csv
import re
from functools import cache
from pathlib import Path

import numpy as np

CHART = Path(__file__).resolve().parents[1] / 'knowledge/expert/gems_settings/cuts_mm_carat.csv'
DIAMOND_SG = 3.52                   # calibrated_sizes.csv SG-001; the chart's factors are for diamond
SPECIES = {                         # render material (render/library.py GEMS) -> stone_policy.STONE_TYPES
    'diamond': 'diamond_natural', 'lab_diamond': 'diamond_lab', 'cubic_zirconia': 'cz', 'pink_cz': 'cz', 'peach_cz': 'cz',
    'pink_sapphire': 'sapphire', 'citrine': 'amethyst'}
# calibrated_sizes.csv SG-008; inlays.ONYX, and banded agate is chalcedony too; gia.edu/moonstone
OTHER_SG = {'morganite': 2.765, 'onyx': 2.6, 'banded_agate': 2.6, 'moonstone': 2.58}


def species(material: str) -> str:
    """The key of stone_policy.STONE_TYPES a stone's material belongs to; `emerald_cz` is zirconia in an emerald's colour."""
    return SPECIES.get(material) or ('cz' if material.endswith('_cz') else material)


def density(material: str) -> float:
    import stone_policy as S
    if material in OTHER_SG:
        return OTHER_SG[material]
    if species(material) not in S.STONE_TYPES:
        raise ValueError(f'no density for the stone material {material!r}: its carats cannot be estimated')
    return S.STONE_TYPES[species(material)]['sg']


@cache
def weight_factors() -> dict[str, tuple[tuple[float, ...], tuple[float, ...]]]:
    """{shape: (length / width ratios, factors)}; a shape with one factor for every ratio has one entry."""
    by_ratio, single = {}, {}
    with CHART.open(encoding='utf-8') as f:
        for r in csv.DictReader(f):
            if r['parameter'] != 'weight_factor':
                continue
            shape = r['cut'].removesuffix('_brilliant')
            ratio = re.search(r'_lw([\d.]+)$', r['id'])
            if ratio:
                by_ratio.setdefault(shape, []).append((float(ratio[1]), float(r['value'])))
            else:
                single.setdefault(shape, float(r['value']))
    return {s: ((1.0,), (v,)) for s, v in single.items()} | {s: tuple(zip(*sorted(v))) for s, v in by_ratio.items()}


def carats(shape: str, length: float, width: float, depth_mm: float, material: str, mesh_mm3: float,
           sg: float | None = None) -> float:
    sg = density(material) if sg is None else sg
    if shape not in weight_factors():
        return mesh_mm3 * sg / 1000 / 0.2
    ratios, factors = weight_factors()[shape]
    face = ((length + width) / 2) ** 2 if shape in ('round', 'oval') else length * width
    return float(face * depth_mm * np.interp(max(length, width) / min(length, width), ratios, factors) * sg / DIAMOND_SG)
