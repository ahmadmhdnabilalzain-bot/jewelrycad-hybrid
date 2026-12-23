# Handover: start here

**Last refreshed: 2026-12-23 19:29 UTC.** Refreshed every 30 minutes while the coordinating session runs (ledger #89).
Written so that a new Claude, on any account, goes on without asking the founder anything again.

**When the founder opens a session** (ledger #119): say how many questions the agent could not answer from the knowledge pool are open in
`knowledge/open_questions.yaml` (once merged; `tools/pool_gaps.py --list`), and start closing them together, worst first.

Read in this order: this page, [handover/CHAT.md](handover/CHAT.md) (every message of the founder, word for word, and what
came of it), [FOUNDER_INSTRUCTIONS.md](FOUNDER_INSTRUCTIONS.md) (the ledger, #1 to #119),
[analysis/proof_plan/README.md](analysis/proof_plan/README.md) (the plan of record), [agent/README.md](agent/README.md).
[CHECKPOINT.md](CHECKPOINT.md) and [PLAN.md](PLAN.md) are older and only history where they disagree with this page.

**Current work since 2026-12-23 (new account): branch `claude/eloquent-mccarthy-i5h0l3`**
([#548](https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/pull/548), draft into `claude/sharp-shannon-jeh74i`,
which is [#391](https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/pull/391), draft into `main`). `main` is far behind.
It holds #391 plus the work of 13 session branches that were not merged yet. Not taken: #520 (its author says not yet) and
#541 (conflicts).

**What runs now:** a line-by-line audit in 14 sessions, one slice each: [the brief](analysis/audit_2026-12-23/BRIEF.md) and
[the slices](analysis/audit_2026-12-23/slices.json). Each pushes `analysis/audit_2026-12-23/findings/<slice>.yaml` on its
branch `claude/audit-<slice>` (exact names: `git ls-remote origin 'claude/audit-*'`). Then: check the worst findings, rank
them, write the plan in `analysis/audit_2026-12-23/README.md`, send the fixes to the same sessions, review, merge.

**First diagnosis, before the findings:** the agent (`engine/jeweller`) has never run live; the web app and the workflows
still start the older pipeline, not the agent; the first shape of sculpted pieces is wrong (88 of 96 reader misses are shape,
count, place or depth); no never-seen photo passed within the hour.


**Audit so far (2026-12-23 06:55 UTC): all 14 slices merged in `analysis/audit_2026-12-23/findings/`** (12 finishes its test run).
Fix sessions, each on its own `claude/audit-NN-*` branch and its own files: 02 forms fitted to the photo, 03 pave and camera, 04 castable check,
05 stones held and claws at every size, 07 clasps, brooch, locket, 08 seats, 10 the "same piece" rule, 12 exam, CI, README, 13 the app
(no payments), 14 verdict tied to the shape; 06 thin work in the general body; 01 the agent
itself (a stone crashed the hand-over; a measured likeness to the photo), 09 the join from the app to the agent
([app_to_agent.md](analysis/audit_2026-12-23/app_to_agent.md)). Row 50 of the founder's list holds there: a piece that cannot be made
yet is "being finalized" for the customer and an urgent alert for us, never a refusal.
Blender's modelling tools are merged (`bench.blender`, page `agent/skills/blender.md`): good for leaves, curls and cords; heads stay with
`bench.forms`. That session now builds scrolls and layered leaves on `claude/blender-skills`.
**Closing round since 09:55 UTC (#105):** every session ends its open step, pushes by 10:30 UTC and writes a `status:` line per finding in its findings yaml. Session 12 merges
the CAD and bench branches, session 28 the agent, app, judge and master-bench ones; the lead publishes. Then the round-trip test on the 11 reserved designer files. Knowledge pool: #106, `claude/knowledge-pool`.

**10:05 UTC:** RJ-04 done: 56 blind cases, 14 of 14 true pieces accepted, 39 of 42 coarse planted faults caught (fine faults untested). RJ-03 had no owner and is now with session 10; RJ-06 was
built twice (10 and fix 27), 10 keeps one. Knowledge: baseline 54 of 140 right, 37 buried, 49 missing; the improver works on `claude/knowledge-pool`, an independent examiner on `claude/knowledge-examiner`.
05's retention rule (no stone with more than 190 degrees free) reds builders: 05 plan.py, 21 bench/pave + sculpt_pave + band_field, 22 reading_heads + shank_star + shank_designs. WB-14 is dropped, everything about payment is parked (#107).

**10:20 UTC, knowledge (#106):** the independent examiner's round 1 says NO: 208 of 307 marks, 12 of 60 cases in full, 6 cases led to a wrong piece (`claude/knowledge-examiner`, `knowledge_exam.md`). Three
sessions mend it: `claude/knowledge-pool` (wrong lines, contradictions, search; integrates), `claude/knowledge-design`, `claude/knowledge-craft`; then round 2 with new sealed cases. Web session 13 is archived
at f184cb2d; wake it when 07 has pushed the brooch, cufflinks and tie bar rows.

**10:27 UTC, closing round, newest hashes:** fix 22 ab0da6a, fix 26 637902a, fix 27 0217150e, fix 29 26c596f7 (archived; session 11 owns `bench.detail`), fix 30 d397094, 03 b8995fd1, C 4c39a7d9, B c036d949 (head NOT passed; `mass()` ordered),
fix 28 integration ab701f77. Known reds: `test_plan` H3 end stones (05), `test_job:407` (08, PR 554), `test_quick_check:98` (04). Group 6 = `c812816d`, tests running in the lead's worktree and in session 12.

**10:36 UTC:** group 6 to publish = `c812816d` + `3491f3b9` (one test import) once green. Group 8 (session 12): 02 5c64ad32, 03 b9b60793, 04 8e89bc2e, 07 f9aedb0b, 08 bbd21b7, C 4c39a7d9, fix 24 ONLY commit 46f54efb; waits for 05, 06, 11, 21, 22, 23.
Group 7 (session 28): 01 05eefe83 (no hand-over without the brief and its pages opened, `knowledge.json`), 09 ab6141a, 30 d397094, B, D e05e2c7, shape map 5f6796b (off by default); waits for 10 (with 26, 27) and E. Group 6 alone refuses straight chain bracelets: never ship without 04.
Next steps ordered beside the merge: `bench.start` for more kinds (02, `claude/bench-start-kinds`; today only a plain band with an openwork head), shoulders and split shank (06), cufflinks and tie bar (07), `mass()` in the clay (B), crisp edges (11: ours .43 to .64, the designer 1.00), third bead (08),
render time and "a job keeps its STL when pictures run out of time" (26), sizes traced to a source (01), `tools/round_trip.py` (D).

**11:05 UTC:** group 6 = `3491f3b9` + 08's mend of five pave stones held by two beads (test_seat_detect, SP-09); 30 of the lead's 31 tests done, 29 green; test_fine_detail green, test_texture_geometry running (shape map session).
Group 8 (session 12) = `b514ee0a`, untested: also 04 36734efa (open back first, then 2.5 mm vents), fix 22 a7d77a51 (row heads: four points a stone); still to take 03 bf7039ec, 06 e090b538 and fix 23 a7967a99 if final, 05, 11, 21, 08's mend.
Then group 7 (28, 00b5d694) onto group 8, then the whole suite ONCE on that tip, sharded. No earlier sign-off counts: the first old piece signed again (N5) failed, its size was never measured.
Found: outline overlap is not likeness (02: stud .75 outline but .54 side; pendant .96 but .18, its 35 degree lean unread), so depth and tilt come before new kinds; our ring is heavier because the designer hollows the back (D builds the house rule
`hollow_back`); soft edges come from the carving's 0.10 mm blend (11). Auto camera refuses below .95 overlap, so real photos need the agent's hand marks (24). Stones: hand marks place 38 of 38, but white stone sizes are up to 26 % off (03).
Knowledge pool 99344942 (design 572f5eb5 to follow): the brief must carry the ten deciding facts, then examiner round 2. An Opus sculptor tries five hair locks (`claude/opus-sculptor`).

**13:15 UTC, change of plan:** group 6 is NOT published alone. Measured on `bc5fc7bb`: four of the five stone tests and `test_nonring` (90 min) green, `test_seat_detect` red (5 of 93 stones on two beads). Groups 6, 7 and 8 land as ONE tip with 08's bead layout as its last commit.
Group 8 = `38f7740f` (session 12; contains group 6 without SP-09; red: four pave tests and `test_jeweller_handover`, for which 23 mends the ring fixture). Group 7 (session 28) d2ca59db plus 30 bdf2606e or its next hash; its four clashes with group 8 are settled in a trial.
08 = 8ee85bb (WIP): red in `test_seat_detect` (job row) and `parts.pave_drop` (one stone; 21 has it); its `surface_pave` must report `left_out_at`. 05 = c2eb527; the one hold rule (`quality.bare_arc_deg`, 150 degrees) comes right after the merge, with the builders it finds short.
`test_nonring` needs up to 90 min: final_run's limit goes to 3 h, for CI it is split in five files (51 checks kept).
Round trip (#105): six fair pieces, in this order: 011, 91, 5 (7), 50, 51, 20 (EE1, EE2, TAKIM 6, TAKIM 6 R, KOCANLi are out: our tools hold their sizes). Pass mark: line 3 patch limit 0.25 mm; a ring is given its inner diameter, the others one length a customer knows. `compare` refuses a build that does not say what was hidden.
Knowledge: `1703983a` frozen, examiner round 3 runs on it; next pool hash b0cc124b. 01 wires the forced search at each part's gate.
Stone sizes: right within 1.7 % from 100 px across; below that the agent asks for a closer photo, else the sheet says "estimated". Blind set 16 of 16 ranges right but 52 of 68 not readable: 03 calibrates each setting on 4000 px pictures.
Judges on fine faults: thirty cases (9be7ec9c), two Opus readers created (`claude/reader-fine-1`, `-2`); the account's limit of sessions at once held them back: wake them with one message, never create them again. The key is with the lead only.

**13:45 UTC:** still ONE tip for groups 6, 7, 8. Group 8 = `f5b637e8` (session 12; + 23 8d6de54d, 06 df624ce8, 22 527cb445). Still to come: 22's commit that takes its claw cap out again, 05 c2eb527 or newer, 07's `element_metal` mend, 11 after its sawtooth mend, C's gallery part, 23's follow-up,
08's layout last (red: the job row of `test_seat_detect`, `pave_held` dome and pear; about 14:20). Group 7 (28) merges again from d2ca59db, `test_jeweller` red: take the camera fixture from 24. 12 makes a trial merge of all as soon as 28 pushes. 05's 150 degree limit comes right AFTER the merge with the builders it finds short.
**Corrected rule:** claw and bead stock may stand above the stone's table in a casting file (the designer's stand 0.67 to 1.27 mm over); only the finished look has none. The spec sheet says "cut after setting".
**Open holes in the sign-off:** a 0.38 mm wall passed (04, first in line); a free wire under 0.15 mm (04: thin in both directions, free all round, three times as long as thick; must leave all 11 designer training files as they are); a missing stone count passes in silence (06 makes it a must); a ripple on a plain band (planted, open).
The flow count of `castable` moves on 5 micron offsets of 91.stl (10 to 26, limit 16): 27 finds out whether the offset or the measure is at fault; no limit changes.
Stone sizes (03): ranges frozen before the blind set: from 100 px, prong 0.91 to 1.06, shared prong 0.93 to 1.05, all else 0.784 to 1.222; no gate, the agent picks sizes that fit the layout and the sheet lists "stones to buy". Smallest bead-set stone 0.6 mm (02).
Sculptor: 8d9d456 is superseded; a new build with 12.4 mm heads runs; judge `session_013JoX2efuHDxfe5RR9Hm5te` waits for its sheet. B a4d62f7f: teeth gone, but fold edges wobble along their length (measure and cause ordered).
Openwork against the designer (ac4d37bb, `analysis/standard/regions.md`): rg193 lattice and rg230 spray fall short, C builds one repeated cell; neck10010 is 39.1 mm against 27.5, no owner yet. Session E is archived; its thinnest-wall measure is open (needs 04's ray measure).
**Photos, answered (#112):** the repo stays public, the 232 photos without a recorded licence stay until the work with them is fully done, then they go. Do not ask again. `claude/guards` may merge once it lists them as "kept until done (#112)".
Knowledge exam round 3 began only at 13:43 (no free place before); 19 repeated cases are being replaced, so its first result is partial. Places for sessions are the bottleneck: after every wake-up check that the session is RUNNING. Pictures: 11 in 14 min (simple), 20 (pave), 39 (lattice); window 75 min, files first (26).
Arabic cut-outs: second sheet clean, spikes under 0.6 mm to be rounded, then two blind readers. Round trip: D 59f38a01, four planted faults running. Design time and cost: #110, #111; fix 30 makes the time table.

**The bar (#96): better than a senior designer on MatrixGold.** The fixes alone do not reach it; the way there is
[MASTER_BENCH.md](analysis/audit_2026-12-23/MASTER_BENCH.md), four sessions on it since 2026-12-23 06:42 UTC, then a pilot on `panther` and `scrollband` (#98).
Merged since 07:00: head to head tool with a practice class, clasps and pins (07), the app that starts a stopped run again and never shows a failed
page (13), the "same piece" rule that takes no unseen main element (10: CB07 and CB13 lose their yes, CB03, CB18, CB21 must be read again), the
general body that claims only what was measured (06), seats and claws of fancy cuts (08), the live bench (a changed part beside the photo in 3 to
9 s), the outline of the build laid over the photo's before any reader (01), library parts (granules, rope wire), and the way back from the agent to
the app (09, not switched on). In work: 04 (its hollow rule is now checked on 39 designer files; full run pending), 05, the sculpting surface with the
panther head, the designers' files as the agent's standard of a good STL (#100). No more designer files exist: do not ask.
Pictures: 505 s a view at 3000 px and 854 s at 4000 px on 4 cores, 16 views a version: far over the hour. 09 looks for the fastest setting first;
renting a GPU is the founder's decision, with a price.
**Until 04 is merged and every piece signed again, no earlier "castable" is to be trusted or sent to a caster.** Main gap: no path from
a new photo to a build; every `build.py` was written by hand from one photo, and no piece was finished within the hour.

**11:45 UTC:** group 6 = `eada93d0` is HELD: 08's rule of three beads leaves out too many stones on small fields (17 of 24 in `test_escalate`, `test_petals` too); 08 mends the layout on top of it, tests unchanged. Everything else in it is green; `test_job` and `test_nonring` still run.
Group 8 (session 12) takes C 84048d2e, 11 8231c82, 03 bbe3fca9, 04 74eacac0; waits for 05 with fix 21 (6af47999) and fix 22 as one layout, and for 23. fix 22's branch was rewritten (a1b64c85): never merge b33ed80b, 0104a2a6 or 725004d1. Group 7 (session 28, 089ec674) takes 01 6fe5ffe,
30 ef801ce, 09 d026f5eb; waits for 10 and for 04 on `test_jeweller:441` (does the lightened ring really pass, or is the check too soft?). Whole suite once on the final tip: `analysis/ci/final_run.py` (cdfb83b3), ten machines, about an hour.
New: ledger #108 (not a single mistake): 04 builds a fault bank, every known fault planted, all must be caught. `claude/guards` (222c812e: every image has a source line, every "fixed" finding a test) waits for the founder's answer on pictures without a recorded source.
Found: rg230 lost its collet in silence (23 mends the pattern everywhere); white stone sizes 11 % off, target 5 (03, fresh blind set next); lion head half way by crest-led locks (`claude/opus-sculptor`), B makes that lock the one tool. Examiner round 2 runs. 19 source sites and the Met are allowed in the environment.

**12:10 UTC:** group 6 (`eada93d0`) still HELD for 08's layout; cause found by fix 21: a drop of close pairs before the beads are laid. 25 of its tests done, 23 green, the two known red; `test_nonring` runs.
Group 8 = `21c9e0ef` (red: `test_pave_groups`, session 12 looks for the merge that broke it); still to come: 05's joint hash with 469e608c (21 and 22; about 12:45), 08, 23, 07 ee669727 (cufflinks, tie bar), C f89f76da after its rosette is mended, 02 7f1525f5.
Group 7 = `792b25eb` + 01 efd9114 or newer, 09 e103933f, 10 21c878c (a new hash comes: its picture gate refuses a correct flat pendant), 30 c52a35f3, E 41906635, 27 35f063e4, B d9966ee2, D 8af22260. Known red: `test_jeweller:441`, fix 30's 12e69c6b thins the printer measure (5.03 to 4.95 on the same file).
**Knowledge, examiner round 2 (3858cc9): NO, 64 % on unseen cases, brief alone 32 %.** Round 3: pool (integrates, about 13:05), design, craft; 01 builds "every part of the photo gets its searches, or no hand-over". Sealed cases of two writers wait with the examiner (session_013JoX2esZ17GFE5R5S5s3AL): send it ONE frozen hash; do not read its cases. Bar: 95 %, no wrong answer.
**Round trip (#105):** pass mark agreed before any run (seven lines, D's `round_trip_pass_mark.md`). Must be merged first: fix 30's list of files the agent may not read (its `read`, `ask` and `brief` DO reach analysis/, where about 20 pages show the reserved pieces).
Rule for holding: open arc under 180 degrees by mechanics, 150 until 05, 23 and E's measurement of the designer's files give one number. Pictures: eleven in 866 s on 4 cores for a simple ring (26, 73c8b35), a heavy piece is being timed. The designer does not hollow with honeycomb; channel only under masses over 2 mm, thin bands with comfort fit (D).

**12:45 UTC:** group 6 goes out WITHOUT 08's bead layout: publish `bc5fc7bb` (in the lead's `wt5`) once `test_escalate` and `test_seat_detect` are green there; `eada93d0` is dropped. 08's merged layout is RED (fbcf3a1, tip of
`claude/audit-08-seats-pave`: never merge; last green 18205cb): one sunk stone of 9 %, the job-path row of `test_seat_detect`, and two stones of the wave field open at 194 and 296 degrees (fix 21 mends that part as a patch to 08; both report 13:15). SP-09 stays open and lands as the last commit.
Group 8 = `e6348dd5` (+ 05 20c64182 with 21 and 22, 22 67fd3a5e, 23 48327b8, 04 cdeb16e3, 02 085ccfc4, 07 417c0dde, 06 179a1c08). Red: pave tests until 08; `test_jeweller_handover` (23 states `element_metal` in the ring fixture); a shard 2 s too long. 03 stays at 4c6332d3.
Group 7 (28) starts again from `792b25eb`: 30 2537fcdb (dilution mended), 09 e103933f, E 41906635, 27 35f063e4, 26 73c8b35, B 242837e5 or 2908b10e, D 83baa4c0, 01 and 10 when their hashes come.
Findings: three machines with the runner of `claude/findings-table` (56d029c3 or newer; a "no" from before is not real). Knowledge pool freezes 12:55 for examiner round 3 (design d02a5955 final; rows known only from a search preview print UNCONFIRMED).
**Stone sizes from phone-like pictures FAIL** (03 f367c0f4: real pieces median 8.4 %, worst 41 %, the shown range right in 15 of 25): the tool must say "not readable" and ask; bar 95 of 100 ranges on a new blind set. Lion head: `locks.finish` (B 2908b10e) takes 415 jagged teeth to 1; sign_off must refuse a sculpted
piece that skipped it. Library (C 514f772d, 15 parts) waits for four mends and one sheet. Arabic cut-out names wait: dots must touch their letters, no pins, two blind readers.

**17:55 UTC:** first tip is in (`543759db`; web tests 118 of 118; `tools/test_launch_gate_c.py` runs again alone, its first run hit a time limit with every printed check ok).
Second tip (28, `claude/fix-28-proof-run`, `6e7e41c7`): waits for a ray check that refuses a lightened band under the wall floor, and `test_jeweller`; then 30's `f96d1d7d` (a refused scoop is cut again finer).
Third tip (about 20:30): newest since 17:32 are 11 `0daccb3f` (suites run again), 08 `4c240554`, 02 `1f3b0d48` (not frozen), 24 `089c95b3`, workshop `85a1f45` (final, into the pool). NOT yet: gaps B `3616a09` (corner claws like sticks, foot in the air, 0.09 mm slivers under the light hole), gaps A `b540fd6`, 10 `176e980f` (photo gate refuses 15 clear photos; becomes a check per part).
Measured: from one photo, within 3 %: stone 16 of 20, band width 10 of 20, thickness 3 of 20, so the builder chooses thickness inside a range and the sheet says so. A wrong stone size: claws from 3 %, bezel 5 %, 27 of 37 pavé stones not checked (03's seat record closes it). A part 5 % too big is not seen by the camera score (24 tries a signed edge measure).
The wall check does not see a hollow from the inside (reads 1.256 for a real 0.72): 04 mends it. Gaps A was refused the designer files in `training_originals.zip` by its permission check: only the founder can allow it, by typing in that session; do not work round it.

**18:25 UTC:** the second tip is `23814dd1` (`claude/fix-28-proof-run`): merged without conflict in the lead's worktree, tests running (lead 78 files, 23 passed so far; session 12 the job and picture tests; 28 `test_jeweller`). Then published to the work branch.
It refuses a lighter band whose metal over the scoop is under the floor. A band of 21.0 x 1.3 mm gets no lighter version: the customer must see one weight before paying (30). After it 28 takes 30's `17cc038d` (memory, two readers), 01, the pool.
**Third tip, newest:** 02 `405a5d36` (frozen; its conflict solution with tip 1 and page lines follow), 05 not final (bead chooser, holding rule also for long stones; a heart needs both lobes held; seven real fields left), 08 waits for 05, 06 b7004b53 + 058d692e,
26 68be5ed, 24 19c4a518 (when green), 03 about 20:30, gaps C 63f4ad3 + acb8c1c (when green), knowledge workshop d81bba9 (session closed, merged by the pool). The other hashes stand in the entries above.
**Found:** the link bracelet glbr0031 is about 172.6 mm long, ordered 180, and was signed: the pitch was laid outside the joint line and the ruler measured along a similar wrong line. Gaps C builds the ruler through the joints, a second way from the metal and a list of all linked pieces; the bracelet is rebuilt after the third tip.
The stricter holding rule refuses 25 stones of H5 and 5 of rg173: work list of the rebuild. Marbled wires came from slivers in `wires.solid`, mended in the shared tool (B), hash to follow.
**Round trip:** a ring built from a drawing alone by a second session passes lines 8 and 9 with no patch at all, so another kernel or facets don't trip the mark. It does not show that a build from a picture passes. An original with open edges is closed on a copy for weighing only.
**Sculpting:** griffin b9a61a4 seen by the lead, a big step; brows, lids, lower lip, locks and bags go back, then two new judges. Ram: new pictures awaited.
**Knowledge:** 59 decision rows (29 still on a weak source). New rule #119: no question without an answer. Every job lists its misses (01), a sweep finds holes first (masters), the pool closes them with a test. Freeze about 20:00, then exam round 4.
**Founder** typed the go-ahead for `training_originals.zip` in the surfaces session at 18:14; it measures the designer's files now. Blind test of the size reader on five pictures (24 gives, 02 reads) is running. Nothing waits for the founder.

**18:57 UTC:** second tip: `test_jeweller` 42/42 (28); lead's files 51 green, three things mended on the way and not yet published: `bench/pair.py` still called the draft the old way, so every
earring draft with its own parts crashed in the published first tip (its test was in nobody's list; the fix is 03's `5f8340af`); four clay tests were written and never called (`tools/test_ci_shards.py` found it); one stood-in check left no sizes behind.
**Lesson:** a list of "files the change can affect" missed one. The whole suite on the final tip stays a must.
**Knowledge gap, first number (masters, `tools/pool_sweep.py`, `cb2216e`): 38.7 % (within 10) of the agent's questions get an answer beside the point, 50.6 % rest on a weak source.** The founder's mark is 3 %, overall and per kind. Worst: casting and metal, thickness,
weight and size by kind; being filled. Then a new random sample, never the repaired one. `knowledge/open_questions.yaml` is on `claude/knowledge-pool` since `1f658a0d` with 47 rows. No freeze before the number is right.
**Thin spots:** rg193 was signed castable with patches of 0.16 mm and only a note "the factory may refuse it". With no refunds that may not pass: 04 finds out what decides, then the rule gets stricter.
**Surfaces (gaps A `27ce9bba`):** from a designer's file our surfaces match within 0.05 mm at worst, from a photo they are 0.8 to 2.5 mm off: the reading is the limit, not the tool.
Third tip, newest: 27 3c6578f4 (final), 06 1392fe1e, 10 8f4ff32f (close step for remarks), 24 19c4a518 (green), gaps C 990780b7, gaps A 27ce9bba, 11 0daccb3f, 08 5af53f95 and 05 a27b7da7 (05 final about 20:25), 03 5f8340af. Heads: griffin 60ae1e0 and ram 29e4480 seen, both one more round, then two new judges each.

**19:29 UTC:** second tip: 12's 21 files green, lead's 61 green (three red ones were faults in fixtures and lists, mended). 17 files left with 12, then it is published. The lead also runs about 200 files that stood in nobody's list. `tools/test_launch_gate_c.py`
is NOT RUN: cut at two hours after eight full customer renders; 12 makes the test render small without changing the product.
**Heads:** ram `b9d3f68` and griffin `fb9b56f` each went to two new Opus judges: MEND FIRST four times, "outline right, planes and edges melted". **Cause measured by sculptor 3:** smoothing passes after the forms are laid (a .3 mm ledge falls from 83 to 37 degrees) and
forms that are bell-shaped (never steeper than 23 degrees); locks thin because distance was measured through space, not along the skin. Mended in `clay.py` by session B (smooth only the bare mass, a fold with a real edge, distance along the skin); one merged list per head.
**Knowledge pool:** `ask` says NOT IN THE POOL (`121e1994`; 3 of 15 still slipped through, so the agent must also answer "fits: yes / beside / weak") and writes the miss into `<job>/misses.yaml` (01: `80650a5f`, `d92d3bd2`), which `tools/pool_gaps.py` lists. The 38.7 % is being worked off; no new number yet.
**No hour limit:** 30 `b6ee6c88`, first part. **Arabic name pendants:** `8c891a89` not good enough (stalks, bars, scalloped underside); redone with letters and dots in direct contact, about 21:00.
Third tip, new: 04 9cba76cd, gaps A 98a25e8c + 0423a872 (Patch, FlowAlongSrf), D 991eebae (final), 10 1bf67f73, 06 e5d0e183. Closed: 11, D. A stray branch `claude/eloquent-mccarthy-i5h0l3-tip2` was pushed by the lead by mistake; it can't be deleted from here; nothing uses it.

## 1. The goal

One photo of **any** jewelry becomes a **castable, checked gold STL**, plus 3DM and spec sheet, within **three hours at most**, with an estimate given beforehand (#110), at the
level of the best luxury houses. Prove it, do not claim it: 60 sealed never-seen photos with zero failures.

In the end an **agent through the API** ("an agent with api using opus 5.6") does the whole conversion alone, on a permanent rented machine with
Blender and every tool, using only what is in this repo. The work sessions build its tools, knowledge and proof.

**Only castable STLs count as progress.** Tests, tools and nice pictures do not.

## 2. The founder's standing rules

| Rule | Ledger |
|---|---|
| Any jewelry, not only rings; the bar is luxury and sculptural work, simple pieces do not count | #74, #80 |
| At most three hours per design, estimated beforehand; #72 said one hour | #110 |
| Exact weight as cast; always two options, standard and lightweight | #81 |
| "Castable" always names the machines: which of ten printers and ten casting machines | #82 |
| A plan for setting stones before or after casting; zirconia is the default | #83 |
| The API agent is not run until it is proven strong enough | #79 |
| No Claude API until the app is fully working: Claude sessions design and judge instead | #95 |
| Everything the agent needs is in the repo, organised, each fact with its source, so it never has to invent | #84 |
| The app later has nobody beside it: the setup must work alone | #85 |
| The agent works like a senior designer with a knowledge pool: recognises the item, gets its rules, keeps the design | #86 |
| Plan for the target, do not just keep moving | #77 |
| No runs (GitHub workflows, launch gate, rented machines, paid calls) until the audit's fixes are fully applied; then each paid step only after a price and a yes. Offline tests in the sessions are fine | #71 |
| Workflows start by hand only, on GitHub's own runners | #63, #68 |
| The repo stays public, no private repo for the brand pieces; so no customer data, photo, order or key ever goes in here | #73, #87 |
| Work in parallel cloud sessions, up to 20 ("use sonnet 5.6 for the sub sessions"), not subagents | #76 |
| Never pause, stop or touch the founder's other projects, sessions or rented machines | chat 02:02 |
| Runpod may be used: say the price per hour first, wait for a yes | #78 |
| This handover every 30 minutes, detailed, with the chat | #89 |

Never without the founder's own yes: merging into `main`, spending money, publishing the brand build files, deleting or moving
releases, closing their old pull requests.

How to answer them: short, plain words, the result first, honest about what is not proven. When they are away, keep going.

## 3. Where it stands

**The count by today's rules is 0** (07:45 UTC): no verdict below is tied to the signed shape, and castable is not to be trusted before 04 and
05. The tables below are the older records; what is missing, ranked: [the audit's README](analysis/audit_2026-12-23/README.md).

**Nano Banana 3 (09:35 UTC, #102 to #104):** reads the shape of the visible side from one photo, same angle; tested on six photos, method and
numbers in [nano_banana_shape.md](analysis/audit_2026-12-23/nano_banana_shape.md). The founder said "Build it in" (09:40 UTC): a session builds it on `claude/shape-map`.

**Sessions since 08:55 UTC** (30 at once is the platform's ceiling, ledger #101): slices 01 to 14, Blender, master bench A to E as before; new:
`fix-21` pave field, `fix-22` row heads, `fix-23` checks at hand-over (CS-03, CC-06), `fix-24` general body (FF-03, 06, 07), `fix-26` pictures,
`fix-27` reader answers, `fix-29` fine-detail reader, `fix-30` examples and gates. Merging and testing: session 12 (castable, seats, pieces) on
`claude/audit-12-tools-docs`, session 28 (agent, master bench, web) on `claude/fix-28-proof-run`. A: retired path. E: galleries, filigree.
07: brooch order, anklet, cufflinks, tie bar. Published group 3 (photo, seats, textures) at 08:56; groups 4 and 5 in test.
Known red on the base: `engine/test_job.py:407` (session 08), `engine/test_units.py` (D), `engine/cad/test_heads.py` (05).

**The hard set** (luxury and museum pieces, one photo each; the list is in
[21_luxury.md](analysis/proof_plan/21_luxury.md)). "Done" = signed off castable on the delivered files AND at least two of
three fresh readers grade it the same piece with [the card](agent/JUDGE.md) AND a lightweight version is signed too AND the verdict is for the shape that is signed now. Since 02:20 UTC
on 2026-12-23 a reason instead of the lighter version counts only below 5 g: the tool's "no lighter safe option" only means that
it found no thick back to hollow, while a wall can be built thinner by hand. That moved six pieces out of "done". Print the score from the records:
`cd engine && PYTHONPATH=. uv run python -m bench.finished`.

| State | Pieces |
|---|---|
| **Done: 0** | No record yet holds the signed shape, so none shows that the readers saw what is signed today. Each piece has to be signed and read again |
| **Judged, shape unknown: 17** | the two rows below: 11 with both weights signed, 6 with the standard only |
| Of the 17, both weights signed: 11 | CB03 hedgehog ring, CB08 mermaid signet, CB11 lattice bombé ring (4.7 g, nothing comes out), CB13 intaglio signet, CB14 acanthus signet, CB15 enamel head pendant (every one of the 10 printers and 10 casting machines says yes, both weights), CB18 chandelier earrings, CB21 panther cuff, CB22 double snake cuff, Met 238030 owl brooch, Met 446732 kada |
| Of the 17, the lighter version is still to be built: 6 | CB05 tiger ring (session 10; wax-jet printers only), CB07 pierced leaf band (07), CB09 flower ring (02), CB23 floral bracelet (11; read through the photo's fitted lens blur, `bench/lens.py`), Met 451447 armlet (nobody yet; wax-jet printers only), CB16 panther pendant (04; the lighter one is signed with the same stones, being compared) |
| **Same piece, not castable today: 2** | CB01 panther ring (3 of 3; 22 pairs of stones closer than 0.05 mm: `bench.pave` is mended, both weights are built again, then read again) and CB06 skull and snake ring (3 of 3; 26 pairs too close, the pave is spaced again, session 17) |
| **Castable, not yet the same piece: 3** | CB04, CB10, Met 450957 |
| **Stones too close** | since 01:20 UTC on 2026-12-23 the sign-off refuses stones closer than 0.05 mm (`bench.stone_gap`). Every piece of this table was checked: CB21 failed by 0.003 mm and is mended and signed again; CB06 (26 pairs) and CB17 (11 pairs an earring) fail and must be laid again; all others pass or carry no small stones |
| **Warning on the lighter versions** | `proof-17-ring-heads` found that a lighter version may show its hollow (through an openwork head, for example) and still pass. First readings: Met 446732, the earrings of rehearsal_r3 and one spot of 0.22 mm2 on CB06 show it; Met 238030 does not; the others are not checked. Its check has gaps itself and is not merged yet. When it is, every lighter version is checked, and one that shows is made again: until then the count is firm for the standard versions only |
| **Not castable, not yet alike: 2** | CB02 (round 5: not castable, 117 visible stones against 143 on the photo; a coarse reader named the shapes, round 6 corrects those first) and CB17 (stones too close; round 4 is being built) |
| Dropped | CB19 |
| Public pieces outside the 24, read from their records: 22 | done 0; judged, shape unknown 11, of which both weights signed 9: H5, N6, panther ring (12.48 / 11.13 g), neck10010 (4.03 / 3.84 g), rg154, rg173, ring008, rehearsal_r1 (92.4 / 44.6 g), rehearsal_r3 (14.63 / 10.04 g the pair); the standard weight only 2: **rehearsal_r2, a never-seen parrot pendant, 18.02 g, 3 of 3 in its second round**, and glbr0031 (26.8 g); castable only 6, among them rehearsal_r5, a never-seen bracelet (71.6 g, 0 of 3); not signed 5. Every fault: [SCOREBOARD.md](analysis/bench_complex/SCOREBOARD.md), or `python -m bench.finished --public` |

The finished ones, as cast (18k, read from their records). A printer counts only when casting can also fill its kind of pattern: a
wax printer is no use to a piece that fills from resin alone (`machines.usable_printers`). CB18 is one earring.

| Piece | Standard g | Lightweight g | Printers whose pattern also casts (of 10) | Casting machines (of 10) |
|---|---|---|---|---|
| CB03 | 12.42 | 12.04 | 10 | 10 |
| CB05 | 37.93 | to be built | 3: Solidscape S325, MJP 2500W, WaxJet 530 | 10 |
| CB07 | 9.18 | to be built | 2: Asiga Max X27, DWS DW 029MKIII HR | 10 |
| CB08 | 10.39 | 8.51 | 5 | 10 |
| CB09 | 20.05 | to be built | 2: Asiga Max X27, DWS DW 029MKIII HR | 10 |
| CB11 | 4.67 | none found | 9 | 10 |
| CB13 | 13.04 | 12.35 | 9 | 10 |
| CB14 | 26.67 | 21.46 | 9 | 10 |
| CB15 | 36.30 | 31.90 | 10 | 10 |
| CB18 (one earring) | 14.91 | 13.40 | 3: Solidscape S325, MJP 2500W, WaxJet 530 | 10 |
| CB21 | 28.62 | 26.81 | 4 | 10 |
| CB22 | 37.67 | 32.08 | 1: DWS DW 029MKIII HR | 10 |
| CB23 | 45.10 | to be built | 1: DWS DW 029MKIII HR | 10 |
| Met 238030 | 26.68 | 21.98 | 5 | 10 |
| Met 446732 | 53.40 | 42.53 | 5 | 10 |
| Met 451447 | 304.54 | to be built | 3: Solidscape S325, MJP 2500W, WaxJet 530 | 7 |

Each piece has `agent/pieces/<name>/NOTES.md` and `sign_off.json` (weight, machines, stone plan, findings).


**Why the others are refused:** the way small stones are packed on curved metal, and animal faces that come out as another
animal. Tools against both: `bench/stones_on_photo.py` (finds the photo's small stones), `bench/stones_compare.py` (lays our
stones beside them and measures the bare metal between them; a FAIL means "look", readers passed some fields that fail),
`bench/face.py`, `bench/figure.py`.

Last readings by the card of the open pieces, and what is wrong (details and next step under "Next" in each NOTES.md):

| Piece | Readers | The main fault |
|---|---|---|
| CB01 panther ring | **3 of 3** (round 4) | castable, 13.65 g, 165 stones; clean light version running |
| CB02 coiled serpent ring | 0 of 3 (round 4) | round 4 (10.69 g, 365 stones) is NOT castable, on the stone count alone; the stones are too small and loose, the head too round. Round 5: stones of 1.1 to 1.2 mm, visible ones counted against the photo's 143 first |
| CB04 double lion ring | 0 of 3 (round 4) | castable, 27.57 g, no safe lighter version; the manes are only weak now. Wrong: the upper diamond plate (too many small stones), the right band shoulder (flat slabs, not a rounded coil) |
| CB10 openwork pendant | 0 of 3 | stopped after round 7: the photo is too small, a larger one is needed |
| CB16 panther pendant | **3 of 3** (round 3) | castable, 21.38 g, 211 stones; light version being built again with the same 211 stones |
| CB17 panther tassel earrings | 0 of 3 (round 3) | 9.86 / 9.39 g an earring, resin patterns only, but 11 pairs of stones are too close; muzzle and mouth, the plain top links. Round 4 building |
| Met 450957 ring | 0 of 3 (round 6; rounds 3 and 4: 1 of 3) | castable in both weights, 31.7 / 28.6 g; the shoulder heads read as smooth lumps. Stopped until the animal-head tool of session 03 is there |

**Not proven, say so when asked:**
- No photo the builders had never seen has been finished within the hour: five tried on 2026-12-22 (brief 22), none passed in it. Given more
  time, three of the five became castable and the same piece (r1, r2, r3); r5 stayed at 0 of 3, r4 is in its second round.
  Swivel ring: castable in both weights (92.4 / 44.6 g, 4 of 10 printers, all 10 casters) and 3 of 3 readers, but at about minute
  155. Figure pendant: not castable,
  0 of 3 after 81 minutes. Earrings: castable in both weights after 23 minutes, but the
  first delivered files were the same piece for only 1 of 3; the fourth round (14.63 / 10.04 g the pair, 4 of 10 printers, all 10
  casters) has 2 of 3 on the delivered files, after about 225 minutes. The post behind the ear was never tried on an ear.
  What was missing went into the tools (`bench.quick_check`, `openings`, `repeats`, `detail_report`).
  Round 1 of the next two (started 23:40 UTC, with all new tools). Bracelet with lion hinges: standard castable after 48 minutes (70.2 g),
  the first inside the hour, but 0 of 3 readers: smooth collars where the photo has leaves, stones where it has a grain line. Bangle
  with beast heads: 0 of 3 after 57 minutes, 221 g, not yet castable (one casting reads a facet turn of 5.06 degrees against 5.0): the
  chased scrolls came out shallow and equal, the heads as cones. Both go on, for the tools they show to be missing. **The lesson:
  castable inside the hour is near; the same piece is not.** The readers came after 40 and 57 minutes, too late to rebuild.
- The API agent has only run on recorded answers, never live. Since 02:00 UTC it can call the workshop's own tools (`bench.quick_check` and
  the others the Method names) and has a reader for its rough build (`coarse_look`); before, the Method asked for both and it had neither. Since 02:50 it hands over two
  weights: `build(photo, light=True)` is the lighter one; an accepted standard is kept and not judged again while that is missing. `agent/machine/setup.sh` was never tried on a rented machine.
- No physical piece was cast. "Castable" means our checks against published machine limits.
- No GitHub workflow, real payment or real delivery has run on this code.
- About 98 % likeness: the outline overlaps by 96 to 97 % where measured. That is the outline only.

## 4. Decisions waiting for the founder

1. **Tripo comparison:** 360 credits, $3.60. Our code uses H3.1; H3.5 came out this month.
   Plan and settings: [analysis/TRIPO_SETTINGS.md](analysis/TRIPO_SETTINGS.md). Advice: yes.
2. **Build scripts of the brand pieces (CB..) in this public repo, for good?** They hold the full traced designs of other
   makers. Advice: keep them out. Until they answer in plain words: no `build.py`, traces or pictures of a CB piece in git.
   Museum pieces in the public domain (`met...`) do go in, with their build script.
3. **Before the learning rounds:** about 1,200 Tripo credits ($12) for a round of 30 photos, 2,400 ($24) for the proof of 60, plus
   the agent's own API costs. Exact numbers first.
4. **A rented machine** for the agent: ask with the price of that day.
5. **Save `sealed_exam_lists.zip` somewhere private** (see section 5); nobody who builds may open it.
6. **The session "Jewelry 08"** asks for a yes to commit and push its memory fix; only the owner can give it, in that session.
   Good to know: the account's weekly usage showed a warning at 23:40 UTC; it starts again on 2026-12-28 00:00 UTC. If it runs out, the
   work stops where the branches stand: every session pushes its notes with a section "Next".
7. At the end: merge #391 into `main`; close the old [#334](https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/pull/334),
   [#363](https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/pull/363), [#369](https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/pull/369),
   [#385](https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/pull/385), [#386](https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/pull/386)
   (already inside it); whether the designers' originals stay in public releases; a licence for `render/`.

## 5. What is running now

One coordinating session reviews, merges and tests; each other session owns one topic and pushes only to its own branch. The state of each is in the dated entries above, newest last.

| Session | Work now |
|---|---|
| 01 agent | the "Decided" section of the brief: decisions and lessons reach the agent |
| 02 bench form | blind reading of five pictures, then its merge with tip 1 |
| 03 stones | a record of every seat, so every gem is compared with its own seat |
| 04 castable | wall check from inside, short wires, bending and wear, separate bodies |
| 05 cad core | one bead chooser, one measure of how a stone is held |
| 06 freeform | shank joins, rg154 (its gap stays open) |
| 08 seats | three holding points in every builder, then closed |
| 10 judges | closing of remarks, photo check per part |
| 11, 24, 26, 27 | last tests; camera proof; faster pictures; flow count |
| 28, 12 | merges of the second and third tip; plan of the final test run (`analysis/ci/final_run.py`) |
| 30 order flow | no limit of hours (#114), then weight range, cost and time before payment (#118) |
| B, C, D | wire skin and joints; scroll ring rg230; round-trip mark |
| gaps A, B, C | surfaces, stone settings, worn parts that MatrixGold has and we lacked (#117) |
| two sculptors | griffin and ram heads |
| pool, craft, masters | knowledge without holes (#119), Arabic cut-outs; freeze about 20:00, then the examiner's sealed round 4 |

**If this account is lost,** these are lost with it, because they live only in its cloud sessions:
- the build scripts of the CB pieces (their notes, weights and lessons are in the repo);
- the sealed list of proof photos, unless the founder saved the zip `sealed_exam_lists.zip` handed to them on 2026-12-22 20:23 UTC
  in the photo bank's session. How to restore the bank from it: [photos/README.md](analysis/proof_plan/photos/README.md). It goes
  only to the session that scores the proof, never to one that builds. Without it, make a new bank with `tools/photo_bank.py`;
- anything not pushed in the last half hour.

A new account then opens its own sessions: one per open row above, on the model named in section 2, starting from this branch, with
[RULES.md](analysis/proof_plan/RULES.md), the brief of its topic, and the "Next" part of the piece's NOTES.md.

## 6. Next steps, in order

1. Second and third tip merged and tested; every finding of the audit gets its true status.
2. All finished pieces rebuilt and judged again (none counts as proven now); then the whole suite once, 15 shards.
3. Knowledge pool frozen, exam round 4 (bar 95 %, no wrong answer).
4. Round trip on six reserved designer pieces (#105), with the frozen pass mark.
5. Five different designs for the real cost per minute (#111), one real API run only after a price and a yes.
6. The founder's 13 photos (#97, #116), only once the lead has confirmed 1 to 4.
7. Learning rounds of never-seen photos, then the 60 sealed ones with no failure (#108); the launch gate; the web pages (#107, #118).
8. Merging into `main` and anything that costs money: only with the founder's yes. The photos without a recorded licence go at the very end (#112).

Known engineering debts, none hidden:
- Signing a large piece needs 6 to 12 GB and up to 20 minutes; on 16 GB run one at a time.
- `bench.versions` does not yet see when hollowed metal shows through an opening; PR 520 brings that check.
- `camera.fit_ring` takes the largest hole of a piece, which is not always the finger's.
- `export.seal_pinches` can push metal into a stone seat.
- `as_photographed` gave 8 stones of CB23 to the neighbouring link.
- The engine's automatic path refuses a brooch before anything is paid. `bench.pin_catch` can now make the pin and catch, but was not tried on a real brooch, and no source gives the size of the bought joint and catch.
- No seat yet for trillion, briolette and pearl. Hanging loops are not measured. No check for a hole breaking through.
- Two places in the engine were tuned on designers' sizes that the exam also uses (0031, 0013): replace these exam pieces.
- The one-hour clock is not proven on pieces with heavy pavé.
- The polishing step of the automatic engine (`finish.apply`) took 857 s on a 1.2 million face ring, now 326 s with the same file
  to the last bit (`surface_kernels.py`). The slowest parts left: `feature_faces`, `wall_thickness`, `sharpen`; then `seat_detect` (4 to 7 minutes).

## 7. How to work here

| Want | Do |
|---|---|
| Set up | `uv sync`, then `bash render/setup.sh` for Blender; a bare machine: `bash agent/machine/setup.sh` |
| Ask the knowledge | [agent/KNOWLEDGE.md](agent/KNOWLEDGE.md), `engine/bench/know.py` |
| Build a piece by hand | [agent/METHOD.md](agent/METHOD.md) step by step, a page of `agent/skills/` per technique, `agent/examples/` |
| See a full example | `agent/pieces/met446732/build.py`, `agent/pieces/met238030/build.py` |
| Sign it off | [agent/CHECKLIST.md](agent/CHECKLIST.md), `bench.checklist.sign_off`; two weights: `bench.versions.two_versions` |
| Judge it | [agent/JUDGE.md](agent/JUDGE.md): three fresh readers who did not build it; nobody grades their own work. Before any casting work: `bench.coarse_look`, one reader |
| Run the agent (not yet!) | `python -m jeweller --photo … --kind … --out …` from `engine/` |
| Run tests | each test file is a script, from `engine/`: `python bench/test_pave.py`. Never put `engine/cad` on the path. Length of each: `analysis/ci/timings.json`; a new test needs a line there |
| Tripo | `engine/tripo_settings.py` is the only place for model and price |

Merging a session's work: fetch its branch, merge with a merge commit into the work branch, run the tests of what it touched and
of what uses it, look at the pictures yourself, then push. Never push red.

## 8. Mistakes already made; do not make them again

- **Trusting a green check.** Judges had passed visible defects, tests could not fail, a file could pass a printer by luck. Open the
  picture, read the written STL.
- **Free wording for judges.** Asked "is it the same piece?", readers refused a designer's own file six times out of six. Use the
  card, and calibrate it again after any change.
- **Closed claws.** A piece whose claws are already bent over the stone cannot be set. Four "castable" pieces were withdrawn.
- **Judging the lighter version against the standard's picture** hid its own claws; `versions.py` now signs each on its own form.
- **Refining distance and lens together** makes the camera drift: fix one.
- **`clay.smooth`** melts the valleys of a relief; use `clay.polish`.
- **Simple pieces** made the score look good and convinced nobody.
- **Taking a friendly sentence for permission** to publish. Publishing cannot be undone: ask in plain words, wait for a plain yes.
- **Subagents in one session** were slow; separate cloud sessions are not.
- **Two builders with 10 GB sign-offs on one machine** kill each other.
- **Keeping the largest body and dropping the rest** lost a whole collet (rg230) in silence. A tool names or refuses what it drops.
- **Excusing a case from a check because older "approved" pieces fail it.** Old sign-offs prove nothing: mend the piece, not the rule.
- **Taking outline overlap for likeness.** Drafts scored .96 from the front and .18 from the side. Measure depth on shapes whose truth is known.
- **Ordering sheets "photo beside ours" into this public repo.** One was pushed and erased. Only our own renders go in.

- **Smoothing a sculpted form after its folds are laid**, and making folds out of bell curves: every edge melts. Smooth the bare mass first, then lay forms with a real edge.
- **Testing only "the files a change can affect"**: the broken earring draft stood in nobody's list.

**Rule for every fault found:** mend the cause in the shared tool, not in the one piece; add a test that fails on the old code; look for the same pattern
elsewhere; if the agent could repeat it, write it into the page it must read. Not closed until all four are done or a reason is written down.

## 9. What must never happen

- Opening `holdout_targets.zip`, or using sizes measured from the sealed designer files H1 to H7.
- Committing customer data, photos of others, the links or list of never-seen photos, keys, or anything private: this repo is public.
- Loosening a limit, or skipping or weakening a test, to get green.
- Delivering a raw 3D sketch surface as the piece (ledger #59).
- Force-pushing or pushing to `main`.

## 10. Accounts and settings the product needs (names only)

- Agent's machine: `ANTHROPIC_API_KEY`, `TRIPO_API_KEY`; the model is fixed in `engine/jeweller/model.py` (ledger #92).
- GitHub: secrets `ANTHROPIC_API_KEY`, `TRIPO_API_KEY`, `ENGINE_CALLBACK_SECRET`; variable `ENGINE_APP_URL`. Branch protection asks for
  the check `self-checks`. The release `launch-gate` is full (1,000 files).
- Vercel: `BLOB_READ_WRITE_TOKEN`, `ENGINE_CALLBACK_SECRET`, `GITHUB_TOKEN`, `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`,
  `PUBLIC_APP_URL`; advised: `ALERT_WEBHOOK_URL`, `SUPPORT_EMAIL`, `RESEND_API_KEY`, `MAIL_FROM`.
- Test photos and their 3D sketches: releases `bench-complex-v1` and `gate-meshes`.

**14:17 UTC:** merge of groups 6, 7 and 8 as one tip planned for about 14:45 (session 12); a trial merge stands, its reds are the four pave seats (waiting for 08's layout), a shard that is too slow, missing source lines
of our own pictures, one finding without a named test, and `round_trip`. Cut-off for everything but 08: 14:30; the rest goes into the next tip (there already: 06 bd8ffebf, no sign-off without the photo's stone count).
**Knowledge exam round 3, all 60 cases: NO.** Search and pages 44 %, brief alone 14 %, use 38 %, bar 95 % (`claude/knowledge-examiner`, `knowledge_exam.md`). All those cases are spent. Round 4: method sealed, a new writer
(Opus, sends to the examiner only) writes 60 cases; a fresh designer answers with and without the pool; it starts when the pool is upgraded and frozen. #113: three new knowledge sessions, branches `claude/knowledge-masters`,
`-workshop`, `-world`; the last two wait for a free machine (sessions at once are limited: after every start, look whether it really runs).
**Judges:** two independent readers found 18 of 20 fine faults together; both missed a stone 8 % too small, so a measured compare with the photo stands beside the readers (03). The animal-head bracelet was refused (9 of 14 parts wrong):
sculptor 2 works in the new order: traced lines, masses in clay, judge, detail, judge, then metal. The round-trip mark missed four planted faults and is being sharpened (D).
**Stone size from a photo:** a narrow range holds for only 13 of 232 stones; the sheet says "not proven" and the size is asked.
**Checks:** a wall on large flat triangles read up to 0.08 mm too thick (04, mended, push follows); a ripple of 0.2 mm on a plain band is seen by no check (06 takes it). Fault bank still open: three thin wires, beads on one side,
a stone on two beads, one stone missing. Findings: 146 of 165 rechecked, none with a test that also passes on the old code.

**14:25 UTC, #114: no limit of hours on a design, the customer is quoted per minute.** Every "three hours" and "one hour" as a cut-off in older lines of this page is void. The code still has it (`LIMIT_SECONDS`) until session 30's change lands in the next tip.

**14:47 UTC, three merges in a row.** First tip: 12's `claude/audit-12-tools-docs` (05982063, groups 6, 7, 8 and the guards, plus 08's 1f10145f being tested); the lead checks and publishes it here, nothing red goes in.
Second tip: 28 on `claude/fix-28-proof-run`, on top of the first (01, knowledge pool, 09, 26, 30, B). Third tip: 30's #114, 06 (e1d22922, stone count, exact shank), 05's 150 degrees, 02 e74bd83c, 24, 27, 04 262b1ce4,
03 after 02, 08's holding check on the finished mesh, 11, C, the knowledge branches. After the third tip ALL finished pieces are rebuilt and checked once; some that passed will fail.
**New rules:** the holding check of every stone runs on the FINISHED mesh (it was read before the finish; corrected 17:24: the R6 stone "open by more than 190 degrees" was a sampling miss of the check, it reads 146.7, 08). A hollow or thin wall must be declared by the design:
undeclared 0.38 mm in the bore is refused, declared is printed on the sheet with a warning when worn and under 0.5. A band we add ourselves is judged as a declared plain polished face, join included, and still counts (CB03, 06).
Pool sources carry a grade: A measured, standard, patent or trade school; B maker's data sheet; C forum, shop or judgement, always a range with "ask the caster".
**Sculptor 2** (`claude/opus-sculptor-2`): masses in clay clearly the same animal, but a fresh judge says MEND FIRST (nose, crown, front bead); eight mends run, then the same judge and a new one look.
**Findings:** shards 1 and 3 done (48 of 48 each), shard 2 at 46 of 48, then one joined table. **Exam round 4:** 60 cases at the examiner, 32 being rewritten, not sealed yet.

**15:17 UTC:** tip 1 = `4360ba8c` (session 12, 08's bead layout and all guards in); its last tests run in 12 and in the lead's `wt5` (22 files, 16 done, all green). Green there: publish on the working branch. Never merge `fbcf3a1`, `b33ed80b`, `0104a2a6`, `725004d1`.
Tip 2 (28) takes 01 `102e02cf` in place of 0875589b. Tip 3 adds 03 `1496dbe7` (rim compare: a build 3 % small seen on 66 of 68 stones), 10 `305e0401` (flat faces lit so honest ones pass; `dark_share` stays .40, 26's .50 is wrong), 06 `7306296f`.
Findings: `claude/findings-table`, `findings_table.md`: 165 = 140 fixed, 13 partly, 8 open, 2 founder, 2 switch; all 11 P0 fixed.
Rules set: round trip line 8 (no patch over 0.15 mm2 more than 0.12 mm off) is pass or fail; line 9 (fine lines, soft edges) is being built (D). A gem must fit its own seat, checked without a photo (03). `judging.py` still passes on 2 of 3 judges: 10 makes any open remark hold the piece.
An added band is graded against the sketch with that same band on it, and by itself as a polished face (06). CB03 and rg154 stay refused until then; rg154's gap under the curl must stay open.
Knowledge pool `a3f16cbb`: every figure shows its grade; 818 of 1279 figures in mm are weak (C). Ordered: ONE decision table, one answer a question, for all that breaks a piece or loses a stone; the pool is frozen for exam round 4 only after that. New pages wait for the merge: workshop, masters `729089af`, world `09b2452f`.
Arabic cut-out names: two blind readers refused two of seven (letters that never join were joined, dot pairs melt, rings swallow letters). No name plate passes until the tool is mended and new readers accept seven new names. Kufic: engraving only.

**15:39 UTC. First merge blocked by one red test** (`test_pave_held` on 4360ba8c): the bead layout accepts a bead that only just reaches the gate's 0.06 mm (0.012 over), and the gate's sampling sometimes misses it. 08 gives every
bead a margin (hash to 12 about 16:30), then makes the gate exact. The lead's own 22 files there: 21 green, test_jeweller still running. 12 runs all other files. `HOLE_PAST` and the test stay as they are.
**Second merge** (28): without 01 and the pool, which clash; 01 sends ONE green hash of 102e02cf plus the pool. In `engine/bench/words.py` session 11's mirroring of a seal stays, the pool drops its own.
**Third merge, newest hashes:** 06 04c46697, 24 725afcc1, 08 391f0663 (stones held on the finished mesh, 94 of 94), B 9244e894, C 74c67e8e, 10 305e0401; the rest as listed under 14:47 and 15:17.
**#115: the founder refused the head photo (Met 15.95.33): too unclear to judge on.** The head is only 583 px wide in it. Its judges' verdicts do not count. New sculpting tests, sharp and from four sides: ram's head Met 547771
(sculptor 2, `claude/opus-sculptor-2`, `analysis/opus_sculptor_ram`) and griffin head Met 324171 (sculptor 3, session_013JoX2ebEVTAaxhNgLwh8Sr, `claude/opus-sculptor-3`): clay masses, then two fresh judges, then detail, then metal.
10 mends the photo check (what is resolved on the jewel, not the size of the file) and lists every refused photo; pieces judged on one are judged again.
**Rulings:** the fitted camera is worked out again by the hand-over from saved inputs, the build's own word is not accepted (24). What a check cannot read holds the sign-off, a note is not enough (03, open claws). Every remark of every judge is
settled before a piece passes, in the code too (10). No bar between Arabic letters that do not join; name plates stay refused until new readers accept a new sheet (craft).
**Judges of the head** (archived, for a new sheet use fresh ones): session_013JoX2fjJSqkyWBuz7ZosZV, session_013JoX2focQTyA4QE7N4yg53.
**#116:** two more photos for the founder's own test (13 now); given in the coordinating session's chat, not in git, nobody opens them before the confirmation of #97.

**16:20 UTC. First tip = 12's `f500ac1a`** (4360ba8c plus two test fixtures: a thin band as the case without a light version, a 3DM in the locket's made-up hand-over; no assertion weaker). Tests on it: all files nothing of 08's touches are green
(61 split between 12 and the lead, one of each side still running), test_jeweller 40 of 40 (39, plus the mended one run alone). Missing: 08's bead margin 0.083 mm (about 16:50; no stone left out silently: larger beads, better places, pitch, else
refused by number), then 15 files only: pave_held, pave_groups, surface_pave, surface_pave_batch, sculpt_pave, single_seats, main_stone, pave_args, petals, parts, seat_detect, bench/test_pave, job, handed_over, bench_finished.
The whole suite (about 14.6 h in one line) runs once, on the final tip, dealt over about 8 machines (12 writes the plan in `analysis/ci`).
**Second tip = 28's `31ee9082` + `9620d8d5`.** Red there: the lighter version of a plain 1.7 mm band (printer turn 5.03 against 5.0, seen since PC-10 reads stricter, which is right); 28 cuts the scoop finer. 01 with the pool joins it if green by 17:30, else third tip.
A test that turns red because the product answers differently is reported with the reason, never rewritten to go round it.
**Third tip, new hashes:** 04 a075b6b4 (free wires), 24 fcea9eae (angle not proven is said on the sheet), 27 d2f6d486 (flow count steady when turned; 04's yes missing), 30 #114 started. A length read off the photo carries the error of its unproven direction;
over 2 % on a deciding size it is an open line. Open planted faults: stone missing, wire 0.12 at its root (04), beads on one side, stone on two beads (08).
**Knowledge pool `66f36d36`** (all writers' pages, one red: enamel line, 01). Decision table: five sessions write their rows, the pool edits. New: stones e368831, heads and carving depths 26c955d, styles b0f882a (examples being built and checked). Then C numbers, freeze, exam round 4.

**16:52 UTC. First tip = 12's `6116f128`** (f500ac1a plus 08's `def73500`: the stone gate samples at 0.01 instead of 0.02 mm; no limit moved, layout unchanged). The bead margin of 0.083 mm is WITHDRAWN: it left stones out or sank them; a margin is only a
wish between layouts that hold all stones. `test_pave_held` is green. Still running: 27 files dealt over 12 and the lead (`wt6`), then `test_verify`. All green: publish here.
**Second tip (28), `f93a4ada`:** takes 6116f128. The scoop of the lighter version gets a finer surface only where the normal one fails the turn grade (memory under 6 GB, limit 5 degrees untouched; still rough = no lighter version, with the reason). 01 joins only with a green joint hash.
**Third tip, new hashes:** 03 a5d1a3a5 (gem in its own seat; next: a gem whose height or tilt is not read is an open line, then a record of the seat made in `seats.py`), 04 569d7d8e (stone counts, bought chain; next: count per part of the piece, from the reading), 24 73fe226f (replaces 85008292;
its 1.3 % rests on one photo until five are measured), 02 c4284aa3 not final (width in 26 and thickness in 10 of 54 rings within 3 %; what stays over 3 % is asked), 11 98d1cc35, C 1823e5ef, gaps B a8028df0, world 3ef50d1. 05 a5b9197 not yet. 06 058d692e not alone (it lets rg154 pass by filling its curl gap).
**#117, gaps to MatrixGold, built by us** (table: `analysis/audit_2026-12-23/matrixgold_gaps.md`, 18 have, 19 partly, 5 missing): A `claude/gaps-a-surfaces` (both free packages dropped, our own 20 lines are as good or better; surface through curves, then blend), B `claude/gaps-b-settings` (free prongs and channel on any path done;
gallery, more cuts, fancy pave, invisible follow), C `claude/gaps-c-follow-and-worn` (changing ring size, length or melee breaks three of four pieces: photo size and ordered size are one constant; being parted). Open to our machines since today: gemvision.com, docs.mcneel.com, www.riogrande.com.
**#118:** what the customer is asked and shown before paying, no refunds, every order is done. Engine part queued with 30 after #114.
**Knowledge pool `b482bc1d`:** 40 decisions (23 A, 2 B, 15 C). Freeze waits for three things: the 86 weak figures that decide breaking, losing a stone or fit; `brief.py` printing decisions and lessons in 20 of 20 pieces (was 1 of 20, session 01's first job); all pool tests green. Then exam round 4. Figures session closed at 43020b7.
**Practice rings rg193 and rg230** (C, `claude/master-c-library`): close, not the same yet; the lead's list first, then two fresh judges each.
**Sculpting:** griffin `bae9df7`: judge 1 MEND FIRST (mouth, beak planes, crest front, ear knob, nine packed locks; surface looks inflated, gold has planes and firm edges), judge 2 running; 5 % too long, sculptor checks. Ram: MEND FIRST earlier, mends run, next version to two new judges.
Cameras from several photos: leaving marks out one at a time did NOT see a camera 9 to 15 degrees off; marks kept out from the start did (0.85 against 0.04 mm). That is the check from now on (24).
A nick found by `bench.nicks` refuses once it shows no false one on all practice files and finished meshes (11).

**17:22 UTC. First tip 6116f128:** the lead's side 13 of 14 files and `test_verify` green; `cad/test_heads`, `tools/test_launch_gate_c` (long render, on f500ac1a, may hit its 90 minutes) and session 12's 12 files still run. No red.
**Second tip (28):** 6116f128 merged in. Decided: the 1.3 mm band MAY get a lighter version (6.6 %) if it passes the whole sign-off; then the "nothing to take out" case of the test becomes a band where a rule leaves nothing, and 1.3 mm becomes a new case of its own.
**Third tip, new hashes:** B f6f7cada then dbd956e1 (`clay.plane`), 11 98d1cc35 (long suites green), 27 b2905c10 (replaces d2f6d486; from 8 thin spots up four poses, the worst decides), 10 91606f1e, D d97a1849, gaps A 617326d, gaps B 785c884, gaps C af939f5, 03 a5d1a3a5 (NOT 4613b417 or 358fb145 before the seat record is in).
**No piece is a pass now:** `judging.py` holds on any open remark; all 29 stored passes are held. The loop gets a closing step (10): a separate judge looks at one remark on the new build; twice "still there" = another way of building it; four times = held and the lead is told.
**Comparison with the original (D):** line 9 frozen (no seen patch over 0.05 mm2 more than 0.07 mm off): 8 of 8 fresh faults caught, 1 of 18 honest copies fails (even skin on fine granulation; goes to an eye). Proof that an honest build can pass: D's drawing, built blind by gaps B.
**Resize:** `python -m bench.follow` and `agent/skills/resize.md`; three of four pieces follow a new size. It does not refuse a hand-over; the sheet names what follows. Chain and bracelet length is to come from the pitch, never typed.
**Sculpting rule, corrected:** planes where the light breaks in a line, domes where it rolls. "Planes and firm edges" everywhere was wrong (it made a board of the ram's forehead). Griffin: joint list of two judges is being mended, halfway pictures to the lead, size .982. Ram 316d43c: seven mends by the lead, not to judges yet.
**Arabic cut-outs:** second sheet not sent to readers (hamza a lump, dots of shin melt, letters on posts). Next: two dots a dash, three a caret, a pen-stroke line the letters touch, or a bar set back behind; first look about 19:30.
**Knowledge pool `bcf81c76`:** all branches in, 369 weak figures in mm on show (923 before). Freeze 19:30 if 01's "Decided" section is in by 18:30. 16 recipes nobody has built are marked so; the six that move go to gaps C. World session closed (aecce99: 11 of 11 built, five wrong numbers found).
**New check (04):** parts meant to be separate must stay apart in the final mesh. **Weekly limit of the account:** 23 % used at 16:50, resets 30 December about 04:00 UTC; close sessions when their job is done.

**17:32 UTC. FIRST TIP IS IN:** 6116f128 merged and pushed on `claude/eloquent-mccarthy-i5h0l3` (543759db). 13 of 13 files of session 12 and 14 of 14 plus `test_verify` of the lead exit 0; web tsc and lint clean, web tests running; `tools/test_launch_gate_c.py` hit its 90 minutes on a shared machine and runs again alone. Plan of the final run: 01e0003d (`analysis/ci/final_run.py`, 15 machines, about 90 minutes), nothing starts before the final hash is named.
**Third tip, more:** 08 0494978d (then: stone on two beads, beads on one side), B 8691076a (lean check dropped), gaps C a6eedb3 (nine worn parts, after its test_jeweller), 02 8e281b52 NOT frozen (thickness is the builder's decision inside a measured range, never a question to the customer).
**Pool 1245a627.** Before the freeze: `for:` on all decisions, "Decided" in 20 of 20 briefs (01, 18:30), melee/sieve table checked against an opened trade table.
**Griffin 490fe8c:** mouth right; crest and ears too hard, back to the sculptor; back camera stays the OLD one (24 marks left out in turn show no gain). Four views about 18:30. **Scroll ring rg230 9a468210:** outline and sizes within 0.07 mm, seven faults of form sent back. **Arabic:** letters free, bar set back behind them (5775b356, B); dots become real dots on set-back necks; renders about 19:00.
