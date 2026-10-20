"""Karat-aware minimums for soft 21k/22k gold (issue #34, ledger #38/#40/#42).

22k casts at ~60-80 HV and 21k at ~97 HV against ~150 HV for 18k, so thin prongs, shanks, posts and springs
bend. No supplier publishes per-karat minimums; knowledge/expert/gold_production/engine_defaults.yaml derives
multipliers from hardness (confidence L). Every value here is READ from that YAML, never copied.

Founder rule: the designer floors (analysis/CONVENTIONS.md) stay the floors. So
- recommend: a structural part the engine generates is max(designer default, by_karat value,
  designer default x multiplier rounded up to 0.05) when the ordered karat is 21/22; 18k/14k are unchanged.
- castability: these values never FAIL a piece. A structural part below floor x multiplier gets a SOFT_KARAT
  warning (soft_karat_warnings), printed on the spec sheet.
- filigree, lace, pavé plates, decorative wire and engraving are never scaled.

usage: uv run python engine/karat.py 22 [prong=0.55 shank_fashion=1.0 ...]
"""
import math
import sys
from functools import lru_cache
from pathlib import Path

import yaml

DEFAULTS = Path(__file__).resolve().parent.parent / 'knowledge/expert/gold_production/engine_defaults.yaml'

# engine part name → (minimums_mm key or None, multiplier kind). kind 'not_scaled' keeps the designer gauge.
PARTS = {
    'prong': ('prong_diameter_small_stones', 'round'),
    'prong_waist': ('prong_waist', 'round'),
    'shank_fashion': ('shank_thickness_fashion', 'flat'),
    'shank_classic': ('shank_thickness_classic', 'flat'),
    'bezel_wall': ('bezel_wall_base', 'flat'),
    'pave_bead': ('pave_bead', 'round'),
    'ear_post': ('ear_post_diameter', 'round'),
    'hinge_pin': ('hinge_pin', 'flat'),
    'jump_ring_wire': (None, 'round'),
    'link_wire': (None, 'round'),
    'structural_wall': (None, 'flat'),
    'filigree': ('filigree_wire', 'not_scaled'),
    'lace': (None, 'not_scaled'),
    'pave_plate': ('pave_plate', 'not_scaled'),
    'decorative_wire': (None, 'not_scaled'),
    'engraving': (None, 'not_scaled'),
}
SOFT = (21, 22)
TOL_MM = 0.005   # measurement resolution: a part within 5 µm of the karat minimum is at the minimum


@lru_cache(maxsize=None)
def _load(path):
    return yaml.safe_load(Path(path).read_text(encoding='utf-8'))


def defaults():
    return _load(str(DEFAULTS))


def _karat(k):
    k = int(k)
    if k not in defaults()['allowed_karats']:
        raise ValueError(f'karat {k} not in allowed_karats {defaults()["allowed_karats"]}')
    return k


def _up05(x):
    """round up to 0.05 mm (the YAML's rounding rule), ignoring float noise"""
    return round(math.ceil(round(x / 0.05, 6)) * 0.05, 2)


def multiplier(part, karat):
    _, kind = PARTS[part]
    km = defaults()['karat_multipliers']
    if kind == 'not_scaled' or part in km['not_scaled']:
        return 1.0
    return float(km[kind][_karat(karat)])


def part_floor(part):
    """the designer floor (CONVENTIONS) for a part, or None when the YAML gives only a multiplier"""
    key, _ = PARTS[part]
    return defaults()['minimums_mm'].get(key, {}).get('floor') if key else None


def part_minimum(part, karat):
    """engine minimum for this part at this karat: the YAML's by_karat value, else floor x multiplier
    rounded up to 0.05; None when the part has no floor (multiplier-only parts)."""
    key, kind = PARTS[part]
    row = defaults()['minimums_mm'].get(key, {}) if key else {}
    if kind == 'not_scaled':
        return row.get('floor')
    if 'by_karat' in row:
        return float(row['by_karat'][_karat(karat)])
    fl = row.get('floor')
    return None if fl is None else _up05(fl * multiplier(part, karat))


def scale_part(part, designer_mm, karat):
    """the value recommend uses for an engine-generated part: max(designer default, karat minimum,
    designer default x multiplier rounded up to 0.05). 18k/14k and not-scaled parts keep the designer value."""
    k = _karat(karat)
    if PARTS[part][1] == 'not_scaled' or k not in SOFT:
        return float(designer_mm)
    mn = part_minimum(part, k) or 0.0
    return max(float(designer_mm), mn, _up05(designer_mm * multiplier(part, k)))


def pave_rules(karat, stone_mm=None):
    """22k: 4 beads per stone, no micro-pavé below 1.0 mm stones (minimums_mm.pave_bead.note)."""
    k = _karat(karat)
    r = {'bead_mm': part_minimum('pave_bead', k), 'beads_per_stone': None, 'micro_pave_allowed': True}
    if k == 22:
        r['beads_per_stone'] = 4
        r['micro_pave_allowed'] = stone_mm is None or stone_mm >= 1.0
    return r


def setting_allowed(setting, karat):
    """(allowed, note). Tension settings are refused in 21k/22k: propose a bezel or claw instead."""
    k = _karat(karat)
    fp = defaults()['functional_parts']
    if setting == 'tension':
        v = fp['tension_setting'][k]
        if v == 'not_allowed':
            return False, f'tension setting not allowed in {k}k: propose a bezel or claw setting'
        return True, f'tension setting in {k}k: {v}'
    return True, ''


def functional_part_spec(part, karat):
    """springs, clasp tongues and lever-backs: what to spec instead of casting them (functional_parts)."""
    if part not in ('spring', 'clasp_tongue', 'lever_back'):
        return None
    return str(defaults()['functional_parts']['springs_clasp_tongues_lever_backs'][_karat(karat)])


def soft_karat_warnings(parts, karat):
    """Warnings (never failures) for an ordered karat.

    parts: [{'part': name in PARTS, 'measured_mm': float, 'karat': optional own karat, 'setting': optional,
             'stone': optional, 'source': optional str}]. Returns [{'code', 'text', ...}].
    - SOFT_KARAT: a scalable structural part below floor x multiplier for the ordered karat
    - CLAW_DIAMOND_22K: claw-set diamonds in 22k
    - TENSION_NOT_ALLOWED: tension setting in 21k/22k
    - CAST_SPRING: springs / clasp tongues / lever-backs in 21k/22k
    - MIXED_KARAT: parts at another karat → stamp at the lowest
    """
    k = _karat(karat)
    d = defaults()
    out = []
    for p in parts:
        name = p.get('part')
        if name in PARTS and PARTS[name][1] != 'not_scaled' and k in SOFT and p.get('measured_mm') is not None:
            need = part_minimum(name, k)
            if need is not None and p['measured_mm'] < need - TOL_MM:
                out.append({'code': 'SOFT_KARAT', 'part': name, 'measured_mm': round(float(p['measured_mm']), 3),
                            'karat': k, 'karat_minimum_mm': need, 'designer_floor_mm': part_floor(name),
                            'source': p.get('source'),
                            'text': f'{name} {p["measured_mm"]:.2f} mm is below the {k}k minimum {need:.2f} mm '
                                    f'(designer floor {part_floor(name)} x {multiplier(name, k)}): it may bend '
                                    f'in soft {k}k gold'})
    settings = {p.get('setting') for p in parts}
    if k == 22 and any(p.get('setting') == 'claw' and str(p.get('stone', '')).startswith(('diamond', 'lab_diamond'))
                       for p in parts):
        out.append({'code': 'CLAW_DIAMOND_22K', 'karat': k,
                    'text': d['functional_parts']['diamond_claw_settings_in_22k']['value']})
    if 'tension' in settings:
        ok, note = setting_allowed('tension', k)
        if not ok:
            out.append({'code': 'TENSION_NOT_ALLOWED', 'karat': k, 'text': note})
    for p in parts:
        spec = functional_part_spec(p.get('part'), k)
        if spec and k in SOFT:
            out.append({'code': 'CAST_SPRING', 'part': p['part'], 'karat': k, 'text': spec})
    other = sorted({int(p['karat']) for p in parts if p.get('karat') is not None and int(p['karat']) != k})
    if other:
        low = min(other + [k])
        out.append({'code': 'MIXED_KARAT', 'karats': sorted(set(other + [k])), 'stamp_karat': low,
                    'text': f'{d["hallmarking"]["solder_and_findings"]["rule"]}: stamp the piece {low}k'})
    return out


def main(argv):
    k = int(argv[0])
    for a in argv[1:]:
        part, v = a.split('=')
        print(f'{part}: designer {v} → {k}k {scale_part(part, float(v), k)}')
    if len(argv) == 1:
        for part in PARTS:
            print(f'{part}: {k}k minimum {part_minimum(part, k)} (x{multiplier(part, k)})')


if __name__ == '__main__':
    main(sys.argv[1:])
