# CB04: double lion bypass ring

A benchmark copy of a named designer's ring, kept for judging the engine. Only this note and `sign_off.json` are in git;
the builder, traces, meshes and renders are not (public repo, someone else's design).

## Decisions
- **Start form:** the generated form for CB04 in release `gate-meshes` (no new paid call). The camera is solved on its
  silhouette (overlap 0.957 raw, 0.91 after the finger hole was made exact).
- **Scale:** at its own scale the head rose 1.48 x the inner diameter (about 25 mm). Scaled to 0.82 of that: rise about
  1.2 x ID, head about 13 mm, diamonds 1.3-1.9 mm. One photo cannot fix hidden depth; this is a judgement, not a measure.
- **Finger hole:** exact 17.35 mm.
- **Hidden shank:** the form's twisted bypass shank is kept and moved radially out to the exact bore, fading out under the
  heads. Behind the finger nothing in the photo constrains it; it is our invention.
- **Hidden second eye** of the lower lion: not in the photo, so three eyes are set, not four.
- **Weight:** the heads are opened from the finger side down to a 0.95 mm wall (about 1060 mm3 removed).
- **Stones:** cz-grade by order default for the benchmark; eyes as round emerald-colour stones. Set after casting: beads
  are cast with the piece and pushed over by the setter.
- **Plaques:** white rhodium on the two forehead plates (`Piece.plated`); the plates have a raised gold-alloy rim.

## Method
Iron the two plaque fields, unsharp-mask the clay, iron the smooth cheek and brow zones, raise rims round the plaques,
carve cut lines read from the photo (`bench.chase`, with stones, plaques and smooth zones masked out), open the back over
a smoothed distance field, `clay.finish` (0.06 mm grid), pave the plaques (`bench.pave`, clicked centres plus fillers,
grains), set the eyes as domed cabochons in collars, simplify by 0.6 um, `bench.crevices.close(.17)`, thicken one thin
web by 0.08 mm.

## State
Standard version: **castable**, no failing check, 27.4 g cast in 18k, printers and casting machines say yes
(`sign_off.json`). Three fresh blind judges answered "same piece" (3 of 3). The mesh they judged lacks the 0.08 mm
web thickening that the signed mesh has. Worst difference, all three: the upper lion's plaque is narrower than the photo's, with smaller stones.
Lightweight: not delivered. `bench.versions.lightweight` answers "no lighter safe option than
recommended" (40 min on 2.3M faces, nearly all in `lighten.classify_faces`): the heads are already opened to 0.95 mm.

## Traps met
- Cut lines read from the photo run across stones and split an eye into slivers. Mask eyes and plaques first.
- A plaque outline that reaches the silhouette makes `clay.pick`/`trace_line` fail. Lay rings with `chase.on_clay`,
  which splits them where they leave the part.
- V lines cut into the finished solid (`clay.engrave`) failed the facet-turn bar; carved in the clay they pass.
- A 0.08 mm grid facets the relief past the facet-turn bar (16 deg against 5); 0.06 mm passes (3.3 deg).
- Simplifying the finished mesh at 6 um failed the facet-size bar. A raw voxel distance for the hollow failed the
  plain-metal wobble bar.
- A plating prism extruded along the view ray also whitens the shank behind it. Clip it to a slab about the plate.

## Next (2026-12-22 20:10 UTC)
**Tally on the judge card (agent/JUDGE.md): 0 of 3.** The earlier 3 of 3 was on the old yes/no question and no longer counts.
Signed build unchanged: castable, 27.4 g.

**Readers named (main, WRONG):** upper forehead plate (3 of 3): 5-6 small stones in a thin line with bare metal, the photo
has a shield flaring at the top with 8-9 rounds, 2-3 abreast; lower plate (3 of 3): 5 tiny graduated stones in the neck and
4 in the field, the photo has about 3 medium in the neck and 5-6 packed in the lozenge; lower mane (1 of 3): flat, locks not
distinct. Weak: manes' groove depth, shank bark texture.

**Tried, did not work:** new click places with smaller diameters (13 paved, still shrunk to 0.8 mm fillers); plate outlines
grown from their centre, and offset square to their edges by 4 and 7 px (5 upper stones at most). Cause found: at the upper
plate's flared top a clicked stone has 0.08-0.26 mm to the outline where 0.95 is needed, and no metal beside the seat
(`pave._overhang` 0.32 mm): the plate in the clay is too narrow and curved under the stones.

**Running:** widening and flattening both plates in the clay, stones found on the photo with `bench.stones_on_photo` (PR 458).

**Next step:** upper 8-9 stones of 1.1-1.3 mm; lower 3 of 1.5-1.7 mm in the neck and 5-6 of 1.5-1.9 mm in the field; seats
keep `pave.BEHIND_MM`. Then sign off, read with the card, and check faces and mane creases with `bench.face.check`.

**Camera** (844 px photo): focal 164321 px, distance 7867 mm, centre (402.6, 564.8), rows of the rotation
(0.1452, -0.9772, 0.1552), (0.7101, 0.2121, 0.6714), (-0.689, 0.0127, 0.7247).

**21:00 UTC, third card reading (plates rebuilt, 27.5 g, sign-off running): 0 of 3.** Both diamond plates are now only WEAK
(they were WRONG for all three). Main WRONG, all three: manes (smooth masses with short shallow nicks; the photo has raised
pointed locks in tiers with long deep grooves) and, for all three, the band texture (sparse dashes and pits; the photo has
dense continuous lengthwise lines). What fixed the plates: each plate is a smooth floor with a raised rim on a block let
into the clay, so every seat has metal beside and behind it (17 stones, no castability limit lowered).
**Next:** locks and band lines drawn by hand as continuous paths, not read off highlights. Running.

**21:03 UTC:** nothing new judged. Running: CB04 full sign-off of the rebuilt-plate build, then CB23's; the mane and band
re-carving (CB04); the depth-of-field work (its newest edits are not on this branch yet). From the coordinator: record each
card verdict with `bench.judging.record`; done = card pass and a castable lightweight version, or the tool's reason.

**21:05 UTC:** the rebuilt-plate build (third card reading) is signed off: castable, 27.45 g cast, printers and casters
say yes. Verdict recorded in sign_off.json: 0 of 3 (round 3). That sign-off and verdict are of this build, not of the
re-carved one that is still running. Lightweight: not run for this build.

**21:35 UTC:** the mane and band re-carving has a new build in work; not checked or judged yet.

**22:33 UTC:** the mane and band re-carving is on its trial build of about the fourth number and has reached judge pictures;
not yet signed off or read. **Next:** check it against the photo, sign off (standard, then lightweight), three fresh readers.

**23:03 UTC:** a re-carved build (the fourth trial) is written; its last checks are running. Not signed off or read yet.
**Next:** sign off standard and lightweight, three fresh readers, record the verdict.

**23:33 UTC, fourth card reading (manes and band re-carved, 27.64 g): 0 of 3.** Sign-off of this build still running; the
verdict goes into sign_off.json with it. Manes are now only WEAK (gain). Main WRONG: upper forehead diamond plate (3 of 3:
readers count 12-14 small stones where the photo has 8-9 large ones; our beads and grains read as stones), right shoulder of
the band (2 of 3, the third says WEAK: flat notched slabs where the photo has one rounded coil with fine chasing), lower
plate (1 of 3: tiny filler stones). Also named: round collars round the eyes, band lines too regular.
What worked: lock outlines and groove paths drawn by hand as continuous paths, not read off highlights.
**Next (running):** 8 upper stones as large as the plate takes, no fillers, fewer beads; one rounded right shoulder; no eye
collars; broken, irregular chasing.

**00:03 UTC:** fifth build is in its early carving rounds (no pictures yet).
**Next:** check its pictures, sign off standard and lightweight, three fresh readers, record round 5. Stop rule: two rounds
with no gain.

**00:33 UTC:** fifth build restarted its carving after an early change; no pictures yet. Next step unchanged.

**01:03 UTC:** fifth build is in its third carving round; no pictures yet. Next step unchanged.

**01:33 UTC:** both signed builds (CB23, CB04 round 4) pass bench.stone_gap (no failing pair; CB04 closest 0.073 mm).
Fifth build restarted its carving after a change at 01:26; no pictures yet. Check stone_gap on it before signing.

**02:03 UTC:** fifth build finished its second carving round; no pictures yet. Next step unchanged.

**02:33 UTC:** fifth build still carving; no pictures yet.
**Two weights (new owner rule):** after this round's reading, a lighter build of the same design is due (same stone and bead
layout, hidden sides thinned to the 18k floor, the wall an argument of the script). Same for CB23 (45.1 g), by hand,
quick_check before its sign-off.
