# fix-01: the agent slice (engine/jeweller, the brief)

## Branch and hashes
- Branch `claude/audit-01-agent`. No pull request: creating one was refused by the session's permission check.
- Last finished hash: the commit that holds this file (code is `d6825c27` plus one test). No WIP commit.
- It holds: the audit fixes (AG-), the brief's "Decided" section, `<job>/misses.yaml` with yes/beside/weak, merges of
  gaps-C `990780b7` and pool `b401dd8e`. The lead's second tip `f58dbb43` (claude/eloquent-mccarthy-i5h0l3) is **not** merged.

## Tests
On the final code (`d6825c27` plus the crash-then-verdict test), all passed:
- `test_jeweller_play.py`, all 6.
- `test_jeweller.py`: the first 10 of 58, and by name the 9 miss-list, verdict and gate tests.
On the ordering fix (`1ce07738`): `test_bench_brief.py`, all 38.
On `80650a5f` (before the verdict tool): `test_pool_gaps`, `bench/test_follow`, `test_joints_worn`, `test_searches`,
`bench/test_brief_page`, `test_bench_finished`, `test_know`, `test_know_design`, `test_bench_words`,
`test_jeweller_handover`, and `cad/test_chains` (with `-P`) passed; `test_bench_brief` and `test_jeweller_play` failed
and are fixed above.
**Not run on the final code:** the rest of `test_jeweller.py`, among them
`test_an_unusable_answer_of_a_reader_is_asked_again_and_never_ends_the_job` and
`test_the_workshops_own_tools_and_the_coarse_look` (seen failing only in a worktree without the renderer; unconfirmed);
`test_handed_over.py`; the other files above.

Commands, from the repo root: `PYTHONPATH=engine uv run --no-sync python engine/<test file>`.
`cd engine/cad && uv run python -P test_chains.py` (see Traps).

## Done
- `misses.yaml` (engine/jeweller/misses.py): `{kind, asked, misses:[{question, why: none|beside|weak, improvised, check,
  kind, part, key}], questions, counts, next}`. Written at the moment of each `ask`, whole file or nothing; survives a
  crash and a continued job. `ask`: NOT IN THE POOL writes a row; an answer is shown with `know.covers` and counts only
  after the `fits` tool says yes; no reply stays `beside`. `applied.yaml` fills `improvised` and `check`.
  Over 3 % of questions without an answer: `to_us` is the first key of `handover.json`. `tools/pool_gaps.py` reads it.
- Brief: "## Decided" (at most 12 rows, the piece's elements first, grade C said as an unproven choice, rows tied to
  what the reading names), lessons give way last, the cut is named at the end, carving faults before the depth table.

## Wrong or weak
- **A plain ring's hand-over demands 13 pages (~92,000 characters) read; before "Decided" it was 1 (~6,000).**
  "Decided" takes ~4,500 of the brief's 30,000, more lines are only pointed at, and each such page is required
  (`Workshop._brief`, `_unused`). Told the lead; no ruling yet. Never run with a live model, so the cost is not measured.
- `knows` (the automatic searches) counts only an empty result as a miss: they are topic lists, and `know.answers`
  returns nothing for one of six on a plain band. No verdict is asked for them.
- `know.answers` is a word test; `yes` rests on the agent's own honesty.
- Which "Decided" rows are "looks" is decided by file name (`brief.LOOKS`), coarse.
- `brief.NAMED` ties four rows to reading words by regex; a stone the reading does not name is missed.

## Pending, in order
1. Brittle and soft stones (lead's order, not begun). `engine/bench/brief.py`, `_decided`/`NAMED`: when an element's
   words or the order name emerald, opal, pearl, tanzanite, turquoise, coral..., the pool's rows on setting style, heat
   and cleaning (gaps B names them) go into the brief by stone name, and the sheet (handover.py) warns setter and
   customer. Done when: an order with an emerald and one with an opal carry it, one with a diamond does not.
2. Merge `f58dbb43`, rerun the two agent test files, give session 28 (session_013JoX2gh8FmJShZXuSMf9qF) the hash.
3. Cut the required reading: fewer and shorter "Decided" rows (suggest 6). Do not loosen the gate or raise
   `brief_page.LIMIT`. Done when a plain ring's brief demands at most 2 pages.
4. Full test list on the final head, `engine/test_handed_over.py` included.
5. The founder's five questions to every customer (ledger #118) and the per-kind "must be answered before building"
   question (workshop pages, `749218a`): test that a tiara order without the head measurement leaves an open line.
6. `engine/jeweller/judge.py` `same_piece`: follow session 10's `bench/judging.settle()` once `91606f1e` is merged.

## Decisions and numbers written nowhere else
- A hole in the pool never stops a piece (lead, relayed founder): the agent goes on and records what it did.
- 3 % is the lead's limit for questions without an answer; `to_us` counts `none` plus `beside`.

## Traps
- A git worktree has no `render/.venv`: every test that renders fails there ("Blender not found", or a coarse look that
  never reaches its reader). Run those in the main checkout.
- `python engine/cad/test_chains.py` fails because `engine/cad/coverage.py` hides the `coverage` package; use `-P`.
- A test file run as a script stops at its first failure; the rest silently do not run.
- Long files: `test_bench_brief` ~12 min, `test_jeweller` 20+, `test_handed_over` 15+. Foreground limit is 10.

## Lost with this machine
Only throwaway scripts (a runner that goes past the first failing test: call every `test_*` in a module inside
try/except) and logs. Nothing to remake.
