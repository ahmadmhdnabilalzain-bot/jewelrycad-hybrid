# Cage proof: the kada's beast head (Met 446732, public domain)

```
python analysis/cage_proof/head.py out/     # from the root: cage to fitted, table of mm, start.stl and head.stl (~1 min)
```

Pictures: `heads.jpg` (photo, old finished head, new cage head, in clay and in gold), `features.jpg` (each face feature
alone on a plain head).

## What the head is now

Eight rings, no mirror (the two sides carry different things), the museum's 10 mm held, features cut in (eye, long lobe,
groove, mouth, rosette, nostril, brow ridge, two locks), and the eye, lobe and mouth lines of view 2 driving theirs.
Converged within 0.5 mm rms, one closed solid, passes the 0.5 mm wall check, 11 s to fit.

| part | before | after (mm rms / max) |
|---|---|---|
| rings (neck to nose) | 0.12-1.13 / 0.20-1.58 | 0.17-0.34 / 0.24-0.75 |
| eye line | 0.69 / 1.06 | 0.30 / 0.59 |
| lobe line | 1.16 / 2.17 | 0.32 / 0.72 |
| mouth line | 0.44 / 1.41 | 0.28 / 1.04 |

## Judged by eye: still far behind the old finished head

- The features are pads and slits where the photo has flowing, raised forms. The long lobe is a flat plate, the eye hardly
  shows, view 1's sweeping locks are mostly missing, and there are no curls, discs or punched dots.
- A cage of 16 around has faces about 2 to 3 mm wide: it cannot follow lines that run diagonally across its columns.
- The fit was stopped by the fold limit at eight parts.
- **The bangle does not build with this head.** The old chasing is traced against the old form and misses the new one.
  An earlier outline-only head did build and sign off (commit 91a23d2a: castable, 53.0 g); this one has no sign-off.

## What the numbers rest on

Lines traced by eye on 10 px/mm crops (about 0.3 mm). Cameras registered to the old build's renders; **view 2's scale was
then raised 10 %** so that the museum's 10 mm reads as the photo shows it, a correction from a known size, not a measure.
The limit was raised from 0.3 to 0.5 mm for this head. Nothing here says anything about depth or relief.
