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
3. 40 question-answer pairs from masters: read blind, fits / beside / weak, list to masters and lead. Not begun.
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

## Lost with this machine
Only throwaway scripts (20-piece brief check, search tuning, 30-question probe). The 20-piece check: brief() on one
reading per kind, count rows under "## Decided" (12 each) and lessons.
