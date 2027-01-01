# Night: room in the design brief (`claude/night-brief-room`, from 9f953ea2)

LIMIT stays 30,000. No page or must line was reworded. 68 briefs of `engine/test_bench_brief.py`, before -> after:

| | before | after |
|---|---|---|
| characters free in the fullest brief, all that may give way pointed at | 52 | 5,775 |
| lines only pointed at, sum over the 68 (fullest brief) | 6,846 (248) | 5,782 (225) |

Per case, before and after (characters by kind of line and by section): `brief_sizes.tsv`.

## What filled it
- "Also decided": the key of every decided row not printed, up to 6,051 characters. It grows with every pool row.
- One pointer line per tool module, path and name both: about 70 lines in a brief.
- Any finished piece sharing ONE element was quoted. N6 (earring, four claws) sat in 14 briefs of other families.

## Changed
- Tools: one line of module names per section (`brief_page._pointers`). Page pointers keep their form: the workshop's
  reading gate parses them.
- "Also decided": a file is named once, `workshop#key #key` (`brief._decided`).
- Similar pieces: same family, or two shared elements (`finished.most_like(alike=True)`, brief only; `start` unchanged).
  Where nothing is alike, the one nearest piece with a lesson is still given (cufflinks would have had no lesson).
- `Page.floor()` and `test_no_case_comes_near_the_limit` (last in test_bench_brief): fails within 1,500 of LIMIT.
  It failed on the old layout at 29,948.

## Proof (script compares every brief before and after)
1,543 must lines word for word the same, so their figures and never/no/not too. 10,972 quotes, 3,156 tool names,
8,778 decided keys and every other line: none gone, but N6 as a similar piece in 14 briefs where it is not alike.
The comparison was tried on planted losses (a must word, a quote, a tool, a key): each was caught.

## What still grows, and is not fixed
- Each new pool row for `every` piece adds its key, about 25 characters: room for some 170 more before the test speaks.
  Next cut if wanted: the keys that the "Read first" page prints anyway (about half) need not be listed again. It changes
  what `test_a_row_about_holding_or_strength_is_never_cut_before_one_about_looks` can see, so I did not do it.
- `lessons/pool.yaml` pointers name no line (the line's first word is "(seen"), before this branch too.
