# Independent count of the knowledge pool, third set (300 questions)

Pool measured: commit `3351760bd76357f3dd8fc9e3773f1d965bc58701`. Nothing in the pool was changed.

## Result

Critical questions with no answer reaching the designer (missing + hidden): **8 of 135 = 5.9 %** (95 % interval 3.0 to 11.3 %).
The founder's limit is 2 to 3 %. The estimate is about twice the limit; the low end of the interval touches it.
Not a clean answer (weak, hidden, missing, wrong) on critical questions: **19 of 135 = 14.1 %**.

| level | n | FIT | WEAK | HIDDEN | MISSING | WRONG | missing + hidden (95 %) |
|---|---|---|---|---|---|---|---|
| critical | 135 | 116 = 85.9 % | 10 = 7.4 % | 3 = 2.2 % | 5 = 3.7 % | 1 = 0.7 % | 5.9 % [3.0, 11.3] |
| useful | 131 | 95 = 72.5 % | 17 = 13.0 % | 8 = 6.1 % | 11 = 8.4 % | 0 | 14.5 % [9.5, 21.5] |
| rare | 34 | 18 = 52.9 % | 4 = 11.8 % | 5 = 14.7 % | 7 = 20.6 % | 0 | 35.3 % [21.5, 52.1] |
| all | 300 | 229 = 76.3 % | 31 = 10.3 % | 16 = 5.3 % | 23 = 7.7 % | 1 = 0.3 % | 13.0 % [9.7, 17.3] |

The first two sets (critical 6.9 % and 17.4 %) used other questions and another pool, so the change is not proof of gain by itself.

## Ten worst holes

1. Turkish gold coin diameters are wrong (Q125, `tr_coins`): see below.
2. AI-made pictures: no list of impossible details and no way to repair floating stones (Q275, Q276 missing).
3. Reading a photo: nothing on mirroring or keeping asymmetry, or how to correct tilt (Q277, Q278 weak).
4. Price to the customer: no making charge, CAD or print price, or workshop loss (Q151, Q299 missing; Q291, Q292 weak).
5. Head ornaments: tiara weight, tikka sizes and joining plaques are in the pool but the search does not show them (Q098, Q099, Q101, Q102); circlet in sections missing (Q103).
6. Turkish or EU ring size to millimetres: missing (Q020).
7. 9k: no density, so no metal comparison with 18k (Q201 weak, Q211 missing).
8. Names a Turkish or Gulf customer uses: Akarsu, Hurrem ring, sovereign weight, Maria Theresa thaler (Q119, Q149, Q127, Q129 missing).
9. Common ring forms: split shank weak; rolling and puzzle rings missing (Q010, Q012, Q024).
10. Enamel and cord: which karat and solder take hot enamel is hidden (Q264); cold against fired enamel and cord or leather end caps are missing (Q265, Q176).

## Wrong

**Q125, row `tr_coins`.** It says the Turkish coin diameters "differ between sources (about 18 to 22 mm, ziynet to 30)".
The Turkish Mint publishes one fixed diameter per coin: <https://darphane.gov.tr/cumhuriyet-altini-uretimi>.
Ziynet quarter, half, full, 2.5 and 5: 18, 22, 30, 40, 45 mm. Sikke (Altın) quarter, half, full, 2.5 and 5: 15, 18, 22, 27, 35 mm.
The sikke quarter (15 mm) is outside the row's range. The row does say to measure the customer's coin.

## Weak groups (small groups, wide intervals)

| group or kind | n | missing + hidden | not FIT |
|---|---|---|---|
| head ornaments | 7 | 71 % | 71 % |
| karats and alloys | 12 | 33 % | 42 % |
| cufflinks | 6 | 33 % | 33 % |
| photo reading | 15 | 27 % | 53 % |
| Turkish pieces (kind turkp) | 7 | 29 % | 57 % |
| rings | 24 | 17 % | 33 % |
| size, weight, quoting | 14 | 14 % | 36 % |

Strong: pendants 12 of 12 FIT, openwork 7 of 7, bangle kind 11 of 11, bracelets and bangles 15 of 16.

## How it was measured

- 300 questions written before anything of the pool was opened; SHA-256 `b4ef0ae22025ddd13f54040d2c0f241beccf214efe3d5bb66bb911458fa1804b`,
  committed in `43db4c58` (`pool-count-3.sha256`). Check: `sha256sum handover/night/pool-count-3_questions.md`.
- Each question asked as written by the agent's road: `uv run python tools/pool_count/independent/run3.py <repo> <dir with assign3.json copied as assign.json>`.
- A second run of that script gave the same pages and the same answers on 299 of 300 questions; on Q256 a second, extra row
  came in one run only. The verdict there rests on the row both runs returned.
- Rows on the piece's "read first" page and related lines count as shown. The "NOT SURE" nearest rows do not count;
  counting them would move 1 question (Q098) out of HIDDEN.
- Every answer judged by hand by one judge: `pool-count-3_verdicts.tsv`. A script confirmed that each cited row or line was
  shown (FIT, WEAK, WRONG) or not shown (HIDDEN).

## Limits

- One judge, no second reader. The intervals cover sampling only.
- The first pass marked rows hidden that were on the "read first" page. All non-FIT verdicts were then rechecked against
  the full page text and 12 changed. A random 30 of the FIT verdicts were re-read and none changed (Q145 and Q287 are borderline); this was the same judge.
- MISSING was checked by keyword search of the pool, so a differently worded answer could be overlooked.
- The kind of piece for each question, which picks the "read first" page, was assigned by the examiner (`assign3.json`).
