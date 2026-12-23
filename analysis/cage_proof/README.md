# Cage proof: the kada's beast head (Met 446732, public domain)

```
python analysis/cage_proof/head.py out/     # from the root: cage to fitted, table of mm, start.stl and head.stl (~1 min)
```

Pictures: `heads.jpg` (photo, old finished head, new cage head, in clay and in gold), `features.jpg` (each face feature
alone on a plain head).

## What the head with features does now: refused

At the 0.3 mm limit (the traces are good to that) `head.py` stops with `NotFitted`: brow 0.31 (worst 0.46), nose 0.34
(0.75) and the lobe line 0.32 mm rms (0.72). Every other part is within, eye 0.30 and mouth 0.28 (worst 1.04). The
pictures were made at 0.5 mm, a limit since taken back, with view 2 scaled by hand.

## Judged by eye: still far behind the old finished head

- The features are pads and slits where the photo has flowing, raised forms. The long lobe is a flat plate, the eye hardly
  shows, view 1's sweeping locks are mostly missing, and there are no curls, discs or punched dots.
- A cage of 16 around has faces about 2 to 3 mm wide: it cannot follow lines that run diagonally across its columns.
- The fit was stopped by the fold limit at eight parts.
- **The bangle does not build with this head.** The old chasing is traced against the old form and misses the new one.
  An earlier outline-only head did build and sign off (commit 91a23d2a: castable, 53.0 g); this one has no sign-off.

## What the numbers rest on

Lines traced by eye on 10 px/mm crops (about 0.3 mm). Cameras registered to the old build's renders; **view 2's scale was
raised 10 % by hand**, which is not a measure. Nothing here says anything about depth or relief.
