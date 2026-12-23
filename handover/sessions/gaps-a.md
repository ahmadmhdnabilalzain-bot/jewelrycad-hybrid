# gaps-a: surfaces (session of 2026-12-23)

## Branch and hashes
`claude/gaps-a-surfaces`.
- Last finished hash, safe to merge: the branch head. All code is in `e3718795` (merge of `23814dd1`); the commit
  after it touches only this file and `analysis/gaps_surfaces/README.md`.
- WIP hash: none.
- Contents since `f500ac1a`: `engine/bench/surface.py` (`through`, `between`, `patch`, `flow`), `engine/bench/rail.py`
  (shank drawn freely), `engine/bench/signet.py` (rectangle, octagon, shield, marquise tables; all eight tables are the
  drawn outline), skill pages `network_surface.md`, `free_shank.md`, `surface.md`, `brief_map.yaml` lines, their tests.

## Tests
Run from `engine/` (or the file's own folder with `PYTHONPATH=engine`), `python -P` for `engine/bench`.
- On `e3718795`: `bench/test_surface.py` 33 ok; `bench/test_rail.py` 8 ok; `test_bench_brief.py` 21 ok.
- `test_bench_signet.py` (12 tests, about 22 min): 12 of 12 ok before the merge (the tree of `d6590b9d`); the rerun on `e3718795` was still running when this was written.
- Not run: every other test file, the Blender tests, the app.
- ruff: clean on `surface.py`, `test_surface.py`; `signet.py` and `test_bench_signet.py` keep 7 findings they had before.

## Done
- Inventory against NetworkSrf, Sweep2, Loft, BlendSrf, Patch, FlowAlongSrf, SubD, QuadRemesh, and the trial of
  ocp-gordon 0.2.1 and pyinstantmeshes 1.0.0 (both dropped, numbers in `analysis/gaps_surfaces/README.md`).
- Surface tools with refusals, each proven on formula shapes and on three designer faces (error numbers only).
- Signet tables: 0.18 to 0.55 mm off the drawn outline on oval, round, cushion, hexagon; now within 0.026 mm.

## Wrong or weak
- From one photo a surface is 0.1 to 2.5 mm off (95 % / worst), from the file 0.05 mm. The reading is the gap.
- Shoulder with the measured reading (`fit_ring` + `start.hoop(shoulders=)`, audit-02 `405a5d36`): the matching side
  .12/.28/.36 mm, the mirrored side about 1.6 to 1.9 mm: the fitted band's thickness varies round the ring.
- Wave and ribbon photo rows are still traced by eye; only the shoulder was redone with the measured reading.
- `patch` on a signet shoulder is .14 / .20 mm (95 % / worst), far behind `through`. It takes a face that does not wrap round.
- `flow` was tested for placing only (a relief read off the designer's face and flowed back), not with a drawn design.
- Walls are offset along normals: a face with an edge rounding tighter than the wall is refused.
- Signet meshes are heavy (about 0.5 million faces, a hexagon over 1 million).
- Commit `27ce9bba` and its successors hold in history a few figures about the designer files (a stretch in degrees, a
  body count, a turn grade, a rounding radius). Removed from the file now; history was not rewritten.

## Pending, in order
1. Merge this branch into the tip. Done when the tip's run of the four test files above is green.
2. Mirrored shoulder: `bench/start.py`, `_shouldered` / `fit_ring`'s thickness terms (`shape[4]`, `shape[5]`; audit-02's
   files, not mine). Next step: on a symmetric ring fit with those terms held at 0 and measure both sides again. Done when
   both sides read within 0.4 mm on the signet shoulder.
3. Redo the wave and ribbon photo rows with a measured camera and outline (`flat_camera` for the ribbon). Done when
   the table in the README has a "measured" column for both.
4. `flow` with a drawn repeating design (milgrain, leaf) on a shank, rendered and signed off. Done when castable.
No order of the lead's is left unstarted.

## Decisions and numbers
- `through` refuses rather than smooths: drift past `tol` 0.05 mm (ours, assumption). `between` joints: 0.01 mm, 1 deg,
  5 % curvature (ours).
- `patch` is a least-bending plate solve; a radial-basis fit was 0.22 mm off a saddle and was dropped.
- Signet table corner 0.2 mm by default (`SHARP`): more than a polish takes (`techniques.yaml` polishing_loss).
- Never enlarge a form to pass a check (lead's ruling on `b540fd69`): use a finer mesh.
- A face is never traced by eye where bench has a measured reading (`network_surface.md`).

## Traps
- `test_bench_signet.py` runs past a 10 min command limit: run it in the background.
- A `bench` module from another commit also needs `render/` beside it (`finish.py` imports `library`).
- Trim read-off curves short of the edge rounding (fractions .2 to .8 on the shoulder), or the wall is refused.
- Measuring flowed solids: filter out the sunk underside, or the 95 % reads as the sink depth.
- Point-to-mesh ICP on an 880k-face file is too slow: sample points first.

## Lost with this machine
Only scratch scripts and files that hold marks or sizes of single designs, so none of it goes into git. To make again:
download `training_originals.zip` (release `training-data-v1`; the founder allowed this zip to the session that asked,
ask again), take the curves as sections of the outer face in half planes round the finger (or round the ribbon's axis),
build with `surface.through`, and measure both ways with `trimesh.proximity.closest_point`. For the photo: mark the
ring with `camera.fit_ring`, then `start.hoop` with shoulder marks. The trial's virtual environment is `pip install
pyinstantmeshes==1.0.0 ocp-gordon==0.2.1` outside the repository.
