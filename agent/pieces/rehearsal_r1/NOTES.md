# rehearsal_r1: swivel signet ring

One order photo, US 8, 18k yellow gold. **Not castable by the checklist, and the judge rule is not met (1 of 3).**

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
| standard | 92.01 g | 38.33 x 13.40 x 36.56 | 350 s, 3.4 GB peak |
| lightweight | 44.23 g | 38.33 x 13.40 x 36.56 | 350 s, 4.5 GB peak |

The builder alone takes about 60 to 70 s (both sign-offs running side by side). Full records: `sign_off.json` and
`sign_off_lightweight.json`.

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

Rounds 1 to 4 and round 5 used different reader models, so round 5 is not strictly comparable.

## Known faults, in order

1. Scarab: reads as a peanut shape; its legs are loose dashes, not joined to the body.
2. Crocodile: saw-tooth tail, beak-like snout, stub legs, straight cuts instead of modelled scales.
3. Discs read as domes on the matt views; knobs are longer and more faceted than the photo's.
4. Wire wrap is more regular than hand-wound wire; a small bump on the inner edge of the foot.

## Checklist failures (not loosened)

- `band.closed` (and `band.width` on the light one): the ring checks assume a round hole with band all round. A swivel
  ring's opening is oval and closed by the bezel. This needs a checker for swivel rings, not a change to this piece.
- `detail` (edge p95 just over 0.1 mm, turn p95 over 5 degrees): a real fault. Measured casting by casting, the shank is
  the coarse one (edge p95 0.14 mm, turn p95 19 to 21 degrees); the bezel's edges are fine (0.05 mm).
- Printers: DWS XFAB, Solidscape S300, MJP 2500W and FlashForge WJ530 accept both versions. The Asiga, Formlabs and
  B9 profiles refuse them for a 0.04 mm detail (most also for a gap under 0.1 mm).

## Next

1. Tessellate the shank finer (`_tube` rows and `around`, the wire wrap and knobs first), then sign off again.
2. Find the sub-0.1 mm gap near (9.9, -0.8, -5.7): it sits in the right arm's wire wrap.
3. Scarab, then crocodile, drawn again from a larger crop; then a new judge round.
4. Missing tools this piece showed: a swivel joint in `engine/joints`, sign-off for non-round and swivel shanks, a
   camera fit for a face-on ring photo with a background.
