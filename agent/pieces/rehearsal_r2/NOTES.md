# rehearsal_r2: a parrot pendant, 73 mm, 18k yellow

Status: being built (clock started 20:04:48 UTC).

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
1. Read `<out>/standard/sign_off.json`; fix what fails.
2. Compare `<out>/beside.jpg`; three fresh readers on `<out>/card.txt` (`bench.judging.tally`).
3. Then fix at the root what log.md names (first: coloured enamel mask in bench.photo_cells, with a test).
