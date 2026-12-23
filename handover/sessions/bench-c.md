# bench-c: master library (branch claude/master-c-library), wrapped 2026-12-23

## Branch and hashes
- Last finished: **043fba2a** (safe to merge), plus the sheet shrink commit right after eb9ecd73 and this page
  (pictures and text only). Contains: agent/LIBRARY.md and engine/bench/part_library (13 parts), rg230 and rg193
  builds, facets.even + the wire-skin evening (03e9e641, d6ab7668 cherry-picked from master-b-sculpting-surface,
  with that branch's engine/bench/facets.py; rest of that branch NOT merged, it waits on a camera.py mend).
- WIP, not for merging: **b5ab02fb** (rg230 head rework, sign-off red). It is in the branch history BELOW the last
  commits: to merge only finished work, take 043fba2a, or revert b5ab02fb on top.

Library parts (engine/bench/part_library/<name>.py, last commit of the file; test_<name>.py):
border ce90a1c0, cells e219f034, chart ce90a1c0 (no own test), filigree ffdd6855, gallery 1113ca23,
granules 378a3fb5, halo 514f772d, lace_dome 1363a19a, region a509f039, rope ce90a1c0, shank 1dc6b51d,
show e7df30b2 (no own test), star_rosette 2f562170, woven 514f772d.
Marked DRAFT in agent/LIBRARY.md (not for a finished piece): lattice shank, lace dome, border.rope, rosette.

## Tests
- 043fba2a: engine/test_bench.py green (28), engine/bench/test_locks.py green.
- 19649e73: part_library shank, rope, lace_dome, star_rosette, border green; engine/test_bench_patterns.py green.
- 13dc7721: engine/test_bench_brief.py green.
- At the end: tools/test_image_sources.py, the three cases it printed ok.
- Not run since the last merge: the other part_library tests, full suite, CI.
- rg230 and rg193 sign_off.json were signed before 043fba2a: sign both again.

## Done
- analysis/audit_2026-12-23/library_gaps.md, the library package, LIBRARY.md, brief_map.yaml entries.
- rg230 at 13dc7721: band fitted to the photo, tube walls measured, balls on wire ends, round tube lip, crevices
  closed by bench/crevices.close. Signed castable then (1.18 g).
- rg193 at 3e43e98e: 0.45 mm bars, 0.6 mm open backs under the six outer stones. Signed castable (1.62-1.64 g).
- Best photo-beside-ours pictures: agent/pieces/rg230/sheet.jpg, agent/pieces/rg193/sheet.jpg.

## Wrong or weak
- Neither ring is ready for judges.
- rg230 WIP: tools/sign_record.py sign rg230 ends "castable False ... does not pass the sign-off".
  Faceting finding (turn p95, bar 5.0 deg). Rounded band corner by grid step: 0.04 mm 7.29; 0.025 5.5;
  0.022 5.11; 0.021 5.05; corner 0.21 5.01, 0.22 5.24 (all at band edges; not steady). With an exact sharp band
  unioned over the blended one, step 0.04: signed 27.88 at a curl tip; unsigned measure 14.9 before
  crevices.close, 26.6 after; band 0.02 proud: 32.5 before, 28.7 after. Cause not found (assumed: the two
  nearly coincident surfaces, or the swelled curl ends; not separated).
- rg193: solid plate between the back holes; ragged window edges; 16 patches under 0.5 mm, thinnest 0.21;
  10.1 mm2 of gaps under 0.4 (narrowest 0.13), mostly under the stones; edge wire and tips never measured.
- 0.16 mm walls passed by rule: castability.MIN_PATCH_AREA 0.25 mm2 (0.23 mm2 in all was under 0.18), and
  grade_patch calls a small non-bridge patch a 'tip' = warn. So a small thin spot never fails at any depth.
- Earlier sheets in history (19649e73 to eb9ecd73) hold the shop photo at 2212 px; no licence is recorded
  (tools/kept_photos.tsv, #112). Not rewritten (no force push): the founder's call whether to purge.

## Pending, in order
1. rg230, agent/pieces/rg230/build.py (curves, solid, crisp_band). The lead's four points on 13dc7721, word for word:
   "1. SCROLL ENDS (what a customer sees first). Photo: the wire itself curls in for another half turn, gets
   smaller, and swells into its rounded end: one flowing piece. Ours: a big ball stuck beside the wire, with a small
   hole between ball and wire at the front scroll. Follow the photo's centre line to the very end, wire radius
   growing over the last 1 to 1.5 mm, no separate ball; the pinhole goes. All four scrolls.
   2. LEAF at the right: photo = two or three round wires that run together softly and die into the band. Ours = star
   of sharp ridges with a pointed knot at the top. Same wire as the scrolls, joint blended.
   3. STEM between collet and band: photo has a slim round bar with a rounded shoulder against the collet, thinner
   than the band; ours is a square block as wide as the band.
   4. BAND: photo has a crisp edge between outer and side face; your 0.34 radius makes it soft. What fails in the
   detail gate at 0.15 to 0.2? If it's the grid, the grid is finer there, not the form softer (my rule: never change
   the form to please a check). And 0.95 for 0.75: which limit forces it, with its source? If only our own
   assumption, tell me before you thicken."
   State: 1 built in the WIP (END/SWELL in curves), not yet looked at; 2, 3 not started; 4 crisp_band built, red.
   0.95 was my own margin: the source is castability.THRESHOLDS['shank'] (fail under 0.80, warn under 1.00);
   the WIP builds 0.8. Next step: sign with the crisp_band line removed, to see whether the swelled ends alone
   pass. Done when: signs castable and one photo-over-ours picture of the head shows points 1 to 4.
2. rg193, agent/pieces/rg193/build.py (Metal.head, windows, casting). The lead, word for word:
   "rg193: 0.21 mm walls and 16 thin patches are not a finished state: thinner than anything the designers leave
   away from a seat. Not by adding openings: first find what makes the thin patches (sheet meets rim at a shallow
   angle, so the edge runs out to nothing?), and give sheet and rim one common body with a real step or a rounded
   meeting, min 0.35 there; ragged window edges have the same cause, most likely. Gaps of 0.13 under the stones:
   close them or open them to 0.4. Then the solid plate between the holes. If two tries don't get it clean, build
   that part another way and tell me which."
   From 04, for pave and cluster builders: a wall thinner than the floor under a seat has to be DECLARED by the
   builder; elsewhere it's refused. Keep the claws at 0.53 and note "photo about 0.34, held at the designers'
   measured floor". Done when: no patch under 0.35 away from seats, no gap under 0.4, signed, sheet to the lead.
3. Lattice shank beside a designer design: release training-data-v1, training_originals.zip only (designs with
   photo AND file; training_designer_stl.zip stays closed). Done when: same width, camera, gold, 1000 px+ sheet.
4. engine/bench/part_library/shank.py: warn or refuse above the proven cell size (0.9 mm). Done when: a test is
   red first, then green.
5. Rosette (lead: new piercing and grain from a practice filigree rosette: count openings, wire, grain, pitch
   first; 0 openings against 23 now). Done when: figures reach the designers' and a fresh reader sees no difference.
6. border.rope: send the lead a sheet with 1000 px+ on the rope. Lace dome: detail 0.723 against 0.73, leave it
   unless the rosette's grain closes it.

## Decisions and numbers
- A DRAFT mark goes only when figures reach the designers' AND a fresh reader sees no difference (lead).
- Never change the form to please a check (lead). Render light: the customer preset, not tuned per piece. The
  sheets used bench/look.py room='tent', a preview; the customer preset is engine/render.py STUDIO='matrix'.
- wires.RingBand has no corner option in the WIP (it had one in 13dc7721..043fba2a).

## Traps
- engine/bench/part_library/test_shank.py takes over 10 minutes; a background job dies at 30 minutes unless given
  a longer timeout.
- One sign of rg230 takes about 6 minutes at a 0.021 grid; do not search numbers by signing.
- wires.solid needs facets.even: the wire-skin commit alone does not run.
- A crease over 40 deg is a designed edge to the detail gate; a small rounded corner is measured as coarse curve.

## Lost with this machine
- Render and measuring scripts in the scratchpad (big.py, pair.py, where.py, scan.py, fitband.py, turn.py): each is
  under 40 lines. big.py = bench.look.render(piece.metal, gems(stones), piece.camera, size=2212, room='tent') pasted
  beside the photo; where.py = castability.narrow_gaps / risky_walls with the places printed.
- The two input photos (not in git; the lead's side has them, the sheets show them).
