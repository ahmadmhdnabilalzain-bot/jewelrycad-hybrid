# rehearsal_r3: where it stands (2 January 2027, 01:20 UTC, branch claude/night-piece-8)
**WIP: both of the lead's touches are in the drawing, the gate is green, NOT SIGNED.** `sign_off.json` is an older shape.

## The lead's two touches
1. Outline at the lower right: pulled in. `SLIM`, `SLIM_TO`, `slim()` take 0.54 mm off the far flank of the hoop, `BULB_HALF` is slimmer. Overlap with the
   photo 0.916 to 0.935 (left earring) and 0.897 to 0.905 (right), `o2.py`. Not seen by the lead. Still a little full along the lower edge.
2. Second groove in the rope: left out. A rib is 0.44 wide: a groove of 0.4 leaves 0.02 a side, one of 0.2 leaves lips of 0.12.
The sheet's words on the grains (a cast texture, 0.15 to 0.21 proud, soft brush only) are in `build()`, `grains`. That a felt wheel wears them
flat is bench sense, no source was looked up.

## Proven on this drawing
- 12.156 g standard, 10.816 g light the pair (1.340 g, 11.0 % less). Closed, one body an earring, no bare edge, no fin, no wall under 0.25 in both (`r3a.py`).
- Hang (`worn.py`): in a 4 mm lobe 7.3 degrees down standard, 8.2 light (limit 10). Loose on the post it fails: 12.3 and 13.1 down, 8.8 and 8.2 to
  the side. The order's words (7 and 12, 8 and 13, some 10 to the side) still fit.
- Gate (`gate3.py`): detail check passes, printers 9 of 10 in both (Form 3 refuses: a V of 0.14 between two grains), no loss seen in the light one.
## Not proven
- No sign-off, no judge, not tried on an ear. Lobes of 3, 5 and 6 mm were run on the shape before only.

## Judge-7's six points (last seen c50be73d, both weights "luxury no") and the state now. Mended in the drawing, no judge has looked again
1. "Grain field: close the bare ground, at least two sizes, biggest about 0.35 mm (now 0.35 to 0.5)." MENDED: three sizes, 0.35, 0.30, 0.25 (`GRANULE_D`).
2. "Cap hollow: flare from the ring into the tube, ridge at upper right (now a flat-walled dish with a step)." MENDED: one funnel, `RIDGE`, `ridge()`.
3. "Inner ball rows: wider, lower, nearly touching; round off the ridge between." MENDED: `DOME_WIDE`, `DOME_RISE`, `EDGE`.
4. "Rope rim: fatter, uneven ribs about 0.45 apart (now 0.33)." MENDED: 46 ribs, 0.44 apart (`TEETH`, `TOOTH`, `TOOTH_UNEVEN`).
5. "LIGHT hole: clean edge, lips at least 0.8 (was 0.38), clear of the bead; close it or finish it." MENDED: 0.90 (`VENT_LIP`), measured on the shape
   before the outline moved; measure again.
6. "About 100 tiny tunnels under the grains: sink the grains (only 3 of 10 printers took it)." MENDED: sunk 0.4 with a neck (`grain`); 9 of 10 printers.
"Sheet: post angle in clear words; lean 11 degrees, 23 on a thick lobe; each hoop turns about 10 degrees because its weight lies 1.5 beside the post."
Post angle: in the order text (31, not 90). Lean: the 11 and 23 were older shapes, the order has the new figures. The reason of the turn is not said yet.

## Next step, in order (from the root, after `bash handover/night/piece-8/setup.sh`)
1. Only if the drawing changes: `.venv/bin/python /tmp/piece8/gate3.py` (6 to 15 minutes, 6 GB, alone).
2. Close-up for the lead: `.venv/bin/python /tmp/piece8/hp.py out.png 0 270 400 425 520 .05` (photo, clay, raking light; 2 minutes).
3. Lip of the way out again, light version. Hang: `cd engine; PYTHONPATH=$PWD ../.venv/bin/python -P ../agent/pieces/rehearsal_r3/worn.py` (4 minutes).
4. Sign from a fresh checkout without kept files: `cd tools; PYTHONPATH=../engine ../.venv/bin/python sign_record.py sign rehearsal_r3=/tmp/piece8/photos/r3.jpg`
   after removing an old `data/proof/signed/rehearsal_r3`. Time not known for this shape; earlier 10 to 12 minutes a weight.
5. `change.jpg` (the photo is CC0), the weights in `NOTES.md` round 6 point 7 and the scoreboard, `handover/night/piece-8.md`.

## Traps
- The two earrings of the photo are two views of one shape: check any outline change in both (`o2.py TAG .06` rebuilds and draws both).
- The marks of `FRONT`, `CREST`, `NECK` are laid on the skin along the camera's sight: move the hoop and the domes move with it.
- `hp.py` and `o2.py` write the coarse body to /tmp/piece8/h0.ply; without a step they draw the last one kept there.
