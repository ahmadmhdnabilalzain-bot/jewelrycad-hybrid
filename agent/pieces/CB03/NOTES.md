# CB03: hedgehog ring, spiked band, paved face, sapphire eyes, 18k white

A benchmark copy of a named house's ring, kept for judging the engine. Only this note and `sign_off.json` are in git.

1. **Castable, both weights, nothing failing.** Standard 12.42 g, lightweight 12.04 g of 18k white as cast (0.03 g of stones),
   20.8 x 17.3 x 26.3 mm, finger hole 16.55 mm. Resin and wax routes yes, all 10 casters yes, all 10 printers yes. One note: two
   masses want their own feeder.
2. **Judged by the calibrated card (`agent/JUDGE.md`): 3 of 3 "the same piece"**, no main element wrong in any reading. The
   round before it passed 2 of 2. Under the older yes-or-no questions the same two builds got 2 of 3 and 0 of 3: those verdicts
   do not count. Named as weak, for a next round: the smooth patch above and behind the near ear (spikes should run up to it), the
   grains of the face are large beside the stones, the near paw's toes are round and close together, the slot in the far shank reads
   narrow, the far ear reads as a spike.
3. Stones: 24 white (0.8 to 1.1 mm), 2 sapphire eyes 1.15 mm, one 0.85 mm onyx nose; cubic zirconia grade, set after casting.
   One flank of the face was read on the photo (13 white, two on the middle line, one eye); the other flank is its mirror.
4. Start form: the generated form of CB03 (release `bench-complex-v1`), camera fitted to the photo's outline. Kept from it: pose,
   paws, ears, the hollow of the head. Thrown away and built from numbers: every spike of the back (`bench.units`), the
   spiked band (`bench.studded`), the snout, the whole face skin (ironed, then `bench.pave`).
5. Decided, not on the photo: the far flank, the inside of the head, the back of the band under the finger.

What raised the verdict, in order:
- The spikes. A generated form melts them; sharpening does not bring them back. Tips clicked on the photo, exact pyramids.
- The face stones: placed on the photo's own stones (`lay='centres'`), then `grains='round'` so that no bare metal is left.
- One wear of `clay.polish` 0.10 mm: exact pyramids alone read as machine made and prick the finger.
- The band's shape from below: narrower at the finger (`at_finger`), one long hollow inside.
- Pictures in the photo's own light (`look.photo_room`).

Traps met:
- Two stones side by side over the middle line where the photo has one: click it exactly on the middle line. The pair was too
  tight and one stone read as sunk.
- `pave.thicken` under an overhanging jaw makes drips; do without it there.
- Rows of the band half a step off at the join lose one spike (`tip_on_middle`).
- Smoothing after carving melts brow and valleys; polish instead.

Cost: clay 95 s, face 410 s (slits closed 300 s of it), both sign-offs 1,210 s at 5.1 GB on two to four cores.
