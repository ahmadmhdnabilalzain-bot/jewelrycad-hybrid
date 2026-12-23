# rehearsal_r5: hinged hollow bangle with four-strand chains and a box clasp (18k yellow, 80 x 70 x 20 mm)

## Results, side by side
Minutes count from the photo on the bench. "First full result" is both weights signed off with three readers.

| | first full result (round 3) | built once more (round 4) |
|---|---|---|
| minute | 112 (6 of them lost to a container restart) | 157 |
| what changed | | collars built with the new `bench.wrapped_leaf`, rounder flowers |
| standard, 18k yellow | castable, 71.129 g | castable, 71.57 g |
| light | castable, 59.982 g | castable, 60.427 g (48 masses need a feeder, 5 severe; 663 debris fragments dropped) |
| size, mm (ordered 80 x 70 x 20) | 80.0 x 71.3 x 17.2 | 80.0 x 71.1 x 17.0 |
| flow, standard | 36 masses need a feeder, 0 severe | 40, 0 severe |
| readers | 0 of 3 | 0 of 3 |
| main elements WRONG | carved collars (3 of 3) | carved collars (3 of 3), chain tassels (1 of 3) |
| minor WRONG | joint flowers (2 of 3) | leaf motifs (1 of 3) |

**It is not the piece in the photo yet.** The collars are deep chased foliage with sharp leaves and ridges; four
constructions of mine (cups with wire leaves, overlapping blades, broad petals, narrow veined leaves) all read as smooth
lumps. The depth is 3 mm under the museum's 20 mm: decided by the photo's proportions, not measured.

Stone plan: cubic zirconia cabochons, set after casting: 1 of 3.0 mm (right arm), 3 of 4.1 x 3.3 mm (clasp).
Machines (standard, round 4): prints on dws_029mkiii_hr, solidscape_s300, mjp_2500w, flashforge_wj530; resin casting
yes, wax casting no; all ten listed casters yes. The full table is `sign_off.json`, `machines`.

`sign_off.json` here is round 4's standard weight, from these sources.

## Next
1. The collars. Do not try a fifth invented shape: trace the leaves of one collar on the photo and lay them with
   `bench.wrapped_leaf` (or sculpt one block, `agent/skills/sculpting.md`), and compare that one block large before the rest.
2. Ask for the brief first (METHOD 1b), which this job never did.
3. Chains: the readers want thicker, denser rolo links (`chains.py`: WIRE, LINK_OD, PITCH; END_OD must clear the rail).
4. Cut the photo out: `uv run python engine/bench/cutout.py <photo> <cut.png> --coloured`; build and sign:
   `PYTHONPATH=engine uv run python agent/pieces/rehearsal_r5/build.py <cut.png> <out> standard|light [pictures]`, one at
   a time (two sign-offs side by side ran out of memory on 15 GB).

## What was read
Crown arc and two arms, hollow; six lotus collars with rope rings; two hinges with flower-head pins; per side a cross bar
and four strands of rolo chain; a box clasp with three red cabochons; red domes along the outer edge.

## Decided, not seen
- The back face mirrors the front. The tube is open towards the wrist (hollowed from inside; castable, drains, lighter).
- Outer-face cabochon: one 3.0 mm on the right arm (the photo shows red edge-on on that side only); the arch edge carries a grain line.
- Delivered as photographed: clasp open. Chains, end bars and hinge pins are bought; castings are five.
