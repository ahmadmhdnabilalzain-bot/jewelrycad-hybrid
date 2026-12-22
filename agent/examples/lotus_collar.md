# Lotus collar: a sculpted centre with flexible links, castable

    python agent/examples/lotus_collar.py out/ [--look]      # from the repository's root; about 12 minutes, --look 4

An original design (no photo): a lotus round an 8 mm brilliant, hung high from one leafy branch that runs from under its
petals to a bought cable chain and lobster clasp. Two flexible sections on each side. 18k yellow, 450.7 mm closed (450
ordered). Five castings, five stones.

## How it is built

1. **One skin for every petal and leaf.** `Petal` is a midrib curve, an outline, a cup, and what gives it life: a sweep,
   a twist, a turned-over edge, an undulation. `petal` lofts one closed section along the midrib and ends in a round
   nose, seen from the front and from the side, so that no tip snags. No hulls, no 3D sketch.
2. **No two alike.** `varied` changes size, width, direction, cup, curl and edge from a fixed seed. The left side is
   drawn from its own seeds, not mirrored.
3. **Bloom:** three rings of petals (9, 7, 7) open outward from a turned cove round the bezel. The cove closes the
   flower's floor, so that light comes back from between the petals and the stone stands above them. Beads of stamens
   lie in threes between the inner petals.
4. **Branch:** leaves in turn on both sides of a stem, each over the root of the next, shrinking by the same share per
   mm from 15 to 7 mm over both sections. The accents (3.0 and 2.5 mm) sit where one or two leaves are left out.
5. **Two finishes:** half of the leaves and the outer petals have engraved side veins (0.055 mm deep, 1.1 mm apart).
   They are to be satined; the smooth ones are polished to a mirror. The pictures show one polish on both.
6. **Joints:** the last leaf of each section, and a leaf from under the flower, reach over the jump ring.
   `cad.necklaces` (kind `bib`) adds eyes, rings, chain and clasp, sets the length and proves that nothing comes apart.

## What the script proves beyond the sign-off

| | Measured | Limit |
|---|---|---|
| Bloom's centre of gravity | 7.95 mm under its joints, 2.42 mm in front of them | |
| Bloom, hanging free, nods forward | 17 deg | `TIPS_FORWARD` 20 |
| A section rolls about the necklace's line before a leaf stops it | 30 to 90 deg | `FLIP` 90 |
| Every joint turns without a clash | 25 deg round the neck and the body, 12 back | `DRAPE` |

The roll is measured about the middle of the ring, without the ring's own play.

## Lessons

- **Round a tip in both views.** A minimum width or a ball at the end makes a bead on every tip.
- **An outline through few points needs a smooth spline.** `PchipInterpolator` gave petals with corners.
- **A leaf that only hides a joint does not stop a flip:** the next section's first pair must spread wide enough to
  strike it. A touch under 0.1 mm3 does not count (`STRIKE`).
- **The first pair under a covering leaf must lie low,** or the joint cannot turn back 12 degrees.
- **The skin is judged by its longest facet edge.** 0.12 mm steps failed the detail gate at 0.122 mm; 0.095 mm steps pass.
- **Bezel lips are thicker than the bench rule** (0.42 and 0.36 for 0.30 and 0.25), so that wax-jet patterns fill. The
  setter needs a hammer or a file before burnishing.

## Sign-off (18k, cubic zirconia, set after casting)

| | Standard | Lightweight |
|---|---|---|
| Castable | yes, no failing check | not delivered: `lighten` finds no safe metal to take out |
| Gold as cast | 34.7 g (stones 0.73 g) | - |

The caster's check notes four masses that need their own feeder, none severe, and one closed bubble under 0.01 mm3.

- **Prints on:** Solidscape S300, ProJet MJP 2500W, Flashforge WJ530 (wax jet). **Casts on:** all ten casting machines.
- **Not on the resin printers:** Asiga PRO 4K, MAX 2 and MAX X27, Formlabs Form 3 and 4, B9 Core XL, DWS DW 029MKIII HR. Where two
  leaves part, the slot starts at 0.02 mm, under two of their pixels.

## What still falls short

- Leaf and petal roots meet in crisp creases without a fillet, and polish does not reach the deepest ones. They also
  close the slots that the resin printers refuse. This is the first thing to improve.
- The stamens and petal roots round the stone are still busy; a hand would clear and burnish that floor.
- The first upper leaf of each section stands a little apart from the line, because it is the flip stop.
- The sections bow in the plane of the necklace but are flat at the back; a fitted collar would also curve to the
  collarbone. Only a silver model on a neck shows how the bloom really hangs.

## What two fresh reviewers said (agent sessions, pictures only): not luxury work yet

Second round, open faults: the leaves repeat and lie flat on a bare stem; the flower sits over the branches instead of
growing from them, and is busy round the stone; the sculpture stops at the branch ends and thin chain takes over; bare
jump rings and a flimsy-looking clasp behind; the heavy flower may tip forward. A next round needs a sculpted base form
(`bench.clay`) with twisting stems, not more petals.
