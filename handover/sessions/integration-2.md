# integration-2 (fix session 28): the second and third tip, agent half

## Branch and hashes
Branch `claude/fix-28-proof-run`.
- **4f853b06**: the agent half, green alone (second tip + 30 0b0913af + 01 bcebefd6).
- **9c5f229e**: 4f853b06 + the lead's tip + audit 12 fb01e295 + audit 03 e79103c8. Green but for ONE test (shards,
  below). Commit subjects still say "WIP, not for merging" for that reason.
- **Left out: 30's b6ee6c88** (#114, no total time): red hour-cut test in `test_handed_over`, no mend. It IS in the
  history but not in the files, so merging it again brings nothing: re-apply `git diff 0b0913af b6ee6c88` by hand.
- Above 9c5f229e: only this file.
- **Merged by the lead as e101715b, with 32 shards: test_ci_shards is green there.** The red named below is settled.

## Tests
`export PYTHONPATH=engine:tools; .venv/bin/python <file>` (plain scripts, run from their folder).
- On 35cbe4ad (the merge): green test_jeweller (all, two halves), test_handed_over, test_handover_fields,
  test_jeweller_handover, test_jeweller_play, test_bench_brief, bench/test_gem_fit, bench/test_sign_off_written,
  test_knowledge_pages, test_agent_shapes, tools/test_knowledge_agrees.
- On 9c5f229e (only tools/image_sources.tsv differs): green tools/test_image_sources, tools/test_findings_fixed.
- **RED tools/test_ci_shards** `test_the_shards_are_balanced`: a shard needs 936 s, limit 900. Mend: 32 shards (31
  still gives 906): `.github/workflows/ci.yml` lines 27 and 29, and `SHARDS` in `tools/test_ci_shards.py`. Not done:
  this session was told never to touch a GitHub workflow. Do not raise the limit.
- Not run: every other test file, and the whole suite (once, on the final tip).

## Merge choices
- `jeweller/handover.py` packed `Piece.words` twice (ours and audit 03's); kept 03's, which checks the values.
- `agent/skills/living_form.md`: the newer page whole; every fact of the other was already there or in the creature
  and plant pages.

## Done
- TD-06, TD-07 (the proof score cannot be bettered by leaving a failed job out).
- `engine/bench/versions.py` `lighter_metal`: a scoop that fails the printer's turn grade is meshed once more, finer;
  a scoop leaving less than the wall floor gives no light version (`wall_over_scoop`, `engine/test_lighter_metal.py`).
- `tools/launch_gate_local.py` `watch`: a stop arriving before the handler no longer orphans the design.

## Wrong or weak
- Plain 18k band 21.0 inside x 1.3 mm gets NO light version: the scoop's surface fails the printer's turn grade, as cut
  and re-cut finer. Only our shape was tried; 17.35 x 1.3 gets one (6.6% less). Not proven uncastable.
- The sign-off's own wall measure does not see the scoop (read 1.256 mm where 0.72 is left). Only `wall_over_scoop`
  guards it, until the general check does (audit 04); then the two must agree within 0.05 mm.
- No bending or wear check exists for a lightened thin band.
- No finer pass above `FINE_MAX_AREA_MM2` (1500 mm2): such a piece can be refused a light version for its mesh alone.
- `engine/bench/grams.py` was `bench.estimate`: anything outside the repo calling the old name breaks.
- 30's notes speak of a finer cut at level_set_frac 0.35; the merged `FINE_CAVITY` is 0.4 (mine kept).

## Pending, in order
1. **Light-version ladder** (lead, not started). `engine/bench/versions.py` `lighter_metal`. First find why the turn
   grade fails at 21.0 (mesh too coarse, or the shape). Then try in order, first that passes all checks and saves at
   least the usual share wins: today's scoop; shallower; narrower with softer run-out; slimmer band inside the workshop
   floor and the photo's measured range (only if the look stays). Done: red test per new step, and a table for plain
   bands 16-22 mm inside x 1.3/1.5/1.7 thick (step, grams saved); tell session 30 the rule for the intake.
2. **Intake** (30): no light choice offered before payment for a size that gets none; the reason in plain words.
3. **Not merged**: knowledge pool b401dd8e / 756506bf (waits for its long test); 03 after 5f8340af (the setting record
   was lost when handover.py reloads solids.npz; 03's mend is 9537cc2b, touches `pack`/`unpack` only, on 23814dd1);
   27 3c6578f4 (04 had not agreed its four-pose rule). Done: merged, its test files green.
4. **Finished checks and tools** of the third tip (11, D, 26, 08, 24, 27, 04) were given to integration session 12.
5. Whole suite once on the final tip.

## Decisions and numbers
- Wall over a scoop: at least `lighten.floors(karat, 'lightest')['wall']` (0.6 mm for 18k). Lead's condition.
- Band with nothing to take out: 1.1 mm (0.6 wall + 0.5 shallowest cut). Lead agreed the test change.
- 1.3 mm lightening stays on, no chosen number (lead).
- 1500 mm2 cap: finer pass memory measured 2.9 GB at 1000 mm2, 4.1 at 1250, 7.2 at 2240; limit set was 6 GB.
- Lettering/judge: in `handover.py` the judge call and its open-question refusals sit inside 30's `side_by_side.start`.

## Traps
- Taking `handover.py` whole from one side in a merge silently drops the sign-off beside the judge (happened in
  382c735a). `test_the_lighter_version_is_signed_off_while_the_judge_looks...` catches it.
- Finer meshing for every cavity (`lighten.RULES`) drove `test_lighten` past 13 GB. Retry only, with the area cap.
- A "touched tests" list filtered by hand once left out `test_jeweller.py`; build it from the diff.
- `engine/cad/coverage.py` shadows the real `coverage`: run cad tests with `python -P`, from their folder.

## Lost with this machine
Only throwaway runners in the scratchpad (run a list of test files 3 at a time on a clean worktree, keep logs). A new
worktree needs `render/.venv` copied in (`cp -al render/.venv <worktree>/render/.venv`).
