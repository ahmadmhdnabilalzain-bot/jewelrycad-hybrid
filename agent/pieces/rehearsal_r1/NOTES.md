# rehearsal_r1: swivel signet ring

One order photo, US 8, 18k yellow gold. **Castable by the checklist in both weights, and judge rule met (3 of 3, round 7, on the signed-off build).**
About 155 minutes from the photo: over the hour.

Photo (CC0, by Shonagon): [ring of Horemheb, Louvre](https://thumb.wikimedia.org/wikipedia/commons/thumb/b/b5/Bague_d%27Horemheb_-_Mus%C3%A9e_du_Louvre_Antiquit%C3%A9s_%C3%A9gyptiennes_N_747_%3B_LP_631.jpg/1280px-Bague_d%27Horemheb_-_Mus%C3%A9e_du_Louvre_Antiquit%C3%A9s_%C3%A9gyptiennes_N_747_%3B_LP_631.jpg),
sha256 `8112d3bb53531dded129cfcab13b3e6e1175ba57a434ce0b531bc8f45fb31203`. It stays out of git.

## What is built

Two castings and two pins, all in `build.py` (one builder, `light=True` for the light version):

- **Bezel**: rounded box. Upper face: the cartouche and its signs, sunk, with a brown patina. Front face: the sunk,
  blackened crocodile in its frame. It is posed turned about its pivot, so both faces show as in the photo.
- **Shank**: stirrup hoop with a swelling crescent foot, a crease, wire wrap on both arms and a knob at each arm top.
- **Pins**: two 1.2 mm 18k pins through the knobs into 1.3 mm bores, soldered in the knob only and filed flush.

## Decisions the photo does not settle

- **Swivel**: the knobs grip the ends of the box and there is no room for the arms to be fixed to it, so it turns.
- **Ring size**: the opening is oval and the bezel closes its top. US 8 is taken as the largest circle that passes
  (18.14 mm, crescent to flat bezel underside). Photo proportions are kept, so the ring is large and heavy.
- **Back and hidden faces**: plain. Nothing is invented there.
- **Stones**: none in the photo, so no stone plan.
- **Lightweight**: bezel hollow from below with 1.3 mm walls and pin bosses; shank a 1.1 mm tube with two drain holes
  in the foot.

## Weights and cost

| version | cast weight, 18k (two castings) | size mm | sign-off |
|---|---|---|---|
| standard | 92.40 g | 38.33 x 13.40 x 36.56 | 410 s, 5.8 GB peak |
| lightweight | 44.61 g | 38.33 x 13.40 x 36.56 | 439 s, 8.8 GB peak |

The builder alone takes about 50 s. Both weights are in `sign_off.json`, written by
`tools/sign_record.py sign rehearsal_r1=PHOTO`.

## First full result and the rebuild after the root fix

| | first full result (minute 21) | frozen shape (minute 60) |
|---|---|---|
| weight, standard / lightweight | 97.1 g / 45.9 g | 92.0 g / 44.2 g |
| readers "same" | 0 of 3 | 1 of 3 |
| `ring.size` | failing (18.25 mm) | passes |
| loose crumb in the lightweight | yes | no |
| `detail`, `band.closed` | failing | failing |

## Rebuild

From the repo root, with the photo saved locally:

```python
import sys; sys.path[:0] = ['engine', 'agent/pieces/rehearsal_r1']
import build
from bench import checklist
pc = build.build('ring.jpg', light=False)
checklist.sign_off(pc.metal, pc.stones, pc.order, 'out', photo_stones=pc.photo_stones,
                   findings=pc.findings, plated=pc.plated, remarks=pc.remarks)
```

Run `bash render/setup.sh` once before any render.

## Judge readings (`bench.judging`, three fresh readers per round)

| round | "same" | main elements graded WRONG | change made after it |
|---|---|---|---|
| 1 (first build) | 0 of 3 | crocodile, scarab | crocodile redrawn, discs dished, knobs and crease |
| 2 | 0 of 3 | scarab | scarab one silhouette, `relief.dished` (root fix) |
| 3 | 0 of 3 | scarab, zigzag | every sign a solid sunk level with patina |
| 4 | 1 of 3 | central sign | hatched wing case, folded head |
| 5 | 1 of 3 | scarab (2 readings), crocodile (1) | none: shape frozen here |
| 6 (rebuild) | 3 of 3 | none | signs traced on the flattened faces (`bench.rectify`) |
| 7 (swivel declared) | **3 of 3** | none | none: the build signed off |

Round 5 used a different reader model from rounds 1 to 4; rounds 6 and 7 used one same model. Round 7 is recorded
in both sign-off files. Its WEAK grades: scarab, crocodile scales, the two discs, the three short strokes, knob ends.

## Known faults

1. Knob ends a little slimmer and more pointed than the photo's.
2. Scarab body texture and crocodile scales are simpler than the photo's; the three short strokes read shallow.
3. Tracing is one person's reading of a photo with about 12 px per mm; all depths are chosen.

## Checklist: passes, with these notes (`sign_off.json`)

The order declares `swivel=True`, so the band is checked as a swivel ring's (`bench.swivel`). No limit was changed.

- Flow: some masses need their own feeder (18 standard, one severe; 4 lightweight). The caster must sprue for it.
- One 0.15 mm gap fuses in casting (the parts in question are meant to be one casting).
- Shank thickness was **not graded**: the thickness check finds no finger hole along a world axis.
- Printers that accept both weights: DWS DW 029MKIII HR, Solidscape S300, MJP 2500W, FlashForge WJ530. The other six refuse a
  gap of 0.04 to 0.05 mm, details of 0.04 mm and, some, a 0.12 mm V cut, all in the wire wrap or at the knobs.
- Not proven: the bezel clearing the band through a full turn is not measured, and nothing has been cast.

## Next

1. Open the fine gaps of the wire wrap (positions in `sign_off.json`) so the pixel printers accept the ring.
2. Feeders for the heavy masses; a finer scale texture on the crocodile and the scarab.
