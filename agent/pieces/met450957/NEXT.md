# Ring met450957: where it stands (2 January 2027)

**WIP, not signed in this state.** sign_off.json, sheet.jpg, judge/A, B, B_light, C and the spec PDFs are of the OLD signed build (25.90 / 24.70 g). Grams in NOTES.md (26.63 / 25.46) are of
the build in between. The newest full build, code of commit 1a003f36: **standard 26.93 g, light 25.74 g (1.19 g, 4.4 % less), 30.27 x 22.33 x 27.36 mm**, no stones.

**Stands**
- The lead approved band, face, hem, mask and outline: do not change them.
- The lead's three last changes are drawn: cap as an egg with two humps and a fold, one small soft mouth, narrow chin; head turned a little.
  Pictures of the full build beside three museum photos: `judge/ring_head.jpg`, `ring_side.jpg`, `ring_old_view.jpg`. **The lead has seen them (2 January)**: whole form,
  openwork over and under, heads, arms and shoulder scrolls are accepted. The other ring_*.jpg and ring_stripes.png are older.

**Own look**
- The cap's humps are there, but weak in the polished render; the photo's stand out more, and its hem is a soft step where ours is a thin line.
- Our chin is a little broader and the face smoother; the photo's face is nicked and worn.
- In the b/w view our mouth and chin are nearer the shield than the photo's.

**Quick check of both weights (2 January, `qc.py`, 9 min each): REFUSED, so the sign-off would refuse it too.**
- Coarse turns in the surface: p95 14.0 degrees standard, 13.7 light; the bar is 5. All in the PLATE, not the new head: most at (6.77, 1.32, 11.56), (-1.17, 0.91, 12.63),
  (1.01, 1.04, 12.63), (2.54, -1.18, 11.57), (-2.48, 6.62, 11.5). Steps 4 to 9 thousandths of a mm deep.
- The last builds read for this (31 December, 1.6 million faces) passed; the plate was rebuilt as one relief on 1 January (66bca8b6) and not read for it since. So not caused by the head.
- Cause NOT proven. First suspect: `SIMPLIFY_MM = .0012` in build.py thins too hard; clay.py's own value is .0002. The file has 2.81 of 3.0 million faces allowed, so finer
  facets must be paid for elsewhere (the punched ground is the likeliest spender). `engine/bench/facets.py <stl>` names the places in half a minute; its docstring lists the causes.
- Otherwise: one body, no nicks refused. Walls under 0.25: 0.10 mm2 on 2 places in both (limit 0.25), 0.15 thick at (+-12.3, 4.78, 0.28). Thinnest bars 0.33 / 0.32, tips 0.34 / 0.37: told, not refused.

**To do, in order**
1. The lead's four points, before the next signing:
   a. the cap's folds deeper, as in the photo half of `judge/ring_head.jpg`; its edge over the brow a real step;
   b. the chin narrower;
   c. arabesque: the right and the lower right field still have wide empty ground where the old view (48.154.10) shows leaves filling it: fuller stems with leaves;
   d. the coarse turns in the plate (above), cause first.
2. Build again; `qc.py` must refuse nothing. After signing: a fresh judge, and judge-5's card (1e0dec04) closed point by point.
3. Merge the newest `claude/eloquent-mccarthy-i5h0l3`.
4. `cut_photo.py sf48-154-10b.jpg cut.png` (museum cloth cut away by colour; photo from photo.yaml's url).
5. `.venv/bin/python -P tools/sign_record.py sign met450957=cut.png`, alone, in the background. The full build alone takes 8 min a weight; the whole was not timed on this build.
6. Sheet, A, B, B_light, C, PDFs, NOTES (grams, walls, hole table), ring pictures again from the signed files; send hash, grams, close-ups.

**Where in the code**: head, cap, mouth in build.py (last change 1a003f36); plate in relief.py and plate_lines.json; cameras of the three other photos: `OTHER_CAMERAS`.

**Commands** (handover/night/piece-5-tools; change the scratch path S in them): build `b2.py met450957 - standard|light`, 8 min each; pictures `r2/side.py <stl> <tag>`, 4 min;
quick check `qc.py met450957 <folder> standard|light <repo>`; fast look at the head only: `cap.py S/r2/pvh.py head .05` (coarse).

**Traps**
- The new merge brought a closer reading of walls (claude/night-casting, d5a290f12): it found thin walls on the owl that the old one had passed. The ring has not been through it in the sign-off.
- The joint behind each head must stay: the band check refused the ring without it.
- The width 30.1 mm is read, not given by the museum; the sheet says so.
