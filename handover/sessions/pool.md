# pool (knowledge pool: merge, search, decision table)

## Branch and hashes
`claude/knowledge-pool`. Last finished: **b385875d** (safe to merge). No WIP commit.
Holds 01's `claude/audit-01-agent` to d92d3bd2, masters to 280de4b, and all earlier knowledge branches.

## Tests
- On b385875d's content, green: tools/test_knowledge_{agrees,all,exam}.py, tools/test_pool_gaps.py, engine
  test_{know,know_design,knowledge_pages,searches,grade}.py (know* and searches ran just before a one-phrase row edit;
  agrees ran after it), and test_jeweller's name-import case.
- test_jeweller 55/55 green on b401dd8e, **not rerun** after 756506bf or the masters merge.
- test_bench_brief, bench/test_brief_page, test_estimate, bench lessons/words: green up to b401dd8e, **not rerun** after.
- Run: `cd engine && PYTHONPATH=. uv run python test_X.py`; tools: `uv run python tools/test_X.py`. test_jeweller takes
  about 50 minutes: start it in the background with a two hour limit.

## Done
Merged the knowledge branches, one rule in one place; decision rows carry `for:`; 681 unused rows hidden
(knowledge/retired.yaml). knowledge/open_questions.yaml + tools/pool_gaps.py (`--list`: **52 open**, worst first; reads
`<job>/misses.yaml` {kind, asked, misses:[{question, why: none|beside|weak, improvised}]}). `ask` says NOT IN THE POOL,
prints what each answer covers and asks yes/beside/weak (know.answers, know.covers, know.CHECK).

## Wrong or weak
- Founder's mark (no more than 2-3 % of questions unanswered) **not met**: masters' reading of 280de4b says 13.8 % none or
  beside, 40 % weak; one reader who also wrote the new rows. 38.7 % before them.
- know.answers is a word test: on 30 questions of mine it refused 0 of 15 answerable and passed 3 of 15 unanswerable.
- Most open rows are grade C (our choice or forum). Gap sessions' bending sums are sums, not tested pieces.
- The 20 N clasp/hook load is an assumption with no source.

## Pending, in order
1. Seat size (row seat_size_against_the_stone, knowledge/decisions/workshop.yaml). Row text now follows the builder.
   Next: in the training originals (allowed; no single design into git) compare seat diameter with stone size where the
   stone is known; give the range. If designers draw seats UNDER the girdle, the builder is wrong: tell the lead first.
   Done when the row is graded from that range and leaves open_questions.
2. tools/test_knowledge_agrees.py: add the pair seat row <-> engine/cad/heads.py HEAD_RULES fit (not checked for a
   seat test today), so row and code cannot drift. Done when changing the fit turns it red.
3. 40 question-answer pairs from masters: read blind, fits / beside / weak. Not begun; needs a new seed.
4. Mend questions masters report as "in the pool but not brought" (words or search in engine/bench/know.py), one test
   each. No list received yet.
5. 01 prints know.covers + know.CHECK in engine/jeweller/workshop.py and takes the verdict into misses.yaml (01's file).
6. 04's six holding rows: not received; they stay "ask the caster".
7. Gaps C's page corrections for worn parts (brooch pin, collar, fibula, gimmel, buckle ring): wait until
   claude/gaps-c-follow-and-worn (engine/joints/worn.py) is merged.
8. Brittle/soft stone warning is missing in the planner (gaps B); lead gave it to 01.

## Decisions and numbers written nowhere else
- Freeze only when the gap is 3 % or less on a NEW random sample; no date (lead, from the founder).
- CD-044, AL001, FCW-110 and calibrated size tables stay weak-source: a range with "ask the caster", never a plain number.

## Traps
- A colon inside a plain YAML value breaks open_questions.yaml: quote it.
- A new C decision row must be added to open_questions.yaml or test_pool_gaps fails.
- test_knowledge_agrees: a C answer with a decimal needs a range and "ask the caster" or "measure".
- Full test set exceeds 30 minutes in one background task; split it.
- c_rules.md conflicts on most merges: regenerate with tools/list_c_rules.py.

## How the pool is built and grown
- One fact, one place: CSV rows and YAML under knowledge/, pages under agent/ and analysis/. The answer a builder uses
  is a decision row (knowledge/decisions/*.yaml: answer, grade, basis, agrees, supersedes, `for`). Designer files and
  our own checks win over a book for CAD floors. Replaced or unused rows are hidden (supersedes, retired.yaml), not deleted.
- Read with `know.ask` (engine/bench/know.py) and `brief` (engine/bench/brief.py, 30,000 characters).
- Grow: take the worst open question (`uv run python tools/pool_gaps.py --list`), find a source or measure, write or
  mend the row, set the entry to `answered by <row>` with the question under `asked`, run tools/test_pool_gaps.py.

## Counting the gap
`uv run python tools/pool_sweep.py --questions | --count | --report` (masters' tool). GAP = no answer or beside the
point, read by hand from tools/pool_sweep/sample.txt into judged.tsv. **Seeds used: 119 (first read), 120 (second)**;
the function's default is count(seed=119), so pass a new seed for a new read. Family weights are our assumption.

| kind | GAP % (masters' read, seed 120) | WEAK % |
|---|---|---|
| ring | 12.5 | 40.3 |
| earring | 8.3 | 38.8 |
| pendant | 8.3 | 37.7 |
| bracelet | 33.3 | 39.2 |
| necklace | 25.0 | 47.6 |
| brooch | 8.3 | 52.6 |
| cufflinks | 8.3 | 46.1 |
| tie bar | 50.0 | 50.0 |
| anklet | 16.7 | 48.1 |
| **all, weighted** | **13.8 ± 8** | **40.1** |

Samples per kind are 12 to 24, so a single kind is very rough.

## Weak rows, by what they can cost (the 52 open ones)
- **Breaks (14):** hook_clasp_load, hollow_or_solid, openwork_nodes, name_cut_out_floors, printed_pattern_minimums,
  clasp_tongue_and_end_ring, ear_post, clasp_safety, brooch_pin_parts, hinge_pin_rivet, CD-044, AL001, FCW-110, head_wall.
- **Stone lost (11):** claw_diameter_soft_gold, bezel_height, flush_setting_metal, gallery_and_culet,
  channel_stone_placing, seat_size_against_the_stone, baguette_bar_and_invisible, stone_corners_and_brittle,
  micro_pave_and_matching, melee_sizes, stone_takes_no_heat_or_bath.
- **Does not fit (15):** link_must_not_turn, cast_apart_and_locate, earring_weight, brooch_pin_place,
  hook_and_lever_back, child_small_parts, earlobe_and_drop, hoop_tube_and_huggie, passing_clearances, bangle_inside,
  bracelet_anklet_length, line_link_pitch, us_size_to_bore, chain_gauge, size_by_kind.
- **Looks (12):** openwork_inner_walls, raised_and_engraved_letters, engraving_and_text, sprues_and_supports,
  unseen_side_choice, unseen_side_told, sign_must_not_change, style_of_a_living_people, old_work_casting_cannot_copy,
  motif_depth_and_wall, thickness_of_a_style, piece_weights.

## Who can close what (my judgement, not tried)
- **Caster:** hollow_or_solid, openwork_nodes, openwork_inner_walls, name_cut_out_floors, printed_pattern_minimums,
  raised_and_engraved_letters, engraving_and_text, sprues_and_supports, cast_apart_and_locate, passing_clearances,
  old_work_casting_cannot_copy, CD-044, head_wall, motif_depth_and_wall.
- **Setter:** claw_diameter_soft_gold, bezel_height, flush_setting_metal, channel_stone_placing, AL001,
  seat_size_against_the_stone, baguette_bar_and_invisible, stone_corners_and_brittle, micro_pave_and_matching,
  stone_takes_no_heat_or_bath.
- **Founder (market, taste, real pieces):** earring_weight, size_by_kind, piece_weights, unseen_side_choice,
  unseen_side_told, style_of_a_living_people, sign_must_not_change, child_small_parts.
- **Bench jeweller, or a bought part measured:** hook_clasp_load, clasp_tongue_and_end_ring, ear_post, clasp_safety,
  brooch_pin_parts, brooch_pin_place, hinge_pin_rivet, hook_and_lever_back, link_must_not_turn.
- **Web, supplier or standards pages likely:** us_size_to_bore, bangle_inside, bracelet_anklet_length, line_link_pitch,
  chain_gauge, hoop_tube_and_huggie, earlobe_and_drop, melee_sizes, gallery_and_culet, FCW-110, thickness_of_a_style.

## Lost with this machine
Only throwaway scripts (20-piece brief check, search tuning, 30-question probe). The 20-piece check: brief() on one
reading per kind, count rows under "## Decided" (12 each) and lessons.
