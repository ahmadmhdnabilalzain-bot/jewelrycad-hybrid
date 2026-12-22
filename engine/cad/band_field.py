"""Several pave fields on one band (brief 17; mermaid: 30 scale stones and 120 melee on the shank). Laid one by one
each started at the head on the same arc, so they stood in each other and the second ran out of room. Here they share
the band (cad.rows.field): one after the other from the head, filling its width, every count the reading's.

When the arc cannot hold them at their sizes, all step down together, never under the smallest melee."""
from __future__ import annotations

import numpy as np

from cad import rows as RW

# a field stands further apart than one row (CONV §3: stone + 0.05): every stone's light hole runs through the band and
# the holes close in toward the finger, so at a row's spacing the walls between them were 0.75 (mermaid), under the
# shank's 0.8 floor
LANE_GAP_MM = 0.25   # between the girdles of two lanes
RANK_GAP_MM = 0.2    # the least between two girdles of different ranks
STEP_MM = 0.05       # the stones step down by this


def sharing(spec, used: set, elements: list) -> list[int]:
    """The pave fields that must share the band: more than one on a band that is not split."""
    if any(e.name.startswith("arm_") for e in elements):
        return []
    fields = [i for i, g in enumerate(spec.stones) if i not in used and g.arrangement == "pave_field"]
    return fields if len(fields) > 1 else []


def lay(spec, rec, groups: list[int], shank, start: float, domed: bool, report: list) -> list:
    """The stones of `groups` on the shank from `start` degrees beside the head, both shoulders."""
    from cad import intent as I
    sizes = [round(min(I.stone_dims(rec, i, spec.stones[i])), 2) for i in groups]
    counts = [spec.stones[i].count for i in groups]
    while True:
        # the lanes' girdles sit under the top by the largest stone's drop: one surface for the whole field
        track = RW.Track(shank.path, domed=domed, lift=-I.PAVE_SEAT_DROP * min(sizes))
        laid = RW.field(track, list(zip(counts, sizes)), start, wall=I.PAVE_WALL_MM, gap=LANE_GAP_MM, add=RANK_GAP_MM)
        if [len(x) for x in laid] == counts or max(sizes) <= I.PAVE_MIN_MM:
            break
        sizes = [round(max(I.PAVE_MIN_MM, d - STEP_MM), 2) for d in sizes]
    out = []
    for i, d, stones in zip(groups, sizes, laid):
        g = spec.stones[i]
        out += [I.StoneIntent(g.shape, (d,), tuple(np.round(t.point(a), 4)), tuple(np.round(t.normal(a), 4)),
                              "flush" if g.setting == "flush" else "pave", shank.name, i) for a, t in stones]
        ends = [abs(a) for a, _ in stones] or [start]
        report.append({"element": f"stones[{i}] {g.role}", "photo": f"{g.count} x {g.shape} {g.setting} {g.arrangement}",
                       "sketch": "melee rows are below the sketch's resolution",
                       "intent": f"{len(stones)} of {g.count} x {d:.2f} in ranks across the band, "
                                 f"{min(ends):.0f}-{max(ends):.0f} deg from the head, both sides",
                       "why": "the reading's count; the fields share the band one after the other (cad.rows.field)"})
    if any(spec.stones[i].setting == "pave" for i in groups):
        shank.covers += ["technique:pave.bead_set"] + (["shank.style"] if shank.template == "shank.pave" else [])
    return out
