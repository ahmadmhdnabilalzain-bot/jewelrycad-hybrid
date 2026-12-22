# rehearsal_r2: a parrot pendant, 73 mm, 18k yellow

Status (22 Dec 2026, clock started 20:04:48 UTC): **not castable yet** (two checks fail), readers 0 of 3.
Photo: the Met, CC0, https://images.metmuseum.org/CRDImages/es/original/DP-35997-001.jpg

## Results side by side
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
1. Wire 0.12 mm at (7.33, -1.01, 1.26): the collar's right edge after feathering. Name a spare spot or carry the edge.
2. Detail turn at (-0.97, -20.89, -2.24): back of the tail. Find which surface is faceted there.
3. Plumage reads as dots: leaves longer than twice the row pitch, nearly touching side by side, turned along the body.
4. The tail's front is blank: `feathers.below(1655, -0.6)` in build.py spares it. Spare the perch and feet only.
5. Then: sign-off, lightweight, three fresh readers on `<out>/card.txt`.
