# piece-7: today's Turkish and Gulf gold (21k, 22k)

State, 2 January, 01:45 UTC: **both pieces signed in both weights, castable. The seal Met 453205 (22k) is not finished until a person who reads Arabic has approved the writing (`reader.jpg`, 16 numbers); four places are redrawn since its signing (see its NOTES) and wait for one more signing after the reader. The earring Met 451068 (21k) is signed again with what the third judge asked for.** **Start at `NEXT.md` in each piece's folder; the earring's rebuild for judges 3, 5 and 7 is half done in `wip/`, unsigned.**

| Seal | Standard | Light |
|---|---|---|
| Weight, 22k | 28.7 g | 27.7 g, 3.3 % less, arched panel in the stem's unseen flat |
| Sign-off, round 3 | castable, nothing failing | castable, nothing failing |
| Machines | 6 of 10 printers, 10 of 10 casting machines | the same |

Look at, in `agent/pieces/met453205/`: `side.jpg` (both museum cameras), `mended.jpg` (what the last judges named), `edges.jpg` (the eight places before), `sheet.jpg`. The waist is 2.0 mm, not 1.25: soft gold would bend.
Copy for study: not for sale, not to be worn, not for advertising; sacred names. Original is silver.

## New tools
`bench.graver`, test `test_graver.py`: a traced edge as few clean curves with sharp corners; waves on the finished metal 0.033 -> 0.009 mm (p90).
`bench.traced`, test `engine/bench/test_traced.py`: a copied inscription against its photo, read off the finished metal. Goes red on a lost dot,
a joined gap, an extra stroke, a broken stroke, a filled eye, a turned copy; tried on this seal too. It cannot judge a wrong reading of the photo
itself (wax, dust): those places are listed for a person.

## Second piece: signed in both weights (`agent/pieces/met451068/`)
Met 451068, gold earring of twisted wire, "Saudi Arabia or Oman", 19-20th century, public domain by the Met's API. 70 mm ordered, 21k, a pair, five castings and a drawn hook. 15.1 g an ear with its hook, 14.6 light (0.56 g, 3.7 % less): short wear only, told before paying. 5 of 10 printers (light 4), 10 of 10 casting machines. The four seams between castings fit one way only; the hook's round foot turns in its hole and is set by eye. How it is made, as data: `making.yaml`. The caster confirms that the ball washes out (1.5 mm way out, the rule asks for 2). Look at `form.jpg` and `details.jpg`.
Dropped: 444653 (4000 px, but coral, glass, six links), 881755 to 881765 (pictures under 900 px). Commons and V&A pages are blocked here and were not gone round.

## What the pool and the engine lacked
1. A check of traced writing (now built). Next: it reads dark cuts only, not raised letters on a photo.
2. `bench.know "talismanic seal"`: not in the pool (usual layout, which names belong, how deep such seals were cut).
3. No kind for a hand seal: it is ordered as a pendant, so the stem's back counts as unseen. No vocabulary for seal plate, stem, drilled ball.
4. A brief cannot say a relief is below the face: it refuses a negative figure.
5. A light version thinner in a visible place is only refused at the sign-off, after ten minutes; `shown_loss.find` alone says it in one.
6. Nothing checks a handle or a stem for bending, and no source in the pool gives the yield of 22k. No tool solves a second photo's camera from a flat engraved face.
7. `bench.quick_check` leaves out the wall, blind hole and drain checks, and the light version: twice it passed a shape that the sign-off refused an hour later. The sign-off names only the worst wall, not the next.
8. `ring.cluster` has no shank row, and nothing for a small pointed finial.

## Traps
- A hollow wall offset sideways is too thin on a slope or in a fold (0.28 for 0.68): offset it square to the skin.
- The Met's `v1/search` is closed (410); use `v1.1/search`. Its `web-large` can be an enlargement: read the size of `original`.
- A cut that starts exactly on a face leaves slivers and fails the mesh check: start it a hair above.
- Bending a flat triangulated outline down makes ridges 0.001 mm thick: use an even grid, each cell folded along the cut, and trim it with the outline.
- `bench.ripple` reads ring shanks only; for cut walls use `graver.ripple`.
