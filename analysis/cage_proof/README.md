# Cage proof: the kada's beast head (Met 446732, public domain)

```
python analysis/cage_proof/head.py out/      # big form: cage and view 2's camera fitted together, out/head.stl
python analysis/cage_proof/relief.py out/    # relief in bench.clay on that form, out/relief.stl
```

`heads.jpg`: photo, old finished head, new head, same cameras, in clay and in gold. `features.jpg`: the cage's face
features alone on a plain head (a tool picture, not used on this head).

**Result: not passed. The old head is clearly better** (judged by the builder; no independent eye yet). The old head stays
the delivered one; nothing in `agent/pieces/met446732` changed. No sign-off and no bangle build for the new head.

## Locks with `clay.masses` (`locks.py`, `locks.jpg`)

The three locks of view 1 as overlapping domed bodies from outlines and crests, on the same big form: whole, smooth,
crisp valleys. Closer to the photo than the strokes of `relief.py`; still without the photo's waves and curled tips.

## Five locks with `clay.lock` (`lock.py`, `lock.jpg`; upper row raking light, lower row gold)

They grow out of the skin over a third of their length, overlap, curl and carry a groove. Judged by their builder only:
still slimmer and flatter than the old head's, the three lower ones read as blades because each cuts into the one under
it, no shared rounded valley, no curl at any root, and the grooves are uneven in the gold row. Not passed.

## Big form (cage)

Eight rings, no mirror, 10 mm held, outlines only. Converges at 0.3 mm: rings 0.06-0.13 mm rms, worst 0.31. View 2's
camera is solved with the form: outline 0.5 px (0.05 mm) mean at focal x0.98, so the views agree and **no hand scaling is
needed** (an earlier version stretched view 2 by 10 %). The focal drifts a little each round (0.996 to 0.976): the outline
pins it only weakly, so it is not a measure of size.

## Relief (clay)

61 of 62 traced strokes (one misses the clay: the nose end). Visible: locks, lobe, lids, mouth, nostril, rosette, punched
cheek. Against the photo: the locks and lobe lie apart as ridges on a smooth ground instead of nesting into one flowing
mass; the wide strokes are rippled along their length; the form is a smooth lozenge with no nose or brow steps.

Missing, as far as I looked: a `raise_` that stays smooth at 3 to 4 mm width, and a way to lift a traced closed outline
as a domed mass (`patch` + `press` was not tried upward).

## What it rests on

Lines traced by eye on 5x crops (about 0.3 mm). Cameras started from the old build's renders (`register.py`). Nothing
here says anything about depth or relief height: those are chosen numbers.
