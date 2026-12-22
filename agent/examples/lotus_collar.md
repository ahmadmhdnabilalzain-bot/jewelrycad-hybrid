# Lotus collar: a sculpted centre with flexible links, castable

    python agent/examples/lotus_collar.py out/ [--look]      # from the repository's root; about 13 minutes, --look 4

An original design (no photo): a lotus bloom round an 8 mm brilliant, two graduated palmettes of lotus petals on each
side, a bought cable chain and lobster clasp. 18k yellow, 449.6 mm closed (450 ordered). Five castings, five stones.

## How it is built

1. **One petal, used 44 times.** `Petal` is a midrib curve, a width, a cup and a sideways bend. `petal` lofts one closed
   section along the midrib: cupped sheet, raised midrib, one vein each way, round edges. No hulls, no 3D sketch.
2. **Bloom:** three rings of eight petals (outer, middle, inner), tips turning outward. The lower petals are longer and
   all tips lean up a little, so the flower hangs and is not a wheel. 24 stamens are fused to the bezel's wall.
3. **Palmettes:** five petals from one accent stone (3.0 and 2.5 mm). A stem behind the long petal carries the pull.
4. **Joints:** the eyes lie behind the petals. Each long tip reaches over the jump ring to the next stone, so from the
   front no ring leads. `DRAPE` proves every joint turns 25 degrees round the neck and 25 round the body, 12 back.
5. `cad.necklaces` (kind `bib`) adds eyes, rings, chain and clasp, sets the length and proves that nothing comes apart.

## Lessons

- **A narrow tip folds if it is cupped as deep as the belly:** the cup fades with the width (`FLAT_BELOW`).
- **Petals on one small root pierce each other:** narrow roots, and each layer's foot at its own height.
- **The skin is judged by its longest facet edge.** 144 steps round the root ring failed the detail
  gate, not the petals.
- **Bezel lips are thicker than the bench rule** (0.42 and 0.36 for 0.30 and 0.25), so that wax-jet patterns fill. The
  setter needs a hammer or a file before burnishing.

## Sign-off (18k, cubic zirconia, set after casting)

| | Standard | Lightweight |
|---|---|---|
| Castable | yes, no failing check | not delivered: `lighten` finds no safe metal to take out |
| Gold as cast | 36.3 g (stones 0.73 g) | - |

The petals are already 0.52 to 0.68 mm sheets with an open back. Less gold means thinner petals: another design.
Note from the caster's check: six masses need their own feeder, none severe.

- **Prints on:** DWS XFAB, Solidscape S300, ProJet MJP 2500W, Flashforge WJ530. **Casts on:** all ten casting machines.
- **Not on:** Asiga PRO 4K and MAX 2, Formlabs Form 3 and 4, B9 Core XL. Where two petals part, the slot starts at
  0.05 mm, under two of their pixels. The Asiga MAX X27 fails on size only: the whole tray does not fit its plate.

## What still falls short

- Petal roots meet in crisp creases without a fillet. Polish does not reach the deepest ones, and they close the wedges
  that the resin printers refuse. This is the first thing to improve.
- Each ring repeats one petal. A hand-carved lotus would vary every petal and fold an edge or two.
- The sections are flat at the back; a fitted collar would curve them to the collarbone. The bloom's weight sits in
  front of its joints, so a wax or silver model must show that it does not tip forward.
