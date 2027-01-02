# scrollband: where it stands (2 January 2027, 01:20 UTC, branch claude/night-piece-8, drawing of ae7719d0)
**Drawn and tested in both weights, NOT SIGNED.** `data/proof/signed/scrollband` and the old pictures are of the shape before.

## Proven on this drawing
- 9.642 g standard, 9.552 g light (0.090 g, 0.9 % less). Gate (`gate.py`): closed, no bare edge, no razor fin, detail check passes in both;
  printers 6 of 10 (no: Asiga Pro 4K, Form 3, Asiga Max 2, B9 Core XL: a V cut 0.10 wide at half its depth); no loss seen in the light one.
- All 13 tests of `test_parts.py`. No wall under 0.25 mm, cast or set, in both (`wl.py`). No low spot over 0.06 wide on the floor (`low.py`).
- Pegs: cast leaning out 20.5 degrees, pushed upright, 0.15 over the stone at all four, none in the stone.
- The order text (`BENCH`) was reworded after the piece tests; the metal is the same.
## Not proven
- No sign-off, no casters' answer and no stray-rod count (`bench/stray_rods.py`) on this shape. No judge has seen it. Nothing was cast or set.

## Open points
0. **Before signing (the lead, 01:13 UTC).** Heart and floor of ae7719d0 were looked at beside the photo and ACCEPTED, but for the leaf tips: the long leaf at the
   lower left (photo 115, 335) ends in a sharp point in the photo and in a round fist here. "Same for the other long leaves that end free: let them run out to
   a point as narrow as casting allows (0.5 to 0.6 wide), nothing else changed." In `carving.py` it is `WING['leaf']`, its end near (12.2, 1.07); look at
   `hook` and `frond` beside it too. Its end was shortened on 1 January: keep 0.25 to the neighbours and the peg, and `NOTCH` .085.
   After it: `gaps.py` (bridges 0), `low.py both`, `cu.py` (V cuts 0.099 or wider keep six printers), all of `tp.py`, `gate.py`, `wl.py`, then sign.
1. Sapphire: 2.2 mm, DIAMOND CUT, at most 1.34 deep in all (61 %), 0.98 from the edge's middle to the tip. The tip is then 0.10 inside the bore; at
   65 % deep 0.02, at 66 % it reaches the finger. Most sapphires run 60 to 70 % and more. Straight edge over the light hole before a peg is pressed.
   Only deeper ones to be had: a new file with 2.0 mm stones. Never grind the tip or the finger side. In `build.py`: `STONE`, `PEG_ABOVE`, `BENCH`.
   `PEG_ABOVE` .625 is held from both sides: girdle 1.48 px off the photo (limit 1.5), tip 0.1006 (limit 0.1). Small moves turn a test red.
2. Small round sapphires' depth is an open question: last entry of `knowledge/open_questions.yaml`.
3. Six black patches of the photo are taken for reflections on closed metal: ask the customer.
4. `sheet.jpg` and `change.jpg` are old. The photo has no licence: never commit a side-by-side.
5. Still differs: leaf tips rounder, surface smoother than the photo's sparkle, stones darker in our render.

## Next step, in order (from the root, after `bash handover/night/piece-8/setup.sh`; 4 cores)
1. The leaf tips (point 0), then the close-ups again: `.venv/bin/python tools/clay_pair.py scrollband /tmp/piece8/photos/scrollband.input.png out.png 110 215 215 345 --set`
   (heart), `85 345 165 425 --set` (pegs), `1.2 -3.2 11.6 3.2 --flat --set` (unrolled). About 1 minute each.
2. Sign: `rm -rf data/proof/signed/scrollband; cd tools; PYTHONPATH=../engine ../.venv/bin/python sign_record.py sign scrollband=/tmp/piece8/photos/scrollband.input.png`
   (21 minutes the last time, run it alone and in the background).
3. `.venv/bin/python /tmp/piece8/sheet.py scrollband` and `chg.py scrollband`. In `tools/image_sources.tsv` set the sheet's line to "own render or plot",
   then `.venv/bin/python /tmp/piece8/drop.py agent/pieces/scrollband/sheet.jpg`. Look at the sheet: it must carry the sapphire's lines of `BENCH`;
   the script does not write them yet.
4. Two judges; close cards 3, 4 and 5 of a03d5b64 (the lead's words).
5. Scoreboard in `NOTES.md`, `handover/night/piece-8.md`; then `bash /tmp/piece8/tests.sh OUT t:test_image_sources t:test_docs_current t:test_sign_record`.
Tests of the piece: `.venv/bin/python /tmp/piece8/tp.py` (30 minutes), gate: `gate.py` (8 minutes, 6 GB).

## Traps
- Do not edit this piece or a shared engine file while it signs. An old record of the same builder refuses a new signature: delete it first.
- Any change of a peg: run `low.py both`, `set.py`, `net.py`, `hi.py` (1 minute each) before the long tests. A peg that is turned lifts whatever is left
  at its inner foot. Angles on the ring start at `PHOTO_S0`; forgetting it puts a fault 4 mm from where it is.
- Lean under 20 holds less than 0.14. `SETTLE` keeps the gold seen before and after equal (0.01 mm3 a stone); it goes with `LEAN`.
