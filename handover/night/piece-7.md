# piece-7: today's Turkish and Gulf gold (21k, 22k)

State, 1 January, 08:15 UTC: **seal Met 453205 (22k) mended after two judges: handle, ball, light version, eight places in the writing. Trial sign-off clean in both weights; the signed record is still the OLD seal. Waits for the lead's yes, then a reader of Arabic (`reader.jpg`, 10 numbers).**

| | Standard | Light |
|---|---|---|
| Weight, 22k | 28.7 g | 26.5 g, finished recess in the stem's unseen flat |
| Trial sign-off | castable, nothing failing | castable, nothing missing in any judged view |
| Writing against the photo | 0 faults | 0 faults |

Look at, in `agent/pieces/met453205/`: `side.jpg` (both museum cameras), `edges.jpg` (the judges' eight places), `sheet.jpg`. The waist is 2.0 mm, not 1.25: soft gold would bend.
Copy for study: not for sale, not to be worn, not for advertising; sacred names. Original is silver.

## New tools
`bench.graver`, test `test_graver.py`: a traced edge as few clean curves with sharp corners; waves on the finished metal 0.033 -> 0.009 mm (p90).
`bench.traced`, test `engine/bench/test_traced.py`: a copied inscription against its photo, read off the finished metal. Goes red on a lost dot,
a joined gap, an extra stroke, a broken stroke, a filled eye, a turned copy; tried on this seal too. It cannot judge a wrong reading of the photo
itself (wax, dust): those places are listed for a person.

## Second piece: built, trial sign-off clean in both weights, not signed yet (`agent/pieces/met451068/`)
Met 451068, gold earring of twisted wire, "Saudi Arabia or Oman", 19-20th century, public domain by the Met's API. 70 mm ordered, 21k, a pair, five castings and a drawn hook. 14.8 g an ear with its hook, 14.5 light: short wear only, told before paying. Look at `form.jpg` and `details.jpg`. Waits for the lead's word on the picture.
Dropped: 444653 (4000 px, but coral, glass, six links), 881755 to 881765 (pictures under 900 px). Commons and V&A pages are blocked here and were not gone round.

## What the pool and the engine lacked
1. A check of traced writing (now built). Next: it reads dark cuts only, not raised letters on a photo.
2. `bench.know "talismanic seal"`: not in the pool (usual layout, which names belong, how deep such seals were cut).
3. No kind for a hand seal: it is ordered as a pendant, so the stem's back counts as unseen. No vocabulary for seal plate, stem, drilled ball.
4. A brief cannot say a relief is below the face: it refuses a negative figure.
5. A light version thinner in a visible place is only refused at the sign-off, after ten minutes; `shown_loss.find` alone says it in one.
6. Nothing checks a handle or a stem for bending, and no source in the pool gives the yield of 22k. No tool solves a second photo's camera from a flat engraved face.
7. `ring.cluster` has no shank row, and nothing for a small pointed finial.

## Traps
- A hollow wall offset sideways is too thin on a slope or in a fold (0.28 for 0.68): offset it square to the skin.
- The Met's `v1/search` is closed (410); use `v1.1/search`. Its `web-large` can be an enlargement: read the size of `original`.
- A cut that starts exactly on a face leaves slivers and fails the mesh check: start it a hair above.
- Bending a flat triangulated outline down makes ridges 0.001 mm thick: use an even grid, each cell folded along the cut, and trim it with the outline.
- `bench.ripple` reads ring shanks only; for cut walls use `graver.ripple`.
