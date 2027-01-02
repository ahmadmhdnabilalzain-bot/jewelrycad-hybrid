# Next: granulated armlet met451447 (written 2027-01-02, 00:50 UTC)

**What stands. NOT SIGNED in this form (WIP).** sign_off.json, sheet.jpg, whole.jpg, closure.jpg and NOTES.md item 2 still show the form of 653c786a (310.12 and 295.84 g). The form in build.py is new: back joint, leaf, granule fields and a clicking front pin as the lead and judge-5 asked (the lead on its crops at 84962814: very good).
- About 316.5 g and 302.1 g. Left 197.3 / 186.7, right 111.1 / 107.2, front pin 6.1, rear pin 2.0.
- Measured on the built castings, both weights: opens 47 degrees, mouth 47.5 mm, both pins hold and come out only when turned.
- The four LIGHT castings pass every casting check, left half 14 to 15 of 16 feeders. So do the four STANDARD ones in their last form, read from the stopped signing: no check fails, left 12 to 13 and right 13 feeders of 16.
- The signing ended without a signature: read the last part of this page FIRST.

**Open**
0. The two causes at the end of this page, then sign.
1. When signed: take printers and weights from sign_off.json into NOTES.md items 2 and 13 (the word PRINTERS stands for them).
2. Pictures from the signed file: `python agent/pieces/met451447/pictures.py DT485.jpg "<the joined standard .stl>" out/`, then closure.jpg (front pin, back joint) and sheet.jpg new, 3200 px at most.
3. Look at the written files: one body each, pins pass. `opens.py` does it on the built castings.
4. Two judges. No reader has graded this form.
5. making.yaml is read by no tool yet (see the kada).
6. Accepted: an edge of 0.04 mm2 at (27.44, -7.21, 37.04) in the right half, a wire touching a sheet's corner.

**Commands.** Sign: `setsid bash handover/night/piece-3-tools/sign_any.sh met451447=DT485.jpg` (its log goes to /tmp/met/w: make that folder and /tmp/met/arm first) or `python tools/sign_record.py sign met451447=DT485.jpg`. ALONE on 16 GB, 11 GB, 78 and 85 minutes. Before it, every casting: `python agent/pieces/met451447/build.py _castings <file>.npz light` (8 minutes), then `armlet_castings.py l` (30 minutes; path inside). `opens.py [light]` 3 minutes.

**Traps.** `simplify` on the built front pin turns its roundings too coarse: it is left out there. Hollows that only touch leave a skin of no thickness that the flow check reads as solid: let them overlap by 0.05. Any cut near the hinge bites its 0.7 wall: see `BLUNT_FROM`.

**Result of the signing (ended 2027-01-02, 04:20 UTC): NOT SIGNED.** Four tries killed for memory, the last three alone; the fifth stopped by hand, it could only repeat them. sign_off.json stays the old form's. Two causes, and memory is the smaller one:
1. **It would fail with any memory.** The whole piece's quality says escalate: "one part needs 28 hot-spot feeders" (limit 16; the old form read 14). Each half alone reads 13. In the closed position the front pin stands 0.043 mm from the left half at (-0.93, -19.04, 41.46) and 0.10 from the right; halves 0.20 apart at (49.0, -2.2, -7.1). The flow check takes what is that close as one body and adds both halves up. Mend: give the front pin's clicking end air where it rests (it binds as cast, too), the halves 0.3 at the back joint, and run `opens.py` again: the click must stay. Question to the lead: declared castings are judged each, yet `checklist.sign_off` still holds the joined piece to the flow limit (`qual`, after `own_files`).
2. **Memory: killed at 13.65 GB.** Try 2 died while the files were being written (after the castings, before `files` was kept), tries 3 and 4 in `built_differs` in engine/bench/checklist.py, just after the quality check. Built mesh and written file differ, so it analyses the built mesh again while the first field (1.8 GB) is still held; that field has no reader left there, so `del field` can stand one line higher. Not tried; I do not know that 1.8 GB is enough. What differs is not read out either: if they did not differ, the step would fall away.
Also: every try gave the same code another mesh (four names for casting0), so finished checks are never found again and a fresh checkout would not make the signed file. Written file: four bodies, as it should be.
Time of a try to that step: 80 to 89 minutes.
