"""Issue #91: pavé melee counts derived from the field's extent (engine/stone_count.py) vs counted by eye.

Re-derives the 4 synthetic pavé cases whose recorded eye counts failed (PR #61, analysis/synth/readings.json).
Their parameters are engine/synth.py `sample_params` of the seeded plan (seed per case), copied here so this
script runs on main. For each case the true field is laid with seats.py's own layout (as pave_field builds it),
its edge-to-edge extent is what a reader measures, and the count is derived:
  exact   - extents and melee size read exactly
  ±5 %    - the worst of the 4 sign combinations of a 5 % error on each extent
  reader  - exact extents, but the melee size the recorded reading actually gave (size_rel x the photo's ID)
Run: uv run python analysis/understanding/pave_counts.py
"""
import itertools
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "engine"))
import seats as S  # noqa: E402
import stone_count as SC  # noqa: E402

# id: (kind, stone_d, patch_u, patch_v, eye count, reader's melee mm or None, ID mm or None)
# C0015 / C0162: one cylindrical field, arc = arc_deg x r_out (r_out = ID/2 + t), across = band w - 0.5.
# C0076 / C0120: flat signet table, patch = (table_l - 1.2) x (table_w - 1.2).
CASES = {
    "C0015": ("cyl", 1.4, math.radians(108) * (18.1324 / 2 + 1.79), 3.27 - 0.5, 40, 0.07, 18.1324),
    "C0076": ("flat", 1.15, 12.3 - 1.2, 9.6 - 1.2, 80, None, None),
    "C0120": ("flat", 1.0, 12.7 - 1.2, 9.9 - 1.2, 60, 0.06, 17.3196),
    "C0162": ("cyl", 1.3, math.radians(70) * (14.0684 / 2 + 1.63), 4.68 - 0.5, 30, 0.07, 14.0684),
}


def true_layout(d, u, v):
    p = S.pave_pitch(d)
    if v < p * (1 + math.sqrt(3) / 2):
        stones = S._rail_layout(d, u)[0]
    else:
        stones = S._hex_layout(d, u, v, d / 2)[0]
    us = [s[0] for s in stones]
    vs = [s[1] for s in stones]
    return len(stones), max(us) - min(us) + d, max(vs) - min(vs) + d


def derived(ext_u, ext_v, d):
    if ext_v < d * 1.5:
        return SC.row_count(ext_u, d)
    return SC.field_count(ext_u, ext_v, d)


def main():
    rows = []
    print("| case | true | eye | eye err | exact | ±5 % extents (worst) | reader's melee size |")
    print("|---|---|---|---|---|---|---|")
    for cid, (kind, d, u, v, eye, rel, idmm) in CASES.items():
        n, eu, ev = true_layout(d, u, v)
        exact = derived(eu, ev, d)
        worst = max((derived(eu * a, ev * b, d) for a, b in itertools.product((0.95, 1.05), repeat=2)),
                    key=lambda x: abs(x - n))
        rd = derived(eu, ev, rel * idmm) if rel else None
        tol = max(1, round(0.10 * n))
        rows.append((cid, n, eye, exact, worst, rd, tol))
        pct = lambda x: f"{x} ({(x - n) / n:+.0%})" + (" ✓" if abs(x - n) <= tol else " ✗")
        print(f"| {cid} {kind} {eu:.1f}×{ev:.1f} mm, {d} mm | {n} | {eye} | {(eye - n) / n:+.0%} | {pct(exact)} "
              f"| {pct(worst)} | {pct(rd) if rd else '—'} |")
    return rows


if __name__ == "__main__":
    main()
