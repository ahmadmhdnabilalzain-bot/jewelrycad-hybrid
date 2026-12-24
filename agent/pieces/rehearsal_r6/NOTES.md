# rehearsal_r6: plume-spray pendant with six pear drops

Order: 18k white gold, cubic zirconia, 6.4 x 3.8 cm, worn on a chain, standard and lightweight. One photo.

## What it is
Bail (paved trumpet face, two scroll stones, loop), a bezel stone, two rolled ribbons with a stone each, a pear
centre stone in a halo, a fan of paved leaves and six pear drops on jump rings.

## Modules
| File | What is in it |
|---|---|
| `trace.py` | every number read on the photo |
| `solids.py` | plates, rims, ribbons, bars, rings |
| `stones.py` | stone sizes (never closer than the gap), beads, seats |
| `plume.py`, `drops.py` | the main casting and the six drops |
| `dome.py` | one height field: the domed relief and the curled tips |
| `build.py` | the order, the camera, both weights |

`cd engine && python ../agent/pieces/rehearsal_r6/build.py <photo> <out> [quick]`

## Decisions on what the photo does not show (guesses)
- Size: 64 mm tall gives 32 mm wide at the photo's proportions, not the ordered 38 mm. Proportions were kept.
- Back: flat. Lightweight: the same face, the underside lifted 0.55 mm.
- Camera: flat on. Loop: behind the bail, for a 1 mm chain.
- Centre stone: a brilliant pear; the photo shows a rose cut, which the bench does not seat.
- Drops: six separate castings on 0.6 mm wire jump rings, closed and soldered after casting.

## Verdict of three fresh readers: not the same piece (0 of 3)
Read on the build of minute 27, not on the delivered one. Main WRONG: the two top scrolls (3), the leaf fan (3),
stones on the leaves (3), halo (2), centre pear (1). Changes made after it are not re-read.

The coarse look at minute 8 had named the scrolls, leaves, leaf stones, halo and pear. It caught them; the fixes
that followed were too weak and were not shown to a fresh reader again.

## Not done
- Leaves and volutes are still plates and ribbons, not modelled surfaces.
- No second card reading on the final build.
