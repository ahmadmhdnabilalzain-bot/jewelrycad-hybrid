"""Stone counts of pavé fields and halos derived from geometry, not counted by eye (issue #91).

The first synthetic readings (PR #61, `analysis/synth/readings.json`) missed every pavé count by 30–55 %
(40 read vs 26 true, 80 vs 56, 60 vs 90, 30 vs 21; halo 27 vs 18): melee fields are too dense to count from a
photo. What a reader CAN see reliably is the field's extent and the melee size. The count then follows from the
same pitch rule `seats.pave_field` builds with (pitch = stone + 0.05, hex packing, CONVENTIONS §3), so the
understanding and the construction agree by construction.

The reader records, per stone group (`design_spec.StoneGroup`):
- `field_rel`: the field's extent edge to edge of the outermost stones, in the group's `size_ref` units
  (rings: / finger ID, like `size_rel`): `[along]` for a single row, `[along, across]` for a field, and an
  optional third value, the fill fraction of that bounding rectangle for a non-rectangular outline
  (an ellipse is 0.785). Along a curved band, `along` is the arc length on the outer surface.
A single row of up to ROW_EYE_MAX stones keeps the reader's count too (rubric v5, #98): every stone of a short
row is visible one by one, and in blind round v4 (UNDERSTANDING_CALIBRATION.md §11.3) the derived count turned
two correct eye counts of bead-set bars (5, 4) into misses (6, 5), because the reader measured the plate, margin
included, not edge to edge of the outer stones. The derived count is then only a cross-check in `notes`.
Rubric v6 (#173): the derived count of LARGE fields overshot 1.6–4.7× in blind rounds v4/v5 (V13, V20, V24, W04,
W09, W14, W17). Rebuilding those cases from their seeds (`analysis/understanding/pave_errors.py`) shows the pitch
model is exact (the true extents derive the true count on all 8) and the error is all in the reading: the melee
size read 25–45 % small against the field (count ~ 1/d²), single bead-set rows read as 2-row fields, and one scale
ref inconsistent with its own size estimate. What a reader can count reliably is small integers: the rows across
a field (1–6) and the stones in ONE row (round v5: every short row exact). So the reader now gives
- `rows`: stone rows across the field, and `per_row`: stones in one full row along (counted table by table;
  a row longer than ~25 counted over a marked part and scaled),
and the count is rows × per_row (× the fill fraction). The field_rel derivation stays as the fallback when the
grid is not given, and as a cross-check noted in `spec.notes` when they disagree by more than COUNT_TOL. The
same grid also implies the melee size from the row's length (`implied_stone_mm`), noted when it disagrees with
the read size by more than SIZE_TOL: the size misread that drove the overshoot.
Halos keep the reader's count. `halo_count` gives the ring `seats.halo_head` (PR #100) would lay, but real halos
vary in gap and come in stations (H4 is three halos in one group), and the size readings are too coarse for it:
on the recorded training readings it would have turned rg168's correct 10 into 9 and H4's 42 into 15.

`apply(spec)` replaces the read counts by the derived ones and says so in `spec.notes`; `derive(group)`
returns one group's count and the rule behind it.
"""
from __future__ import annotations

import math

import design_spec as D

# The pitch rule of seats.py (RULES["pave_gap"]), restated so this module stays importable without CadQuery;
# test_stone_count.py asserts the two agree.
PAVE_GAP = 0.05
NOMINAL_ID_MM = 17.3  # the rubric's scale bar: a US 7 finger hole (READING_RUBRIC step 3)
ROW_H = math.sqrt(3) / 2
ROW_EYE_MAX = 20  # a single row up to this many stones is counted by eye (rubric v5); longer rows are derived
COUNT_TOL = 0.20  # a counted grid and the field_rel derivation further apart than this are noted (count_tol > 20)
SIZE_TOL = 0.20   # the melee size implied by a counted row vs the read size: noted beyond this


def pitch(stone_d: float, gap: float = PAVE_GAP) -> float:
    return stone_d + gap


def stones_along(extent: float, stone_d: float, p: float | None = None) -> int:
    """Stones in a line whose outermost stones span `extent` mm edge to edge, at pitch p."""
    p = p or pitch(stone_d)
    return max(1, round((extent - stone_d) / p) + 1)


def row_count(length: float, stone_d: float, p: float | None = None) -> int:
    """A single bead-set row (rg154, `seats._rail_layout`)."""
    return stones_along(length, stone_d, p)


def field_count(length: float, width: float, stone_d: float, fill: float = 1.0, p: float | None = None,
                rows: int | None = None) -> int:
    """A hex-packed field (`seats._hex_layout`) whose stones span length × width mm edge to edge.
    Rows run along `length`, n_v rows of n_u stones; every other row is shifted half a pitch, which adds p/2
    to the extent along. A field too narrow for two rows is a single row, as `pave_field(layout="auto")`
    builds it. `fill` < 1 scales the count for a non-rectangular outline inside that bounding rectangle.
    `rows` (counted by the reader) replaces the rows the width would give."""
    p = p or pitch(stone_d)
    n_v = rows or max(1, round((width - stone_d) / (p * ROW_H)) + 1)
    if n_v == 1:
        return row_count(length, stone_d, p)
    n_u = max(1, round((length - stone_d - p / 2) / p) + 1)
    return max(1, round(n_u * n_v * fill))


def grid_count(rows: int, per_row: int, fill: float = 1.0) -> int:
    """A counted grid: `rows` rows of `per_row` stones (seats._hex_layout lays every row with the same count)."""
    return max(1, round(rows * per_row * fill))


def implied_stone_mm(along_mm: float, per_row: int, rows: int = 1, gap: float = PAVE_GAP) -> float:
    """The melee size a row of `per_row` stones spanning `along_mm` edge to edge implies at pitch stone + gap.
    A hex field's alternate rows are shifted half a pitch, which adds p/2 to the extent along:
    along = d + (n - 1)(d + g) [+ (d + g)/2]  →  d = (along - g(n - 1 + h)) / (n + h), h = 1/2 for 2+ rows."""
    h = 0.5 if rows > 1 else 0.0
    return (along_mm - gap * (per_row - 1 + h)) / (per_row + h)


def halo_count(centre_d: float, halo_d: float, gap: float = PAVE_GAP) -> int:
    """Melee around a round centre: centres on r = (centre + melee) / 2 + gap, at pitch melee + gap."""
    r = (centre_d + halo_d) / 2 + gap
    return max(3, math.floor(2 * math.pi * r / (halo_d + gap) + 1e-9))


def _ref_mm(g: D.StoneGroup) -> float | None:
    """mm per size_ref unit for this group: from its own size_mm_est / size_rel pair, else the nominal
    US 7 finger hole for ring readings."""
    if g.size_mm_est and g.size_rel:
        return g.size_mm_est / g.size_rel
    if g.size_ref == "finger_id":
        return NOMINAL_ID_MM
    return None


def stone_mm(g: D.StoneGroup) -> float | None:
    if g.size_mm_est:
        return g.size_mm_est
    ref = _ref_mm(g)
    return g.size_rel * ref if (g.size_rel and ref) else None


def _fill(g: D.StoneGroup) -> float:
    return g.field_rel[2] if g.field_rel and len(g.field_rel) > 2 else 1.0


def counted(g: D.StoneGroup) -> tuple[int, str] | None:
    """(count, rule) of a pavé group whose grid the reader counted (rubric v6), or None."""
    if g.setting != "pave" or not g.per_row:
        return None
    rows, fill = g.rows or 1, _fill(g)
    return grid_count(rows, g.per_row, fill), (f"counted grid {rows} × {g.per_row}"
                                               + (f" (fill {fill:.2f})" if fill != 1.0 else ""))


def derive(g: D.StoneGroup) -> tuple[int, str] | None:
    """(count, rule) for a group whose count follows from geometry, or None (keep the reader's count)."""
    d = stone_mm(g)
    if not d:
        return None
    if g.field_rel and g.setting == "pave":
        ref = _ref_mm(g)
        if not ref:
            return None
        ext = [x * ref for x in g.field_rel[:2]]
        fill = g.field_rel[2] if len(g.field_rel) > 2 else 1.0
        p = pitch(d)
        if len(ext) == 1 or g.rows == 1:
            return row_count(ext[0], d, p), f"row {ext[0]:.1f} mm of {d:.2f} mm melee at pitch {p:.2f}"
        n = field_count(ext[0], ext[1], d, fill, p, rows=g.rows)
        return n, (f"hex field {ext[0]:.1f} × {ext[1]:.1f} mm" + (f" (fill {fill:.2f})" if fill != 1.0 else "")
                   + f" of {d:.2f} mm melee at pitch {p:.2f}")
    return None


def eye_counted(g: D.StoneGroup) -> bool:
    """A single row short enough to count stone by stone: the reader's count stands (rubric v5)."""
    return bool(g.field_rel) and len(g.field_rel) == 1 and 1 <= g.count <= ROW_EYE_MAX


def apply(spec: D.DesignSpec) -> list[str]:
    """Replace read counts by derived ones (in place). Returns one line per changed group, also appended to
    spec.notes so the reading stays auditable. Short single rows keep the eye count; a derived count that
    disagrees is noted as a cross-check."""
    lines, checks = [], []
    for g in spec.stones:
        c = counted(g)
        if c is not None:  # rubric v6: the counted grid stands; the field_rel derivation is a cross-check
            n, rule = c
            m = derive(g)
            if m and abs(m[0] - n) > COUNT_TOL * n:
                checks.append(f"{g.role} grid counted {n}, measured {m[0]} ({m[1]})")
            ref, d = _ref_mm(g), stone_mm(g)
            if g.field_rel and ref and d:
                di = implied_stone_mm(g.field_rel[0] * ref, g.per_row, g.rows or 1)
                if di > 0 and abs(di - d) > SIZE_TOL * di:
                    checks.append(f"{g.role} size read {d:.2f} mm, the counted row implies {di:.2f} mm")
            if n != g.count:
                lines.append(f"{g.role} count {g.count} → {n} ({rule})")
                g.count = n
            continue
        r = derive(g)
        if r is None:
            continue
        n, rule = r
        if eye_counted(g):
            if n != g.count:
                checks.append(f"{g.role} row counted {g.count}, measured {n} ({rule})")
            continue
        if n != g.count:
            lines.append(f"{g.role} count {g.count} → {n} ({rule})")
            g.count = n
    if lines:
        spec.notes = (spec.notes + " " if spec.notes else "") + "Derived counts: " + "; ".join(lines) + "."
    if checks:
        spec.notes = (spec.notes + " " if spec.notes else "") + "Eye counts kept: " + "; ".join(checks) + "."
    return lines
