# piece-7: today's Turkish and Gulf gold (21k, 22k)

State, 31 December, 23:30 UTC: **one piece built, Met 453205 (seal, 22k); trial sign-off only. Waiting for the lead's look, then signed. A reader of Arabic still has to approve it.**

| | Standard | Light |
|---|---|---|
| Weight, 22k | 27.9 g | 23.7 g, open pocket in the stem's back |
| Trial sign-off | castable | castable, nothing missing in any judged view |
| Writing against the photo | 0 faults in 58 separate marks (39 no larger than a dot) | same cuts |

Look at: `agent/pieces/met453205/sheet.jpg` (photo, build, matt, flipped for the reader). Places nobody can be sure of: its NOTES.md.
Copy for study: not for sale, not to be worn, not for advertising; sacred names. Original is silver.

Told by the trial, not failing: ridges of gold 0.46 to 0.49 mm on the face, as the photo has them; one spot of 0.04 mm2 read as paper-thin (the depth map shows
no thin gold where I looked, so probably a fold in the mesh: not proven); relief 0.23 mm against 0.30 of the designers (it is engraving); 4 of 10 printers refuse the finest cuts.

## New tool
`bench.traced`, test `engine/bench/test_traced.py`: a copied inscription against its photo, read off the finished metal. Goes red on a lost dot,
a joined gap, an extra stroke, a broken stroke, a filled eye, a turned copy; tried on this seal too. It cannot judge a wrong reading of the photo
itself (wax, dust): those places are listed for a person.

## Second piece: none yet
About 5,000 Met records searched: no open, sharp photo of cast gold from Turkey or the Gulf. Ring 881758 original is 285 x 244 px; fish pendants
881760 to 881763 777 x 374 px for the set; 452961 and 453252 are not public domain. Commons and V&A pages are blocked here and were not gone round.
Needed: Commons opened, or one photo from the founder.

## What the pool and the engine lacked
1. A check of traced writing (now built). Next: it reads dark cuts only, not raised letters on a photo.
2. `bench.know "talismanic seal"`: not in the pool (usual layout, which names belong, how deep such seals were cut).
3. No kind for a hand seal: it is ordered as a pendant, so the stem's back counts as unseen. No vocabulary for seal plate, stem, drilled ball.
4. A brief cannot say a relief is below the face: it refuses a negative figure.
5. A light version thinner in a visible place is only refused at the sign-off, after ten minutes; `shown_loss.find` alone says it in one.
6. `ring.cluster` has no shank row, and nothing for a small pointed finial.

## Traps
- The Met's `v1/search` is closed (410); use `v1.1/search`. Its `web-large` can be an enlargement: read the size of `original`.
- A cut that starts exactly on a face leaves slivers and fails the mesh check: start it a hair above.
