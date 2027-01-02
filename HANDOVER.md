# Handover: start here

**Refreshed 2 January 2027, 08:45 UTC, when the founder moved the work to another account.** That account has none of this one's memories, chats, sub sessions, machines or connected keys.
Everything needed is in two places:

1. **This repository** (public), branch `claude/eloquent-mccarthy-i5h0l3`.
2. **The private repository `ahmadmhdnabilalzain-bot/jewelrycad-private`**, folder `lead_handover/` on `main`: what may not be public. Start with its `README.md`: the founder's standing rules, all their messages,
   an open job that is only described there, the judges' cards, the lead's tools. **The lead attaches it with `add_repo`. Never open `sealed_exam_round4/` beside it, never attach that repository to a builder, designer, judge or knowledge session** except the one job described there.

Read in this order: this page; `lead_handover/README.md` (private); [FOUNDER_INSTRUCTIONS.md](FOUNDER_INSTRUCTIONS.md) (the ledger, rows 1 to 133); then, per piece, `NEXT.md` on its branch.
Older detail, only when needed: [HISTORY_2027-01-02](handover/HISTORY_2027-01-02.md), [CHAT](handover/CHAT.md), [night pages](handover/night), [December sessions](handover/sessions).

## 0. The first hour on the new account

1. `add_repo` the private repository, read its `lead_handover/README.md`.
2. Check out `claude/eloquent-mccarthy-i5h0l3`; if the new session was given a branch of its own, start that from this tip, not from `main`.
3. Set up: `uv sync --locked`, then `bash render/setup.sh` (Blender in `render/.venv`). The environment settings (sites, setup script, keys) are in section 9.
4. Save the founder's rules (section 2 and `lead_handover/memories/`) as memories of the new account.
5. Look at CI (section 3).
6. Start sub sessions, one a row of section 6, each told: branch, hash, `NEXT.md`, `handover/night/RULES.md`, and its pass mark. Then merge package 5.
7. Tell the founder in a few plain words where it stands and that the sessions are running. They check often whether any session stalls.

## 1. The goal

One photo of **any** jewelry becomes a **castable, checked gold STL** plus 3DM and spec sheet, and a picture guide on how to make it: the same piece as on the photo, at the level of the best luxury houses, in two weights
(standard and light), the design time estimated beforehand and quoted per minute. In the end an agent does it alone through the API on Opus 5.6. **Proof, not claims: 60 sealed photos it has never seen, zero failures.**
All kinds are launched at once (#123). The founder plans to launch soon.

**Honest score: 9 pieces finished and recorded** (N6, rg154, rg173, rg193, rehearsal_r1, rg230, met447021, ring008, rg158). About 13 more are close. Nothing has been cast in metal yet, the agent has never run alone through the API,
and the 60 sealed photos have not been tried.

## 2. The founder's rules (the ledger has all; these steer every day)

| Rule | Ledger |
|---|---|
| **No need to wait for their approval**: decide, do it, tell them afterwards. That includes merging into `main` once everything is green. Irreversible things are named to them first | #130 |
| "Do whatever to achieve project target"; as many sub sessions as needed; spending is approved as long as it is reasonable: log every cost, stop machines after use ($0.32 spent since 30 December) | #121, #129 |
| The lead steers; the work runs in many parallel **cloud sessions** (not subagents) on **Sonnet 5.6**; **designing and judging on Opus 5.6**, the judge never the builder | #76, #92, #94, #101 |
| Not a single mistake. Every fault: mend the cause in the shared tool, a test that fails on the old code, the same pattern looked for elsewhere, a line in the page the agent reads | #108 |
| No Claude API until the app fully works; Claude sessions do that work | #95 |
| Perfect designs first; nobody touches `web/` until they are proven | #107 |
| The customer is asked for weight (light or standard), size, karat, stones, more angles; sees weight range, cost and time; then pays. No refunds; an order taken is done. The only "no" is before payment and only for a poor photo | #118, #50 |
| The light version is always offered, with its honest saving in grams and percent; never by going under a casting floor or losing anything visible | #122 |
| A photo may be made by AI with wrong details (a lock that cannot work): the design stays, the impossible part is replaced by a real one, the customer is told before paying. Writing is never guessed | #127 |
| What cannot be cast in one is split: one file a part, a parts list, a joining plan | #128 |
| Every design comes with a PDF on how to make it, good enough for a new worker, with pictures, chemicals and the machine steps from the file to the polishing; nothing guessed | #131, #132 |
| The casting route is wax, mostly pink wax | #125 |
| Nobody is asked for casting or setting answers: search for them, the safe side where sources differ | #124 |
| The knowledge pool must match the best designers of the world; at most 2 to 3 % of questions without a fitting answer | #113, #119 |
| No limit of hours; quoted per minute; the real cost is measured with five designs when they are 100 % accurate | #111, #114 |
| Buy neither MatrixGold nor Rhino, never open, copy or decompile their code or parts library: build the gaps | #117 |
| An unclear photo is never judged on. Image models: same exact angle only, through the founder's own Google key. No Higgsfield, no Firecrawl | #115, #103 |
| The repository stays public; the 232 photos without a recorded licence stay until the work with them is done, then go in one step. No new picture without a line in `tools/image_sources.tsv` | #112 |
| Brand pieces: no copies of protected designs are built or the app tuned for them until the brands' written permission has been seen; no `build.py`, traces or pictures of a CB piece in public git | #87, #126 |
| Never in git: customer data, keys, the founder's test photos, designer STLs or figures of a single one, exam cases, judge keys, security holes | #73, #87 |
| Never touch their other projects, sessions ("Task 3", "Step 2" and the like) or machines (Runpod `mubinflow-gpu-studio`, endpoint `gpu-studio`). The agent's own disk is `jewelry-agent`, 30 GB, $2.10 a month | #78 |
| Never ask for a key in chat, nor for more designer files. Pictures for customers 3000 px or more | #100, #53, #58 |

**How to talk to them:** short, plain words, result first, honest about what is unproven, own mistakes corrected openly, pictures of good progress. Bullets and small tables are fine; no hashes or file names beyond piece names.

## 3. Where the code stands

**The one branch that counts: `claude/eloquent-mccarthy-i5h0l3`** (draft pull request [#548](https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/pull/548)). `main` is far behind and waits for step 8 of section 5.

**Package 4 is in and pushed** (code tip `cb3fe36ef`): the light versions keep a smooth band, casting notes, the workshop steps of the working guide, griffin 8ac9de12 in two weights, ring rg158 recorded, the pin check, three bracelet tests split.
Tested here on exactly that code, all green: the quick checks, pool gaps, knowledge maps, ornament, wax, light versions, castability, walls, launch gate, kinds, bracelets, documents.

**GitHub CI.** Run [53208228601](https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/actions/runs/53208228601), on the code BEFORE package 4: 76 of 80 shards green; shards 20, 21, 35 and 61 red, each explained in the comment of #548 and mended in package 4.
Run [53227260389](https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/actions/runs/53227260389), on package 4, was started on 2 January at 01:06 UTC and needs 3 hours or more (GitHub queues it) (its results are below; section 9 says how to start another). `test_kinds_way_in_c` took 1768 s beside other jobs and its limit is 1500 alone: watch it.

**Shard 46 of that run is red and mended:** `agent/pieces/scrollband/test_parts.py` ran over 1500 seconds (992 in the run before, 92 in the timings file). No check failed: the ring was cut eleven times and one check split hundreds of thousands of specks. Each weight is now cut once and the specks are counted in another way, same requirements. `claude/night-piece-8` adds two tests to that file: when merging keep `castings()`, `volumes()` and its new tests.

**Result of run 53227260389: 79 of 80 shards green**, only 46 red (and `self-checks`, the summary). The mend of 46 is in `01f3d622b`. A fresh run on the mended tip is [53250323365](https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/actions/runs/53250323365), on `5b47efec5`: **finished green, all 80 shards, 2 January 08:44 UTC. Package 4 stands.** Shard 72 needed a second start: `test_proof_score` took over 1500 seconds on one GitHub machine (178 and 403 before, 240 on ours); if that comes back, look for a cause. Start CI again only after package 5 is merged.

### Package 5: still to merge, in this order

Merge each into a detached worktree, run what it touches (section 9), push only when green. Only the mergeable hash, never a WIP commit.

| # | Branch | Take | What it brings | Conflicts and cautions |
|---|---|---|---|---|
| 1 | `claude/night-reds` | draft `289ff8cd`, see "the wall measure" in section 4 | the wall measure no longer counts a neighbour casting's metal | touches the measure all checks use: run every test of walls |
| 2 | `claude/night-merge-b` | `871de59d` | the guide says whether a part sits located or "free to turn: set by eye" | **ready: merged with package 4 and green** (test_split 832 s here, _rest, box_clasp_signoff, bracelet_line_tongue). Not in yet only so that the running CI stays on one code. A square post that fits four ways still reads "located" |
| 2b | `claude/night-casting` | `90015cc9` | the quick check runs the sign-off's wall, blind, narrow and feather checks too, names every failing place, and checks the light build: faults show before the long signing | no value changed. Run test_sign_off_complete, test_split, test_wall_said, test_thin_patch on the merged code; details in `handover/night/casting.md`. Open: met238030's second look at the light weight takes 165 to 190 s (limit 20) |
| 3 | `claude/night-how-made` | `7a6e2cb4` | the working guide, every step with a drawing; `bench/making.py`, `test_making`; start at `agent/HOW_MADE_NEXT.md` there | `analysis/ci/timings.json`: keep both. Before the merge run test_handed_over_folder, test_handed_over_folder_2, test_jeweller_c, cad/test_bangle_signoff and test_bench_brief: not run on this code; the rest is green |
| 4 | `claude/night-piece-3` | tip, for the kada `b33cf4f7` | kada signed; armlet unsigned | take `met451447` only when signed; run test_sign_off_complete |
| 5 | `claude/night-piece-5` | `0f2c4b2e` | owl signed | the ring and N7 on it are unfinished: take the owl and tools only |
| 6 | `claude/night-griffin` | `97cd5bc5`, `8378ae8c` | notes | the clay after them is unfinished |
| 7 | `claude/night-piece-4` | tip, once signed | parrot, bracelet, thinner memory in signing | `engine/bench/split.py`, `engine/bench/test_nicks.py`; then `lead_handover/tools/tp_patch.py` for two old bracelet tests (#130); run test_bangle_signoff, test_split, test_bench_versions |
| 8 | `claude/night-piece-6` | tools only: `2f549734`, `ef24d064` | less memory, `valleys.py` no longer stops on a stretch without metal (with a test) | the sunflower is unsigned |
| 9 | `claude/night-piece-7` | after the seal's reader and the earring's rebuild | earring, seal | `engine/bench/traced.py` |
| 10 | `claude/night-ram` | only `eea3d341` | ram signed there | the clay after it builds ANOTHER piece than the record; `agent/skills/animal_heads.md`, `tools/image_sources.tsv` |
| 11 | `claude/night-piece-8` | `42920cbc`; the rest once signed | photo list, r1, scrollband, r3 | none |
| 12 | `claude/night-piece-2` | once signed | ruby bangle r5 | none |

Left as they are, only records: `night-ai-reader`, `night-ai-reader-2`, `night-freeform`. `night-checks2` is mostly in by another way; compare `tools/sign_record.py` before closing it.

## 4. What is missing and what is wrong

**In one sentence:** the agent's tools build and check most kinds of pieces to a high level when a session works on them for hours; what is unproven is doing it alone, first time, on a photo nobody has seen.

**Holes in the checks, to close before the final rebuild of all pieces:**

- **The wall measure counts a neighbour's metal.** `engine/castability.local_thickness`, called on several castings with a small play between them, sums the metal of both: a wall of 0.8 read 1.9. So walls beside a play were judged too thick.
  Each casting has to be measured alone, also in `skin_samples`, `thickness_field` and `without_paper`. Done when a 0.8 plate beside another body reads under 1.0 at gaps of 0.05, 0.10, 0.20 and 0.30. **Then every signed piece of several parts must be checked again.** **Draft of the mend: `claude/night-reds`, `289ff8cd` (WIP, on top of package 4; 20 lines in `engine/castability.py`, one new test).** `local_thickness` takes a label of the body per sample, and a ball counts only for its own body. Proof on a plate of 0.8 beside a thick block, play none/0.05/0.10/0.20/0.30: before 0.828/2.408/2.408/2.408/0.829, now 0.828/0.827/0.836/0.829/0.829. The lead has read the change, not run it.
  - Green on it: split_rest, thickness_memory, core_scoop, true_walls, thin_patch, crevices, shells, launch_gate.
  - No verdict (ran out of time): castability, lighten, quick_check. Not run: split, seat_detect, verify, inlays_pair, jeweller_c, known_refused, fine_detail, bangle, box_clasp. **All of these before the merge**; no more than three heavy ones at a time, bangle and clasp alone.
  - Check that no caller hands in parts of ONE casting as several overlapping bodies (each is now measured alone); `cage.py` still calls without labels.
  - Then sign every recorded piece of several parts again: kada, owl, griffin, bracelets. A wall that passed only by its neighbour's metal will be refused, and that is right.
- **`test_handed_over_folder_2` answered "no catalogue renders" in that session, on the code before this mend.** Cause not proven; most likely Blender was missing in its worktree (`bash render/setup.sh`). Run it once where Blender is set up, and read shard results in CI.
- **Two questions from the armlet's signing, neither tried:** (1) `engine/bench/checklist.py`, `built_differs`: a second analysis runs while the first field (1.8 GB) is still held; `del field` may stand one line higher. (2) `checklist.sign_off` holds the joined piece to the feeder limit although its castings are declared and judged each. Decide that as a casting question; do not loosen the limit to get a piece through.
- **Feeders are counted for the whole piece** in the quick check where they belong to one casting.
- **A square or hexagonal post** that fits several ways reads "located" in the working guide.
- **Working guide:** where gates and feeders go is not marked on the parts; grams of 21k gold per gram of wax has no source; total time and a picture "polish / leave alone" are missing; brand names of machines and cleaners still stand in the steps (give them neutral names in `knowledge/expert/workshop_process/steps.yaml`);
  several pages hold two or three lines only.
- **Facet check** reads the whole skin and names only its worst place, so the cause is easily sought in the wrong part (parrot).
- **A hollow sealed inside** is not seen by `body_failures`; `wall.hollow` decides by seven points.
- **Necks and thin lips** are seen by no check (ring008: lip 0.25, the sheet names 0.38). Wanted: the smallest section of each thin bridge, refused under the casting floor and named on the sheet.
- **The shape fingerprint** (`cad/compare.build_digest`) is too coarse: metal changed and it stayed the same. Finer: section areas along three axes, with a tolerance.
- **Designs through `job.py` without `sign_off`** get no working guide.
- The sign-off names only the worst wall; "a hollow is shut" gives no place; a second sign-off uses few of the steps it kept; `<out>.checks` (500 MB a piece) is never removed.
- No check yet: a stem's bending, a closure pin that turns back, an earring's weight to the side of its post, a pair's joint; no yield figure for 22k. A common care card for the customer is missing.
- `contract.stage_build` does not check `piece_type: auto`; drawn setting state is missing in hand-over pictures; the web order's `agreed` is not written; the web cannot deliver part files yet.

**Kinds not made yet:** watch, box, two-finger ring; armlet and hand chain as kinds are parked (commit 59be1d13). Signets wash out through one opening only.
**Knowledge pool:** last fresh count 6.7 % missing, target 3 %; 39.5 % on wholly new questions. 855 questions in `knowledge/open_questions.yaml` still wait for a second, opened source (`PYTHONPATH=engine .venv/bin/python tools/pool_gaps.py --list`).
**Audit findings:** `analysis/audit_2026-12-23/findings_table.md`; waiting: PC-04, RJ-01 with WB-09, JB-03, and the three that wait for the switch from the old pipeline.
**For the founder's list, later:** 14 of 35 designer files fall under our wall rule; light versions of some pieces save almost nothing; the hinged bangle's clasp still casts its tongue; hallmarking rows on a cancelled Saudi regulation (`hallmarking.csv`);
`web/ENGINE_CONTRACT.md` still says one hour; gold pictures a little dull; finished piece N6 leans slightly.

## 5. The plan, in order

| # | Step | Done when |
|---|---|---|
| 1 | Package 5 (section 3) and the pieces of section 6 | every branch merged or closed with a reason; each piece judged and recorded |
| 2 | The holes of section 4 | a planted fault is refused by each; no true designer file is refused |
| 3 | The working guide for every piece (#131, #132): `making.yaml` a piece, step pictures, figures; an experienced worker signs the shop practice | no piece of several parts without it |
| 4 | Findings table right; pool to 3 %, counted fresh by a reader who wrote none of it | at most 3 %, overall and per kind |
| 5 | Rebuild all pieces once on the final tip, two weights, fresh judges | each: sign-off, camera, likeness, casting, judge "same piece" and luxury |
| 6 | Sculpted heads: griffin, ram, then the panther once the founder has answered (section 12) | two fresh judges say yes |
| 7 | The whole suite once on one frozen commit (`analysis/ci/final_run.py`, or GitHub CI) | all green |
| 8 | Into `main` (allowed, #130): base of #548 to `main`, squash, merge `main` back at once; tell the founder | `main` equals the working branch |
| 9 | Necklace N5 out of the public project (it resembles a famous brand's); its removal from old history LAST, named to the founder first | gone |
| 10 | Knowledge exam round 4 (sealed, 60 cases), by an examiner session that builds nothing ([examiner](handover/sessions/examiner.md)) | 95 % |
| 11 | Round trip on the designer's own files (#105): render a file, build it blind, compare. 011, 91, 5 (7), 50, 51, 20 | limits of section 8 |
| 12 | Five designs for the real cost (#111), one through the API | cost per minute known |
| 13 | The founder's 13 photos (#97, #116), then the 60 sealed photos | 60 of 60 |
| 14 | One physical casting | the piece fits and holds its stones |
| 15 | Ask for the brands' written permission; then brand pieces | seen |
| 16 | The 232 photos without licence and `bench-complex-v1` out in one step (#112) | none left |
| 17 | The web flow (#118) | an order runs from photo to files |

**Not yet knowable:** the cost a design and the number of weeks. Name no figure before steps 5 and 12.

## 6. The pieces and their branches

Every branch begins with `claude/`; each piece has a `NEXT.md` in `agent/pieces/<piece>/` on its branch with open points, figures, commands and minutes. **Signed STL and 3DM files are not in git** (`data/proof`): sign again to have them, it makes the same file. **Most source photos are not in git either**: address and checksum are in each `photo.yaml`; fetch them first.

| Piece | Branch, commit | State | Next |
|---|---|---|---|
| Gulf kada met446732 | night-piece-3, `b33cf4f7` | signed, 56.65 and 50.45 g. judge-3 and judge-5 on this commit: same piece yes, luxury not yet, both weights. Clasp and hinge sound | joint list in its `NEXT.md`: scales and punch marks on the crown swapped (they are upside down); openings smooth inside and a little wider; the comma at the muzzle a round boss; horn half as wide; light 0.39 to 0.5; clasp tube to 0.55. Then sign, close both cards, one fresh judge |
| Gulf armlet met451447 | night-piece-3, `51d4141f` | about 316 and 302 g, **not signed; its signing has ended.** All eight castings pass alone; opens 47 degrees, pins hold. Closed, the front pin's clicking end stands 0.043 mm from the left half and 0.10 from the right: the flow check reads one body and wants 28 feeders (limit 16). The signing was also killed for memory four times (13.65 GB). `sign_off.json` is still the OLD form `653c786a` | in this order: the build must give the same mesh twice; air for the resting front pin, 0.3 between the halves at the back joint, then `opens.py`; memory (section 4); sign; pictures; judge-5's card 31d7f239 |
| Owl brooch met238030 | night-piece-5, `0f2c4b2e` | signed, 23.115 and 20.953 g. **judge-2 on exactly this commit, signed again by the judge: same piece yes, luxury yes, both weights; nothing must change.** 10 of 10 casters, 3 of 10 wax printers; wall 0.405 against 0.40: nothing there may get thinner | **nearest to finished:** one fresh judge (the full card), test_handed_over and test_handed_over_folder_2 (40 minutes), then record it. Optional: the plain ring behind the eye shells scalloped, ear grains less even, white band of the eye thinner (colour only). Nobody has bent the setting lip yet: trial on a spare stone first |
| Ring with two heads met450957 | night-piece-5, `21ffe820` | not signed, 26.93 and 25.74 g, form accepted by the lead | cap folds deeper, chin narrower, two fields fuller; surface turns 14.0 and 13.7 degrees against 5 in the plate, cause first (suspect `SIMPLIFY_MM`); then sign |
| N7 | night-piece-5 | not begun; questions in `handover/night/piece-5.md` | as its page says |
| Parrot pendant rehearsal_r2 | night-piece-4, `1f7c8d6c` | form accepted; **signing refused** on 2 January for one thing: the standard weight's facets turn 6.14 degrees (limit 5), most likely the floor of the hollow behind the big pearl, not visible. Standard 16.71 g cast, 17.58 g of gold. The light one passed that gate alone (4.53), not signed. 2 of 10 printers take the standard bird (V cut of 0.06 at [3.03, -0.7, 4.03]) | mend the hollow's floor; `pre.py` on BOTH weights (15 min each); sign (75 min); making.yaml from the draft in `handover/night/piece-4/`; two judges. Its `NEXT.md` has it all |
| Bracelet glbr0031 | night-piece-4 | standard signs twice, 27.21 g; the light one was killed for memory, mended in `3e4ee4f0`, not run since | sign alone, 85 min, 13 GB; making.yaml. Its photo has no licence: no new picture of it |
| Ruby bangle rehearsal_r5 | night-piece-2, `85eb0a3a` | not signed and **not castable as it stands**: the front casting wants 22 feeders, limit 16 (the old form 11), by one of the last changes. Standard 92.82 g, before the lead's six points 90.4; walls, closures, setting pass; the light one not built in this form | find the hot spots (suspects: closed beds under the stones, floors under the heads), core from behind out of sight; `full_check.py` on both weights, over an hour each, 10 GB, alone; sign; pictures and grams to the founder; two judges |
| rehearsal_r4, r6 | night-piece-2 | r4: last changes never built or tested; r6 not begun; both in r5's NEXT.md | as written there |
| Sunflower | night-piece-6, `afd2a962` | not signed. Whole ring built once: one tight body, 7.068 g, no loose part. Refused: a hollow wall of 0.21 to 0.25 over 1.0 mm2 (0.50 asked), place not found | build alone (28 min, 10.8 GB) with all checks, find and thicken that wall; slots and the V cut inside; crops to the lead; `sign_off.json` is of an old form |
| Gulf earring met451068 | night-piece-7, `3419d9ec`; signed `1ce4348b` (14.61 and 14.05 g) | the signed shape is castable but three judges want changes. The new shape is drawn in `agent/pieces/met451068/wip/shape.py`, unsigned: every casting alone passes drain, hollow walls, holes, feather edges in both weights; about 13.9 and 13.5 g an ear with hook. Hook decided: 1.0 mm wire wound with 15 turns of twisted 0.37 mm wire | 11 points with their state in its `NEXT.md`: finish 2, 7, 8, look at the slits of 1, measure 11 and the walls, join all castings once, adapt `build.py` and `making.yaml`, crops, sign, old points closed, one fresh judge |
| Seal met453205 | night-piece-7, `3419d9ec`, 28.69 g | complete but not signed: nobody has read the Arabic of the seal, and the Arabic of the 16 questions was written by a session and is unchecked too. Number 16 is a gap of 0.1 mm | a reader of old Arabic (section 12), then sign as its `NEXT.md` says |
| Ring rehearsal_r1 | night-piece-8 | finished and recorded | none |
| Scrollband ring | night-piece-8, `eeb6e1ae` (metal of `ae7719d0`) | form accepted by the lead on 2 January, 9.642 and 9.552 g, all piece tests and gates green; not signed | the long leaf's free tip to a point (`WING['leaf']` in `carving.py`); sign both; new sheet with the sapphire lines; two judges; close the cards of a03d5b64. Photo has no licence |
| Earrings rehearsal_r3 | night-piece-8, `eeb6e1ae` | outline drawn in, 12.156 and 10.816 g the pair, gates green; not signed | the lead looks at the outline; lobes of 3, 5 and 6 mm; loose on its post it still tips too far (the order says so); sign, two judges |
| Griffin | night-griffin, `cf7b7399`; signed `8ac9de12` | the signed files fail the new hanging check: **do not sell them as they are**. Mended in clay: ledge, eye rings, left ear, ruff | lips, loops on the right neck, brow edges, a nick of 0.047 at the mouth; then sign. `analysis/opus_sculptor_griffin/NEXT.md` |
| Ram met547771 | night-ram, `cca3eeb6`; signed `eea3d341`, 66.05 g | same piece yes, luxury no. Clay after it unsigned | eyes, step of the hair fringe, left nostril (joint list in NEXT.md); first measure the groove under the bead both ways |

**Frozen:** panther (section 12), N5 (step 9). **Read, not begun:** Ottoman bracelet met444653.

**Judges so far.** A fresh judge has to be one that never saw the piece. New sessions are fresh by nature; but points of old judges must be closed from their cards, which are in `lead_handover/judge_cards/` (private), named piece_judge_hash.
Since those judges are gone, a new judge checks each old point as written: GONE, ACCEPT with a reason, or STILL.

| Piece | Already read by |
|---|---|
| kada | 3, 5 |
| armlet | 5 |
| owl | 2 |
| ring met450957 | 5 |
| parrot | 1, 2 |
| earring, ram, griffin | 3, 5, 7 (griffin: 5, 6, 7) |
| seal | 2, 3, 7 |
| scrollband | 3, 4, 5 |
| ring r3 | 7 |

## 7. Pull requests

[#548](https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/pull/548) is the working branch; its one comment is the running list of CI reds and is updated, never doubled. 26 older drafts are open (#554, #550, #547, #546, #545, #544, #543, #541, #537, #534, #529, #524, #520, #518, #391, #390 to #384, #381, #369, #363, #334).
What each holds and what to do with it: [HISTORY](handover/HISTORY_2027-01-02.md), section 7. Most are wholly inside #548 and can be closed when that is in `main`; wanted by hand: #520 (a light version whose missing metal shows); to look at: #541.

## 8. Technical rulings (mine as lead; standing until measured otherwise)

**Stones and settings.** Open angle between holding points at most 150° (aim 145), measured metal edge to edge (`bare_arc_deg`,
`engine/cad/quality.py`). Long stones and outlines: holding points joined by lines, stone centre inside and at least 0.26 of the half width from
every line. At least three holding points for bead-set stones; two only beside a wall or channel. A heart held only at point and cleft is refused.
Smallest bead-set stone 0.6 mm; under 0.8 mm doubted. Claw floor for stones up to 1.6 mm: 0.53 mm (pool: settings#claw_diameter, grade A). Claws under
0.35 mm over the girdle refused. Stones are modelled in SET position, seat = girdle + 0.03 (to be measured on the training originals; if designers
draw it under the girdle, tell the lead first). Stone count from the photo is a must. An unmarked stone is not seated automatically. An unchecked
stone is an open line, never a pass. Stones under about 20 px: "size not proven by the photo". One bead chooser (`milp`), no second. `HOLE_PAST`
0.02 and the gate's 0.06 bead reach stay. V claws: slim folded wall, thin lips .3 to .5 mm, rounded corner .2 to .3; old point claws unchanged
until the new ones are shown better.

**Metal.** Lost body of 1 mm3 or more refused. Free thin wire refused only under 0.15 mm both ways, free all round and at least three times as long. Thin walls:
under a stone's seat they must be declared by the builder and are refused only below the designers' thinnest there (0.24 to 0.27 read on two rings);
elsewhere refused now. My starting point for small real webs: under 0.18 mm refused from 0.05 mm2 on; **no number before 04's table over our pieces
and the designers' files; no true designer file may be refused**. Openings aim 0.5, floor 0.4. Lettering's rounded tip 0.6. Blemish area 0.40 mm2. Hollow declared; non-ring hollow
not read = open line. Flow count: median of nine grid offsets a pose; from 8 up three more poses, the worst decides, limit 16. An open multirow shank (FF-11) stays refused.
Every deciding check reads the LAST mesh (the exported STL). Never change the form to please a check; casting rounding only 0.15 to 0.3 mm; the 5° facet bar stays.

**Photo and likeness.** Photo wins over a designer's file. Measured comparison (not eyes alone) is a must; the camera score is computed at hand-over on the final mesh
and the original photo. Floor: warn .25, fail .18; `dark_share` .40. A check that cannot separate true from false parts only warns: a true piece may never
be falsely accused. An open camera line starts work, it is not an end; whether a camera can be proven is known at intake, before payment. Ring width and thickness are the
builder's decision inside the measured range, workshop floor and weight class, never a question to the customer; the sheet says "chosen, not read".

**Judging.** Every remark of any judge is settled, never outvoted. Closing step: for each remark the change and a before/after measure; the closing judge sees only that
spot: GONE, STILL THERE, NEW FAULT. Fresh readers when all are closed. Twice STILL THERE = build it another way; four times = held, alert to us, never shown to the customer as failure.

**Sculpting.** Trace, masses in clay, fresh judges, detail, judge, metal. One form at a time, nothing else moves more than 0.1 mm. Smooth only the bare mass, before forms are laid;
folds with an edge radius; distance along the skin; planes where the light breaks in a line, domes where it rolls; compare in museum-fitted light beside the
old state. A sculpted head that skips `locks.finish` is refused.

**Links and wear.** Pitch on the joint line; `Piece.joints` stated by the builder, checked against a second, metal-only way within 1 mm; disagree = no pass. Limit ±1.5 mm bracelet,
±3 chain (ours holds 1.57). Ordered length = pulled straight with clasp. Open hook refused on bracelets unless the photo shows it. A cast hook opening under 20 N refused (20 N is our assumption, on the
open list). Springs: by declared state, see the newest state above. Jump rings that carry: soldered shut.

**Arabic lettering.** Dots, hamza and letters in direct contact (neck at least 0.8 wide, 0.3 deep), no stalks; hamza on its own foot; rear bar only without natural contact, at most 1.5 to 2 mm free,
0.9 wide, matt and set back; calm underside; edge deviation under 0.03 mm; rings directly on letter ends; name hangs level; 5 N sideways, 20 N along the chain. Readers get seven names they do not know and must read all.

**Round trip (#105).** Line 8: no patch over 0.15 mm2 more than 0.12 mm off. Line 9 frozen: no seen patch over 0.05 mm2 more than 0.07 mm off. Weight against a repaired COPY of the original (weld
0.01, loops under 1 mm, two ways within 0.5 %). No limit is moved after seeing a result. Pieces in this order: 011, 91, 5 (7), 50, 51, 20. Out: TAKIM 6 R, KOCANLi, TAKIM 6, EE1, EE2. Builder: Opus 5.6 session, anonymous folder,
`tools/round_trip.py --hide`, checkout without knowledge/exam, analysis/audit_2026-12-23 and git history.

**Knowledge.** Sources: A = measured by us, standard, patent, textbook, trade school, gem lab; B = maker's or caster's data sheet, named bench jeweller; C = forum, shop, own judgement (a range plus "ask the caster").
A sum is a calculation, say so. Count gaps only on NEW random questions, never the repaired ones. "Beside" splits into: the answer stands in the pool but is not brought (mend search and words) or is really missing (new sourced row). `ask` says NOT IN THE POOL first;
the agent answers fits: yes, beside, weak; no reply is a miss. Misses go to `<job>/misses.yaml`; over 3 % in one job is a line at the top of our report. Exam round 4 only when the count is at 3 % and the pool frozen.

**Time and cost.** No total limit (`LIMIT_SECONDS`, 'over_time' go). Limits per step and the hang guard stay, $25 and 400 turns a job stay. No estimate from fewer than five runs. A paid job never ends in a failure:
new session from the last kept state, alert to us.

### Rulings added since (30 December to 2 January)

**Wax first (#125).** Wax pattern: wall at least 0.40, filigree wire 0.30. Both ways stay possible: printed in wax, or wax injected in a rubber mould. Pattern file scale 1.000. No plan may depend on resin.
**Thin walls.** True walls (both faces within about 20 degrees) under 0.25 mm refused once they add up to 0.25 mm2; under 0.12 mm from 0.04 mm2; a stone's rim 0.20. A step that stands out less than it is thick is no wall
(LEDGE_SHARE 0.95). Judges use the same rule.
**Gaps.** Cast in place 0.30 (0.4 where there is room); between files 0.1 (`FIT_GAP`); solder gap at most 0.05; slits under 0.2 fill; open backs closer than 0.3 are joined; a blind hole deeper than twice its width is refused; drain 2.0 mm.
**Grains and detail.** Bead floor 18k 0.35, 21k 0.50, 22k 0.55; no pave in 22k under 1.0 mm stones. Detail after polishing at least 0.4 wide and 0.12 deep; polishing takes up to 0.2. Grain fields: soft neck (`granules.neck(d)`), sunk 0.4.
Pave stones: under 0.05 apart fails, 0.10 is noted, draw 0.15 (fancy 0.25). Coloured stones are 60 to 70 % deep, sapphires 65 to 80: never draw a brilliant's depth for them.
**Setting.** Set gold by `bench.claws.press`; lean share 0.02; a claw reaches a third over the girdle; a bare arc over 150 degrees is not held. A stone face on face with its bed is drawn grey: 0.01 mm of air cures it.
**Springs.** Strain as cast 0.11 %, cold worked 0.35 %, cast and age hardened 0.42 %; 21k 0.23 %. Box clasp tongue: 18k may be cast, 14k, 21k and 22k from cold-worked 0.5 mm sheet, laser soldered. Seam strength 350 MPa.
**Casting.** At most 16 feeders a casting. Comb teeth at least 1.0. A pendant hangs within 5 degrees (`pendant_hang.MAX_TILT_DEG`).
**Record of a finished piece** (`engine/bench/judging.py`): at least two readers of the whole piece in this very shape and no open WEAK, WRONG, MISSING or EXTRA. One of them has never seen it before: look that up first.
A remark is closed only by the judge who raised it, or by their written ACCEPT. Where two judges differ the stricter holds if the photo agrees.
**Signature.** Counts only after a fresh checkout without kept files makes the same files (sha256). Close-ups only from the signed file.
**Working guide (#131, #132).** No guessed figure: what has no source is printed as "see the maker's sheet"; an experienced worker signs shop practice. Hydrofluoric acid, cyanide and open acid mixing never as a routine step.
No piece of several parts is finished without its guide.

## 9. How to work here

**Environment of the cloud sessions** (make one named for this repository, limited network, package managers on):
- Setup script: `apt-get update -q >/dev/null; apt-get install -y -q --no-install-recommends bubblewrap >/dev/null; if [ -d jewelrycad-hybrid ]; then (cd jewelrycad-hybrid && uv sync && { [ -x render/.venv/bin/python ] || bash render/setup.sh; }); fi`
- Keys, saved by the founder in the environment's settings as network secrets, never in chat, and only when a step needs them: api.runpod.io, generativelanguage.googleapis.com, openapi.tripo3d.ai. None is needed for steps 1 to 10.
- Allowed sites: collectionapi.metmuseum.org images.metmuseum.org images2.metmuseum.org www.metmuseum.org api.vam.ac.uk collections.vam.ac.uk framemark.vam.ac.uk www.clevelandart.org openaccess-api.clevelandart.org openaccess-cdn.clevelandart.org
  www.britishmuseum.org thezay.org qm.org.qa moc.gov.ae artsandculture.google.com www.daftar.afikra.com en.wikipedia.org tr.wikipedia.org ar.wikipedia.org commons.wikimedia.org upload.wikimedia.org thumb.wikimedia.org
  4cs.gia.edu www.gia.edu www.ganoksin.com orchid.ganoksin.com www.santafesymposium.org www.stuller.com stuller.scene7.com www.cooksongold.com faq.cooksongold.com www.ottofrei.com www.halsteadbead.com argen.com legor.com www.morrisandwatson.com
  formlabs.com media.formlabs.com support.3dsystems.com enterprise.flashforge.com www.shapeways.com gemvision.com docs.mcneel.com www.riogrande.com jckonline.com www.jckonline.com jeweldipity.com thejewelleryroom.com www.honhojewelry.com
  www.usajewels.com www.brilliantearth.com www.whiteflash.com www.briangavindiamonds.com www.langantiques.com www.jewelersmutual.com www.jewellerybox.co.uk www.sheilafleet.com patents.google.com megep.meb.gov.tr hukukcularevi.com resmigazete.gov.tr
  www.legislation.gov.uk eur-lex.europa.eu www.ecfr.gov www.cpsc.gov www.hse.gov.uk www.osha.gov rest.runpod.io api.runpod.io openapi.tripo3d.ai tripo-data.rg1.data.tripo3d.com
- www.osha.gov, vam.ac.uk, moc.gov.ae, www.britishmuseum.org and www.riogrande.com refuse by themselves: leave them. Met pictures: `curl -L`, one a minute; a 429 means too fast.

**Tests.** No pytest: each test file is a script, run in its own folder with `.venv/bin/python -P`:
`engine/`: `PYTHONPATH=$PWD`; `engine/cad`, `engine/bench`: `PYTHONPATH=..`; `engine/bench/part_library`: `PYTHONPATH=../..`; `tools/`: from the root, `PYTHONPATH=engine` without `-P`. In a second worktree also
`JEWELRY_BPY_PYTHON=<main tree>/render/.venv/bin/python`. Never `import bpy` in `engine/`. `lead_handover/tools/many.sh TREE file...` runs them three at a time.
- **After every merge** (minutes): tools/ test_docs_current, test_knowledge_agrees, test_knowledge_one_number, test_workflows, test_ci_shards, test_image_sources, test_undefined_names, test_shown_calls, test_findings_fixed, test_sign_record,
  test_proof_run, test_final_run, test_workshop_steps; engine/ test_upright, test_know, test_know_design, test_knowledge_pages, test_ornament, test_kinds_edge, test_bench_finished, test_handover_fields; bench/ test_quick_check, test_sign_off_written, test_solids, test_setter.
- **After a change of knowledge:** test_wax always, tools/test_pool_gaps and tools/test_knowledge_maps (20 minutes each), test_bench_brief (15).
- **After a change of walls, shells or castability:** test_true_walls, test_inlays_pair, test_shells, test_thickness_memory, test_castability, test_verify, test_thin_patch, test_seat_detect, bench/test_crevices, cad/test_reading_heads, tools/test_launch_gate.
- **After a change of light versions:** test_core_scoop and test_jeweller_c, both; test_lighten, test_lighter_metal.
- **Alone, for memory:** test_bracelet_chain (up to 12 GB), test_sign_off_complete, test_gallery, cad/test_bangle_signoff, cad/test_box_clasp_signoff, every sign-off of a large piece; the sunflower takes 10 GB. The machine has 4 cores and about 15 GB. One heavy job at a time; it is the long job that gets killed.
- New test files need seconds in `analysis/ci/timings.json` (shard limit 900, one file 1500). A test red only on GitHub: set `NPY_DISABLE_CPU_FEATURES="X86_V4 AVX512_ICL AVX512_SPR" OPENBLAS_CORETYPE=Haswell NUMBA_CPU_NAME=haswell`.

**Lists that must be kept:** a new `engine/bench` module in `agent/brief_map.yaml`; a picture in `tools/image_sources.tsv` (tabs); a practice piece's photo link in its `photo.yaml`; new fields of `Piece` or `Order` through `engine/jeweller/handover.py`;
knowledge maps need `for` and `asked`; grade C rows an entry in `knowledge/open_questions.yaml`; answers over 48 words a `short:`.

**GitHub.** `gh api` only. CI is started by hand: `gh api -X POST repos/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/actions/workflows/ci.yml/dispatches -f ref=claude/eloquent-mccarthy-i5h0l3`; a new start cancels the running one, so only the lead starts it. 80 shards,
about 3 hours. `self-checks` red is only the summary. `main` is protected: check `self-checks`, squash only, the head branch is deleted after a merge.

**Sub sessions.** `create_session` with the model named; 15 or so run at once, more wait. Own branch each (`claude/<name>`), short orders with the pass mark; they report by `send_message`; the lead alone merges and pushes the working branch.
Messages get lost now and then: ask for one line of receipt on a long list. Archive what is idle. A session's "all green" can miss a file: run the key tests yourself. Every builder shows close-ups beside the photo BEFORE a long signing; look at round stones, rims, lips, feet and the back.

**Recording a finished piece.** Cards as lines `GRADE | main or minor | element | photo | build`, last `WORST: ...`; then `tools/sign_record.py card`, `judging.settle(...)` for accepted lines, `judging.open_remarks` must be empty. Examples: `lead_handover/recording_examples/`.

**Photos and releases.** Photos of known-set pieces: release `gate-meshes`, `<piece>.input.png` only. `training-data-v1`: `training_originals.zip` may be opened and measured; `training_designer_stl.zip` is for the round trip only; `holdout_targets.zip` never.

## 10. Mistakes already made; do not make them again

1. Two judges were sent a piece they had read before. Look up who has read it first.
2. Messages or whole lists that never arrived were noticed hours later. Ask for receipt.
3. Signatures were given on files made with older in-between files. Fresh checkout only.
4. Close-ups came from another build than the signed one.
5. One session ran two heavy jobs at once; the signing was killed after an hour.
6. A mend in one place made another test red (light versions: `test_core_scoop` against `test_jeweller_c`). Run both.
7. Thin gold, flaps between grains, washed-out corners and crumbs passed all checks until somebody looked at the gold close up.
8. Orders such as "firmer edges" made faces hard: say what to measure.
9. Tests were written with two cases that tripled a file's time over the limit: time every test.
10. Founder was told "a bit deeper, sort some out" about sapphires that mostly would not fit. Check a figure before saying it.
11. December's list: [HISTORY](handover/HISTORY_2027-01-02.md), section 10.

## 11. What stays behind with the old account

| What | What to do |
|---|---|
| Sub sessions | not needed: branches, `NEXT.md` and cards are the record. All are closed; nothing runs any more |
| Memories, lead's tools, judges' cards, all messages of the founder | in `lead_handover/` (private) |
| The founder's 13 test photos | 2 rings in `test_photos/` (private); ask for the other 11 only at step 13 |
| Keys (Runpod, Google, Tripo) | the founder saves them in the new environment when a step needs them |
| Signed STL and 3DM files | made again by one command a piece |
| Scheduled check-ins, watching of #548 | the new lead subscribes to #548 again |

## 12. Open with the founder

Nothing here stops the work. Ask one thing at a time, when its turn comes.

| Question | Why |
|---|---|
| Someone who reads old Arabic calligraphy, for the seal met453205 | 16 short questions on a picture sheet; the seal is not signed before |
| Was the panther ring their designer's own, or made after a brand's ring? | untouched until known |
| The open job in `lead_handover/README.md` | details there |
| Brands' written permission | they ask for it when the app is done (#126) |
| The 11 other test photos | step 13 |
| Closing the old pull requests | after `main` |
