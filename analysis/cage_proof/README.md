# Cage proof: the kada's beast head (Met 446732, public domain)

```
python analysis/cage_proof/head.py out/     # cage from a plain start to fitted, table of mm, start.stl and head.stl
cd engine && python -m bench.quick_check ../analysis/cage_proof/bangle/build.py photo.png
python analysis/cage_proof/sign.py out/     # the bangle with this head, full sign-off; writes sign_off.json
```

Pictures: `fit.jpg` (photo, start cage, fitted cage, head alone), `sheet.jpg` (photo, old build, bangle with the cage head).
`bangle/build.py` is the old build with only its base head form swapped for the fitted cage; the chasing is the old one.

## Numbers

Fit, mm rms / max, before → after (7 s):

| part | before | after |
|---|---|---|
| neck | 0.49 / 0.71 | 0.06 / 0.08 |
| collar | 0.57 / 1.13 | 0.10 / 0.24 |
| ruff | 0.68 / 1.19 | 0.10 / 0.19 |
| cheek | 0.80 / 1.28 | 0.07 / 0.17 |
| brow | 0.88 / 1.26 | 0.08 / 0.17 |
| eyes | 0.60 / 1.07 | 0.14 / 0.33 |
| muzzle | 0.66 / 1.04 | 0.10 / 0.31 |
| nose | 0.90 / 1.56 | 0.18 / 0.48 |
| ridge | 0.57 / 0.78 | 0.07 / 0.16 |
| lower lobe line | 1.02 / 1.29 | 0.06 / 0.21 |

Bangle build 127 s; full sign-off 326 s including the build: castable, nothing failing, 53.0 g 18k (old build 53.4 g).

**What these numbers are:** distance to lines traced by eye on 10 px/mm crops (good to about 0.3 mm), through cameras
registered to the old build's renders. They cover the outline and one inner line. They say nothing about depth or relief.

## Judged by eye: not better than the old build

- **The bare cage head is a smooth lump, not a beast.** No mouth, no brow, no ear, no muzzle shape. It lands on the outline
  and nothing else. Flat facets and a notch on the upper edge are left from the fit.
- **In the bangle it reads like the old build only because the old chasing is on it.** The collar ribs are weaker, the
  muzzle end is squarer, and small tabs show beside the hinge.
- **Too wide:** 13.25 mm against the museum's 10. View 2 is oblique and its outline pulls the width out; `fit` has no way
  to hold a known size.
- **No eye loop:** with this start an inset eye folded the cage during the fit at every depth tried (0.45, 0.3, 0.2), so it was
  taken out. Other muzzle and nose ring sizes folded or were refused as too thin at the nose: the start needs care.
- **The start is sized off the photo.** A start at half the height gave a smaller error on paper and a crumpled head.

## Next

Trace the inner forms (mouth, brow, lobes) onto their own loops; hold a known width; make the fit keep loops from
crossing instead of only refusing the fold.
