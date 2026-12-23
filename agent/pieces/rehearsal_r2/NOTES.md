# rehearsal_r2: a parrot pendant, 73 mm, 18k yellow

**Not finished: known fault.** The gold mount cuts two chips of 0.35 mm3 each off a bought pearl (`pearls()` in
`body.py` keeps the largest body and drops them). A bought pearl cannot be cut: whoever reshapes this piece must
move the mount or seat the pearl, then sign it again. Do not count it as finished until then.

Status, round two (23 Dec 2026): **standard version castable, 3 of 3 readers "same piece"**; lightweight not delivered.
Photo: the Met, CC0, https://images.metmuseum.org/CRDImages/es/original/DP-35997-001.jpg

## Round two result
| | standard | lightweight |
|---|---|---|
| Castable | yes, no failing check | no: the hollowed back overlaps itself (0.59 mm3 at 2.13, -12.78, 0.85) |
| Cast / polished, 18k yellow | 18.024 g / 17.618 g (melt 36.0-39.7 g) | - |
| Enamel (estimate) | 0.18-0.27 g | - |

- Readers (Sonnet, three fresh): no element WRONG, MISSING or EXTRA. WEAK in all three: plumage (larger, more even leaves than the
  photo's chips), top scroll mount (flat). Named by some: smooth legs, head, perch stripes too broad.
- Pearls about 3.36 g (density a guess). No cut stone shows: none set.
- Builder 272 s; sign-off of both versions about 37 min, pictures 5 min.

## Round one, for comparison
| | first (min 26) | second (min 58) | third (min 75, not read) |
|---|---|---|---|
| Castable | no | no | no |
| Failing checks | detail, overlap, pearl holders, wall, wire | walls 0.10-0.11, buried enamel cells | detail turn 7.3 deg (bar 5), one wire 0.12 |
| Cast weight, 18k yellow | 16.429 g | 17.578 g | 17.934 g (polished 17.530, melt 35.9-39.5) |
| Enamel (estimate) | 0.13-0.18 g | 0.18-0.26 g | 0.12-0.18 g |
| Readers "same piece" | 0 of 3 | 0 of 3 | not run |
| Main elements WRONG | head and beak; neck or mount plumage | plumage (3 of 3), tail (3 of 3) | - |

- Pearls: about 3.36 g (4 pearls, 1244.6 mm3 x 2.7 g/cm3; the density is a guess).
- Lightweight version: none. The builder makes it only after the standard passes.
- Stone plan: empty. The photo shows no cut stone, so no zirconia is set.
- Machines: every table answer is in sign_off.json; both casting methods fail on the 0.12 mm wire.
- Builder: 107 s, about 4 GB resident (seen mid-run, not a measured peak). Sign-off: 480-600 s.

## Modules
| File | What it makes |
|---|---|
| frame.py | the one frame, the camera, `Parts` |
| body.py | gold mount, collar, the two big pearls, eyes, chain rings |
| feathers.py | enamel cells read off the photo by colour |
| hanging.py | top cartouche, chains, links, small pearl |
| perch.py | perch, legs, feet, tail, bottom drop |
| build.py | puts them together (`build(photo) -> Piece`) |

## Run
    python agent/pieces/rehearsal_r2/build.py <photo> <out>      # repo root; render/setup.sh once, for the pictures

## Decided (hidden or not readable on one front view)
- All depths (body, pearls, cartouche, perch, tail), the hind toes, the back of the cartouche (repeats the front).
- Back of the mount over the pearl: rows of leaf enamel cells like the collar.
- No cut stone in the photo, so no zirconia is set.
- Chains, jump rings, figure-eight links and pearl pins are bought or bench-made parts: on the 3DM, not in the STL.
- Castings: bird with perch, top cartouche, two eye cups. Pearls and enamel go in after casting.

## Next
1. Lightweight: `bench.versions.lighter_metal` (lighten open_back) leaves shells overlapping. Either fix that in lighten.py
   with a test, or pass `two_versions(..., lighter=...)` a build with the breast hollowed by hand.
2. Plumage: narrower pointed leaves, denser, mostly green (bench.feathering rows: size and pitch).
3. Top mount: deeper curls, a raised bud, round eyes.
