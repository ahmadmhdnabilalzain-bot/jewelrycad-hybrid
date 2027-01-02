# Next: granulated armlet met451447 (written 2027-01-02, 00:50 UTC)

**What stands. NOT SIGNED in this form (WIP).** sign_off.json, sheet.jpg, whole.jpg, closure.jpg and NOTES.md item 2 still show the form of 653c786a (310.12 and 295.84 g). The form in build.py is new: back joint, leaf, granule fields and a clicking front pin as the lead and judge-5 asked (the lead on its crops at 84962814: very good).
- About 316.5 g and 302.1 g. Left 197.3 / 186.7, right 111.1 / 107.2, front pin 6.1, rear pin 2.0.
- Measured on the built castings, both weights: opens 47 degrees, mouth 47.5 mm, both pins hold and come out only when turned.
- The four LIGHT castings pass every casting check, left half 14 to 15 of 16 feeders. So do the four STANDARD ones in their last form, read from the stopped signing: no check fails, left 12 to 13 and right 13 feeders of 16.
- The signing runs, started 00:26 UTC (the run of 00:08 was killed for memory, by my pictures beside it). About 2 h 45. Its result is the last line of this page.

**Open**
1. If signed: take printers and weights from sign_off.json into NOTES.md items 2 and 13 (the word PRINTERS stands for them).
2. Pictures from the signed file: `python agent/pieces/met451447/pictures.py DT485.jpg "<the joined standard .stl>" out/`, then closure.jpg (front pin, back joint) and sheet.jpg new, 3200 px at most.
3. Look at the written files: one body each, pins pass. `opens.py` does it on the built castings.
4. Two judges. No reader has graded this form.
5. making.yaml is read by no tool yet (see the kada).
6. Accepted: an edge of 0.04 mm2 at (27.44, -7.21, 37.04) in the right half, a wire touching a sheet's corner.

**Commands.** Sign: `setsid bash handover/night/piece-3-tools/sign_any.sh met451447=DT485.jpg` (its log goes to /tmp/met/w: make that folder and /tmp/met/arm first) or `python tools/sign_record.py sign met451447=DT485.jpg`. ALONE on 16 GB, 11 GB, 78 and 85 minutes. Before it, every casting: `python agent/pieces/met451447/build.py _castings <file>.npz light` (8 minutes), then `armlet_castings.py l` (30 minutes; path inside). `opens.py [light]` 3 minutes.

**Traps.** `simplify` on the built front pin turns its roundings too coarse: it is left out there. Hollows that only touch leave a skin of no thickness that the flow check reads as solid: let them overlap by 0.05. Any cut near the hinge bites its 0.7 wall: see `BLUNT_FROM`.

**Result of the signing:** still running at 02:10 UTC, third try. The second ran alone and was killed for memory at 01:24, about 5 minutes after the last of the four standard castings (all four pass), at 13.7 GB for the one process. The third began from nothing: the same code gave the first casting another mesh, so the finished checks were not found again (`standard.checks/casting0-*` has two names for one code). Two things to settle first: make the build give the same mesh twice (a signature counts only when a fresh checkout makes the same file), and bring down the memory of the step after the castings, or sign on a machine with more than 16 GB.
