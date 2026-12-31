# Pool C, night of 30 December: earring, pendant, casting and finishing, bracelet and bangle

Branch `claude/night-pool-c`, lead tip ce29c2f5 merged in. No pull request.

| kind | map (knowledge/coverage/) | places | closed | weak | open | new rows | own 20: fit / weak / missing |
|---|---|---|---|---|---|---|---|
| earring | map_earring.yaml | 39 | 10 | 29 | 0 | 32 | 16 / 3 / 1 |
| pendant | map_pendant.yaml | 33 | 13 | 20 | 0 | 24 | 13 / 6 / 1 |
| casting and finishing | map_casting_finishing.yaml | 29 | 21 | 8 | 0 | 20 | 13 / 5 / 2 |
| bracelet and bangle | map_bracelet_bangle.yaml | 31 | 11 | 20 | 0 | 17 | 11 / 5 / 4 |

**Read the shares as an upper bound.** I wrote the rows and the questions and judged them myself. 53 fit of 80 (66 %),
19 weak, 8 missing: far from the 2 to 3 % missing the founder accepts. The count by a session that did not fill decides.
`closed` means every row of the place is grade A or B; `weak` means a grade C row (each is in `open_questions.yaml`).
Where the code or a page had the figure, the row points at it. Many grade C figures are bench judgement with no source.

**Missing in my own count:** hallmark before or after polishing; the size tolerance a caster holds; a child's bangle
size; an expanding bangle; the chain for an anklet with bells; a pearl post's depth and a woman's chain length were
missing from the pendant map until after scoring; earring question 17 (row added after scoring).
Extension tail: the row existed, the bracelet map had not named it.

**Changed outside knowledge:** `engine/bench/brief.py`, `LATER` now also holds `earring, pendant, casting, bracelet`, so
the new rows follow the older ones in the six-row brief (without it `test_a_row_for_another_kind_is_not_shown` failed).
Pool A edits the same line: keep the union. Three of my rows were reworded or removed because they outranked the expected
pages in `test_know.py` (one duplicated `bangle_inside`).

**Tests on the last commit:** green: `tools/test_knowledge_*.py`, `tools/test_pool_gaps.py`, `bench/test_brief_page.py`,
`bench/test_dress_kinds.py`, `test_know_design.py`, `test_knowledge_pages.py`. Red, both also red on the lead tip before
my work and pool A's to fix: `test_know.py` (1 of 48, ring shank) and `test_bench_brief.py` (pave brief lacks
`shank_thickness`; the tests after it pass run one by one).

**Sites:** Stuller, Rio Grande, Legor, Formlabs, Cooksongold and Halstead refused this network and were not fetched;
their figures here come from the tables already in the repo.
