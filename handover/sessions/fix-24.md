# fix-24 (branch claude/fix-24-general-body), stopped by the lead's hard stop, 2026-12-23

## State
- Last finished hash before the merge: `8204363a` (+ `be8765fe`, pictures only). Green at `4d4d89ca`:
  test_jeweller_handover, test_handed_over, test_jeweller, test_contract, test_saved_work, test_pieces,
  test_render_step, test_detail_reading; bench/test_several_cameras at the griffin commit.
- Merge of `f58dbb43`: `3d5ef064`, "WIP, not for merging".

## On the merge tree (3d5ef064)
Green: test_jeweller_handover (run by itself after the sizes fixture), test_handed_over (923 s), test_contract,
bench/test_general (281 s), bench/test_fit_photo (84 s), bench/test_several_cameras.
Red: test_agent_shapes, last line `KeyError: 'order'` (handed_over.signed_off_files). Same on untouched f58dbb43.
Not finished: test_jeweller (11 of 42 ok when cut, none failed).
Not run on the merge: bench/test_clay, bench/test_camera, bench/test_brief_page, the other engine suites, ruff
(only the first three conflicted files and contract/handed_over were linted; no new finding there).

## The 9 conflicts
- bench/general.py, bench/test_general.py, agent/skills/general_body.md, METHOD.md general-body row, brief_map.yaml
  hunk: the base's (its history: "06's bench.general stands"). My bench.general CLI is gone with it.
- bench/fit_photo.py: the base's measurement comments; limits still come from camera.py; marks/miss/points kept.
- jeweller/likeness.py: mine kept, `_beyond` dropped (the base has fit_photo.beyond).
- jeweller/handover.py: both sides; the lighter build gets the unproven lines before versions.lightweight.
- test_jeweller_handover.py: both; my helpers now write sizes.yaml (fixture only, no assertion changed).

## Alpha glow (correction of what I reported)
168 and 180 are transparent PNGs. The cut-out never ran on them. The soft floor glow is in their alpha (129 to 249)
and `bench.camera.photo_mask` takes everything over 128, so a true build reads "differs" (.0198, .0240) and is held.
Not mended. Idea, not run: drop pixels under alpha 250 lying more than about 5 px from solid ones, unless solid
metal encloses them (a translucent stone); where a stretch cannot be told, do not count it.

## Blind readings, 02 (`d23ddce2`) against the truth. Width and thickness are compared at the back of the band.
| | finger to sight, true / read | stone true / read | width true / read (range) | thickness true / read (range) |
|---|---|---|---|---|
| p1 | 52.2 / 52 | 4.30 / 3.81 (-11%, outside ±8%) | 1.67 / 1.32 (-21%, outside) | 1.69 / 1.93 (+14%, inside) |
| p2 | 45.4 / 46 | none / none | 2.52 / 2.38 (-6%, inside) | 1.59 / 1.53 (-4%, inside) |
| p3 | 36.7 / 37 | 6.30 / 6.47 (+3%, inside) | 2.22 / 2.12 (-5%, inside) | 1.25 / 1.27 (+2%, inside) |
| p4 | 43.1 / 43 | 5.10 / 4.22 (-17%, outside) | 5.18 / 4.56 (-12%, outside) | 1.26 / 1.45 (+15%, inside) |
| p5 | 34.7 / 35 | none / none | 4.25 / 3.22 (-24%, inside) | 1.40 / 1.54 (+10%, outside) |

Inside the printed range: stone 1 of 3, width 3 of 5, thickness 4 of 5. Angle off by 0.6 degrees at most.
p1 has 3 claws.

## Next steps
1. Finish engine/test_jeweller.py on 3d5ef064, then bench/test_clay.py, test_camera.py, test_brief_page.py.
2. engine/bench/camera.py `photo_mask`: the alpha glow, with a failing test first.
3. Intake call "can this photo's camera be proven, which view is missing" for session 30: not started.
4. An open camera line should start a second camera search, not only hold: engine/contract.py, not started.
5. Floor: 2 clean full-size photos (engine/jeweller/likeness.py `GAP_OPEN`); widen it.
6. engine/handed_over.py `signed_off_files`: KeyError 'order' on the base.
