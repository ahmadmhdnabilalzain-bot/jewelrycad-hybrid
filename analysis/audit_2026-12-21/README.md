# Whole-repo audit and upgrade plan, 2026-12-21

Asked for by ledger #67; limits from #68 (GitHub runners only), #71 (no runs until this is applied), #72 (one hour per design), #73 (repo stays public).

## Verdict

The engine can build good simple rings, but **a "pass" does not yet prove that a piece is right**. Four causes sit behind most of the 291 open findings:

1. **Nobody checks the files the customer receives.** Checks run on in-memory data, on the plan, or on a recorded answer. A loose head, a band 0.30 mm thin on one side, or stones without seats all pass.
2. **What cannot be built is dropped without a word.** The full-CAD path turns signets and scroll bands into plain bands and three stones into one, then expects the smaller number.
3. **The finished work sits on separate branches.** Full CAD, filigree, bracelets, pendants and relief are not on main, and customer jobs still use the old mesh path.
4. **The launch gate can say PASS without proof.** Stale results, declined photos and replayed judgments count as passes, and the blind set is no longer blind.

## Status of the fixes

| Package | State |
|---|---|
| H. Web app and payments | merged into the fix branch; reviewed independently, 60 browser and contract tests pass against stand-ins. Not proven: real Vercel, Stripe, GitHub dispatch and email. Free-text design changes are read by the engine now (`engine/changes.py`, brief 19) |
| I. Launch gate, tools, workflows and CI | merged into the fix branch; reviewed independently in four rounds, all 19 tool test files pass. Not proven: no workflow has run on GitHub yet. Open: the missing paid meshes and a new sealed set (founder) |
| A. Final check | merged. Every delivery check reads the written STL and 3DM. Open: inside size of a bangle, length of a bracelet or chain, wall thickness of non-rings (briefs 03-06) |
| B. Stones and seats | merged. Every located stone gets a seat or fails the job. Open: trillion, briolette and pearl seats, the main stone of non-rings (briefs 04, 09, 17) |
| C. Full-CAD builder | merged. Nothing the reading names is dropped without a word: 6 of 26 recorded rings build, 20 stop at a named missing part (briefs 16, 17) |
| F. Renderer | merged. Check renders before the verdict, a gate that refuses black, wrong-colour and noisy pictures. Open: looks and time (brief 18) |
| G. Job flow | merged. One-hour clock, no sketch bought twice, every kind of piece in the app. Open: design changes, casting reports (brief 19) |
| D. Non-ring pieces, with the bracelet (#387), pendant and earring (#389) CAD builders | in work, one cloud session per kind (`analysis/proof_plan/`): until then only rings are built in full CAD |
| E, J | briefs 10 and 11 |

## Findings

313 reported, 291 left after merging duplicates and removing two already fixed on the combined branch: 29 P0, 106 P1, 125 P2, 31 P3. P0 = a wrong, unsafe or falsely passed product; P1 = blocks the target; P2 = should be fixed; P3 = minor.

| Package | P0 | P1 | P2 | P3 |
|---|---|---|---|---|
| A. [Final check on the delivered files, castability](packages/A.md) | 5 | 10 | 12 | 9 |
| B. [Stones and seats](packages/B.md) | 2 | 9 | 9 | 1 |
| C. [Full-CAD builder](packages/C.md) | 3 | 21 | 23 | 1 |
| D. [Non-ring pieces and surface detail](packages/D.md) | 5 | 12 | 10 | 1 |
| E. [Photo reading, judges, variations](packages/E.md) | 0 | 5 | 5 | 0 |
| F. [Renderer and render check](packages/F.md) | 2 | 10 | 6 | 1 |
| G. [Job flow, retries, engine contract](packages/G.md) | 4 | 18 | 18 | 1 |
| H. Web app and payments | 2 | 4 | 12 | 4 |
| I. [Launch gate, tools, workflows and CI](packages/I.md) | 6 | 14 | 13 | 2 |
| J. [Tests, docs, knowledge base, housekeeping](packages/J.md) | 0 | 3 | 17 | 11 |

Security and payment items are listed by id only while they are open, because the repo is public. Their details are added with the fix.

### The P0 list

| Id | Package | Finding |
|---|---|---|
| CAD334-01 | A | The delivered STL is changed after the quality gate: seal_pinches adds or cuts metal that nothing grades (H2 lumps at the bottom of the band) |
| CAD334-02 | C | #386's content gate passes signets that were built as plain bands |
| CAD334-03 | G | --cad silently falls back to the raw Tripo mesh path and stays deliverable |
| CADLIB-02 | C | Stones the intent cannot lay out are dropped, and the gate is told to expect the smaller number |
| CADLIB-03 | C | Any round claw head of 2.4 mm or less kills the whole process (segfault in _rail) |
| DOCS-01 | B | Stone-in-place burnout/investment/cooling instructions are computed but never reach the factory files |
| GEOM-01 | A | The solid-shank floor looks only at +/-30 deg of the bottom and takes the median: a band 0.30 mm thick over one side PASSES castability with no warning |
| JUDGE-02 | A | design_match replays a judgment by design id; it never checks that the judged mesh is the delivered mesh |
| ORCH-01 | A | stone_seats passes when stones have no seat: it compares the policy with itself and never reads `seat` or counts seats |
| ORCH-02 | G | The switch_holder rung uses cut_seats=False: it 'repairs' a failing stone_seats by cutting no seat |
| ORCH-03 | A | A loose body floating off the ring passes watertight, ring_id and castability |
| RENDER-01 | F | Pendant/earring low_hero view is an EMPTY frame (camera under the sweep), and for white gold the gate calls it catalogue and ships it |
| RENDER-02 | F | The default render gate passes black, wrong-colour, flat and noisy renders: only fill_side, bg_level and a saturation floor block |
| STONES-01 | B | Round centre, halo and single seats are cut only 0.13 D deep: the culet has no room and the stone cannot go down |
| SURFACE-01 | D | Line/tennis bracelet links do not hold each other: the tab slides straight out |
| SURFACE-02 | D | box_clasp does not latch: tongue slides out with no catch, and neither half can be joined to a link |
| SURFACE-03 | D | Every bangle and cuff is one rigid fused loop: a closed/hinged bangle has no opening mechanism |
| SURFACE-04 | D | The bail is placed on air when the top of the pendant is not a single peak (heart, V, wings) |
| SURFACE-05 | D | The post boss floats inside hoops and hollow studs |
| TOOLS-01 | G | (withheld until fixed) |
| TOOLS-02 | I | A design that crashes before writing its result is counted with the result of an earlier run (pass) |
| TOOLS-03 | I | merge() reads leftover results of an earlier merge, so designs with no result in the bundles count as passed |
| TOOLS-04 | I | Gate says PASS when every photo is declined, or for any outcome word it does not know |
| TOOLS-05 | I | Later re-runs overwrite failures; uncommitted, partial or recorded-judge runs can still say PASS |
| TOOLS-06 | I | Part C fidelity, render and A/B scores are replayed from run 39530929612 for any new engine output |
| TOOLS-07 | I | Part C counts an escalated (not delivered) job as a pass |
| TOOLS-08 | G | A timeout on a paid Tripo generation is retried, so the same design can be paid for up to five times |
| WEB-01 | H | (withheld until fixed) |
| WEB-02 | H | (withheld until fixed) |

## Order of work

**Since 2026-12-22 the plan of record is [`analysis/proof_plan/`](../proof_plan/README.md)** (ledger #74-#77). The list below is the order the audit proposed.

1. **Base:** GitHub-runner change, full CAD (#334), scoreboard (#385) and measurement fixes (#386) merged into one branch. Done; #363 and #369 are already inside it. The measurements of the sealed holdout files are removed from the tree.
2. **A final check on the delivered files (A)** before other engine work, so every later fix is measured by it: the exported STL and 3DM are read back; one body (two for a pair), no sealed void, wall thickness all the way round, finger size, weight by alloy and colour, and every stone in the reading seated in the delivered metal.
3. **Nothing dropped silently (C):** every element of the reading is built or the job stops with the reason. The silent fallback to the mesh path goes.
4. **Stone seats and stone policy (B), launch gate and CI (I), web and payments (H, G)** in parallel.
5. **Missing builders:** crashing cuts, small heads, shoulders and seams, signet, dome pavé, then the branches for filigree (#390), bracelets (#387) and pendants/earrings (#389), one at a time, each with its own tests. Relief (#388) and sculpted heads (#384) last: they break the time and memory limits today.
6. **Renderer (F):** the render check, true brilliant facets, gold colour, a view from below, fewer check renders before the STL and catalogue renders after it.
7. **Non-ring mechanics (D), reading and judging (E), housekeeping (J).**
8. **Only then runs (#71):** the main check, one timed design, the launch gate.

Every fix carries a test that fails without it. No builder grades its own work.

## One hour per design

| Step | Evidence | Plan |
|---|---|---|
| Build | Full CAD 5.4-6.9 min for two rings; mesh path 17-78 min | Customer jobs move to full CAD; face budget and a stage clock that stops with a reason |
| Check renders | 86-103 s per view at 1024 px on CPU | 4 views including one from below, about 6-7 min |
| Final check and STL | seconds to minutes | verified STL delivered here |
| Catalogue renders | 16 views at 4000 px took 4.6 h on CPU | after the STL; one 4000 px hero, the rest smaller, split over runners; GPU support is ported but stays off until approved |

These are past timings, not a proof. The timed design in step 8 is the proof.

## Upgrades from open source

Details, licences and rejected options: [OPENSOURCE.md](OPENSOURCE.md). Blender add-ons are not the gap. In order: GPU rendering, true facets for fancy cuts, a surface-through-curves library for CAD, dispersion in the renderer, and a segmentation model for stones and prongs (needs a GPU and accepted terms).

## Needs the founder

- A new sealed blind set, kept outside this repo.
- Whether the designers' original files stay downloadable from the releases page.
- A small paid run of the live photo reader and judges: they have mostly been tested on recorded answers.
- GPU rendering, when wanted ("Not now" on 2026-12-21).

## How it was done, and its limits

Fifteen readers covered the repo, each finding marked CONFIRMED (shown by running a probe), TRACED (read in the code) or SUSPECTED. Most, not all, of the P0 items were re-checked separately from the reader who reported them. Every product source file on main (engine, web, render, tools, scripts, workflows) was read; large tables were checked by script. Not read: one-off study scripts and result data under `analysis/`, and the code of the branches #381, #384 and #387-#390, which get a full review when they are merged. No workflow, paid call or full job was run for this audit, so every speed figure comes from earlier runs. The git history was scanned for keys and passwords: none found, except that 169 large files were not scanned.
