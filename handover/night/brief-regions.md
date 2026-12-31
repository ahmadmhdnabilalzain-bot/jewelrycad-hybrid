# Night: Turkish, Gulf and Islamic pages (`claude/night-brief-room`, on fd51d9e9)

## Cause
- A brief already names a region row for every kind, through the row's `for` (tried with a made-up new row).
- The read-first page was full: it printed every place of a region for every kind. An earring page read as Turkish
  was 6,663 words, Gulf 7,085 (limit 6,000); no test measured earrings.

## Changed
- A place in `map_turkish`, `map_gulf`, `map_islamic` may say `only: [bracelet]`. Another piece gets its rows named by
  key at the end of the page, not printed. No row removed or reworded, no limit raised.
- The cutter reserved 60 words for a heading of about 75; it now reserves the heading's own length.

## Rows of the region's own file, before -> after
Briefs name: Turkish 23/23 -> 23/23, Gulf 23/25 -> 23/25, Islamic 19/29 -> 19/29, for every kind (same keys).
Page rows printed (the rest of 23 / 25 / 28 are named by key) and page words:

| kind | Turkish printed | words | Gulf printed | words | Islamic printed | words |
|---|---|---|---|---|---|---|
| ring | 23 -> 11 | 4758 -> 3294 | 25 -> 14 | 5530 -> 3417 | 28 -> 22 | 4606 -> 4015 |
| signet | 23 -> 11 | 4935 -> 5714 | 25 -> 14 | 5517 -> 5973 | 28 -> 22 | 5854 -> 5871 |
| bangle | 23 -> 21 | 5815 -> 5467 | 25 -> 18 | 6105 -> 5291 | 28 -> 22 | 5757 -> 5196 |
| earring.drop | 23 -> 12 | 6663 -> 5777 | 25 -> 13 | 7085 -> 5849 | 28 -> 12 | 6575 -> 5359 |
| pendant | 23 -> 12 | 5060 -> 5908 | 25 -> 13 | 5638 -> 5986 | 28 -> 25 | 5327 -> 5004 |
| necklace | 23 -> 15 | 5475 -> 5950 | 25 -> 17 | 5787 -> 5995 | 28 -> 26 | 5335 -> 5016 |

Some pages grow in words because their answers are now cut less.

## Still over
An earring stud: Turkish 7,231 -> 6,345 words, Gulf 7,554 -> 6,415 (Islamic now fits). With no style it is already
5,019 (stays, child and earring maps). Not held by a test.
