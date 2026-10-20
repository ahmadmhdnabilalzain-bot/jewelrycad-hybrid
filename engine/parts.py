"""Multi-part, articulated and paired pieces (issue #68): tassels, drops, links, earring pairs, hinged parts.

Tripo returns one rigid blob for whatever the photo shows (analysis/COMPLEX_BENCHMARK.md: CB17's pair came back
fused, its tassels as rigid bars; CB16's drops fused into a row of cups). Designers build these pieces as separate
cast parts joined by findings and ship the cast parts laid out flat (H4/H5/H7, CONVENTIONS §5). This module:

1. **Copies.** `find_copies` finds the copies a photo shows (a pair of earrings) from the object mask;
   `crop_one_copy` crops ONE of them, so a pair costs one Tripo generation; the pair is mirrored after.
2. **Part graph.** `PartGraph` (from `DesignSpec.parts`, or `graph_from_reading` for a recorded reading):
   nodes are the rigid parts (head, link types, drops, bail, post), edges the joints (jump ring, hinge, pin, weld).
3. **Segment the AI mesh.** `split_copies` cuts a fused pair apart at the gap between the copies;
   `keep_sculpted` keeps only the figurative part the graph says is sculpted and drops what Tripo fused onto it
   (rigid tassels, cups where drops hang), because those parts are engineered.
4. **Engineered parts.** `bar_link`, `pave_link`, `drop`, `circle` (Hawaii), each with its eyes; sized from the
   reading's scale anchor.
5. **Assembly.** `assemble` hangs every part under its parent and threads a jump ring (findings.jump_ring) through
   the two eyes with ≥ 0.3 clearance to both (CONVENTIONS §5, castability `clearance`), or welds it.
6. **Layout.** `layout_flat` lays the cast parts out flat for casting as the designer files do (bracelet.layout_flat
   grid); bought findings (jump rings, posts, clips) go to the 3DM Findings layer and the spec sheet. The assembled
   hang is kept for renders and for the clearance check.

Frame (findings.py): the piece hangs along +Y (bail/post up), its face is the XY plane, its front faces +Z.
"""
from __future__ import annotations

import numpy as np
from scipy import ndimage


# --- 1. Copies in the photo --------------------------------------------------------------------------------

COPY_AREA_RATIO = 0.45  # two mask components are copies when the smaller has ≥ 45 % of the larger's area
GAP_SEARCH = (0.3, 0.7)  # a fused pair is cut at the emptiest column within the middle 30–70 % of the mask


def find_copies(mask: np.ndarray, expected: int | None = None) -> dict:
    """The copies a photo shows: {'n', 'boxes': [(x0, y0, x1, y1)], 'method'}. Separate copies are separate mask
    components of similar area; when the reading says ≥ 2 copies but they touch in the photo (one component),
    the mask is cut at its emptiest column near the middle (a pair is photographed side by side)."""
    lab, k = ndimage.label(mask)
    if k == 0:
        return {'n': 0, 'boxes': [], 'method': 'empty'}
    areas = ndimage.sum(mask, lab, range(1, k + 1))
    order = np.argsort(-areas)
    big = [int(i) + 1 for i in order if areas[i] >= COPY_AREA_RATIO * areas[order[0]]]
    if len(big) >= 2:
        boxes = []
        for lb in big:
            ys, xs = np.nonzero(lab == lb)
            boxes.append((int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1))
        # small pieces (a loose drop) go to the copy whose box is nearest
        boxes.sort()
        return {'n': len(boxes), 'boxes': boxes, 'method': 'components'}
    ys, xs = np.nonzero(mask)
    box = (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)
    if (expected or 1) < 2:
        return {'n': 1, 'boxes': [box], 'method': 'single'}
    cols = mask[:, box[0]:box[2]].sum(0).astype(float)
    w = len(cols)
    lo, hi = int(GAP_SEARCH[0] * w), int(GAP_SEARCH[1] * w)
    cut = box[0] + lo + int(np.argmin(ndimage.uniform_filter1d(cols, max(3, w // 50))[lo:hi]))
    boxes = []
    for x0, x1 in ((box[0], cut), (cut, box[2])):
        sub = mask[:, x0:x1]
        yy = np.nonzero(sub.any(1))[0]
        boxes.append((x0, int(yy.min()), x1, int(yy.max()) + 1))
    return {'n': 2, 'boxes': boxes, 'method': 'column_gap', 'cut_x': cut,
            'cut_fill': round(float(cols[cut - box[0]] / max(cols.max(), 1)), 3)}


def crop_one_copy(img, mask: np.ndarray, copies: dict, pad: float = 0.06):
    """Crop the photo (PIL image) to ONE copy, the one with the most object pixels (the most complete view),
    with `pad` × its size of margin. This crop, not the whole photo, goes to Tripo for a pair."""
    best = max(copies['boxes'], key=lambda b: mask[b[1]:b[3], b[0]:b[2]].sum())
    x0, y0, x1, y1 = best
    px, py = int(pad * (x1 - x0)), int(pad * (y1 - y0))
    W, H = img.size
    return img.crop((max(0, x0 - px), max(0, y0 - py), min(W, x1 + px), min(H, y1 + py))), best
