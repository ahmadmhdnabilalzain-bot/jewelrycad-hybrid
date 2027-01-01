# Pool count 4: the mends

Branch `claude/night-pool-count-4`, from the measured commit `ed605f8a`.

## Read this first

- **The target is not met.** On 60 new questions, 7 still get no answer (11.7 %). The founder's limit is 2 to 3 %.
- The 60 were written before any mend, but **not blind**: I had already seen the pool. I also judged
  them myself, and I wrote the new rows. Only the fresh session's count is independent.
- Many new rows are **grade C**: a search excerpt or our own judgement. Each is in
  `knowledge/open_questions.yaml`. An answer that reaches the agent is not a proven fact.
- `before` and `after` mean the same 60 questions, same tool (`tools/pool_count/independent/run3.py`),
  same answering rows. "Shown" means a search hit, a guess, or printed on the map page.

## The 60 new questions

Rows in `pool-count-4_new60_verdicts.tsv`. F = fit, W = weak, H = a row exists but was not shown, M = no row.

| cause | n | before F / W / H / M | after F / W / H / M |
| --- | --- | --- | --- |
| row on another kind's page | 16 | 9 / 0 / 7 / 0 | 15 / 1 / 0 / 0 |
| "doesn't", "can't" counted as words | 10 | 9 / 0 / 1 / 0 | 10 / 0 / 0 / 0 |
| jeweller's word the row lacks | 15 | 4 / 1 / 4 / 6 | 10 / 2 / 3 / 0 |
| answer only in prose, no row | 10 | 4 / 0 / 1 / 5 | 8 / 0 / 1 / 1 |
| casting figures | 9 | 2 / 0 / 0 / 7 | 6 / 1 / 0 / 2 |
| **all** | **60** | **28 / 1 / 13 / 18** | **49 / 4 / 4 / 3** |

Still unanswered:

| id | what is missing or why it did not come |
| --- | --- |
| N27 | "natural diamonds ... looks the same" does not reach the lab-grown row |
| N31 | engraving on the outside of a wedding band does not reach the engraving rows |
| N36 | "religious reasons" does not select the Islamic map, so the men's metal row is not shown |
| N48 | the belt rows are filed for belts and Gulf style, not for a buckle read as a brooch |
| N46 | no row on a buckle ring |
| N57 | no row on which investment suits palladium white gold |
| N59 | no row gives a solidus for "my 18k alloy" |

I did not mend these after seeing them, so the after column stays a test.

## The old 300

Phase 1 had 17 missing, 17 hidden (11.3 %), and 11 critical weak. Each of the 17 + 17 + 11 now gets a new or
existing row. **This is not a score:** the rows were written with these questions in view.

- Q141 and Q150 were partly **my measuring error**: I asked them under `headorn`, which is not a piece
  kind. The head ornament map is filed for `brooch`, and under `brooch` both are reached.
- Q13 asked a cocktail ring under the kind `band`.

## What was changed, by cause

1. **A single maker's figure stated as a rule.**
   - `cast_pour_and_flask` is now by alloy (liquidus plus 40 to 150 C) with three 18k yellow sheets.
   - New rows: rose and 22k, 14k and white, silver and platinum. Each names its maker.
   - `cast_burnout` gave one resin maker's schedule. It now gives wax first (grade C, one jeweller's
     ramp; no investment maker's sheet could be opened).
   - No 21k sheet is held. The rows say so.
2. **Search.** Contractions no longer count as words; a few jeweller's words were joined;
   "spinners" now answers "spinner ring".
3. **Maps.** Rows are now on the pages of the kinds that ask for them, limited with `only:` so that no
   page passes 6,000 words. Inside lettering is on the ring page.
4. **No row.** Quoting and job sheet (finger size, breakage, warranty, deposit, insurance, old gold; no
   prices invented), the 11 critical weak ones, and rare builds: `trade.yaml`, `rare.yaml`.

## Not done

- The 31 useful and rare weak answers.
- Japanese and Chinese ring sizes.
- Rows with no published source stay "our judgement" until a bench jeweller or caster confirms them.

## A rule I broke in phase 1

I used Firecrawl for fact checks (about 8 credits) before reading the founder's "no Firecrawl" rule. I have
not used it since.

## Next round (2027-01-01)

Supersedes "Not done" above for the weak answers and the ring sizes.

- **Founder's rule in the trade rows:** app orders are paid in advance, never refunded, and an order taken is
  made (FOUNDER_INSTRUCTIONS #107, #118). Warranty, resize, breakage, old gold and insurance terms now say
  the owner decides.
- **40 further questions** (`pool-count-4_new40.tsv`, committed at 08e4596e before the mend): the answering
  row is shown for 11 before and 27 after; 6 have a row that does not come up (M02, M03, M14, M19, M25,
  M40); 7 have no row named for them (M04, M08, M30, M33, M36, M37, M38).
- **The 60:** unanswered 7 before this round, 4 after (1 hidden, 3 missing): 6.7 %. FIT 50, WEAK 6.
- **Weak answers:** 23 new rows; 22 reach their question (`cold_enamel_life` does not). Most are our
  judgement, not a published source, and say what to measure or whom to ask.
- **No sheet found:** 21k pouring, trembler spring wire, Turkish marking law, labour prices. The rows say so.
- **Japanese and Chinese ring sizes:** from search excerpts only; chart hosts are blocked here.

These figures are not an independent score: I wrote the 40 and judged the 60 myself, knowing the pool.
"Shown" for the 40 means the row I had named for the question appears, not that a jeweller judged the answer.
