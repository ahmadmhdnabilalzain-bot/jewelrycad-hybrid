# piece-2: rg154, then rg173 in place of rehearsal_r1

## State
- **rg154**: rebuilt, signed on the written STL and 3DM in both weights, 1.657 g and 1.556 g, nothing failing. Likeness NOT judged on this build. Sheet: `agent/pieces/rg154/sheet.jpg` (3200 px, 1580 px a side).
  Build and sign: `python tools/sign_record.py sign rg154` (3 min). Numbers: outline 0.968 metal, 0.977 with stones; every small stone within 3 px; `stones_compare` passes 8 of 8.
- **rehearsal_r1**: not touched. Its photo is on a host this environment refuses; the founder decides in the morning.
- **rg173**: taken in its place on the lead's word; see below when done.

## Tool, check and pool faults
1. `thumb.wikimedia.org` refused (403) by the network policy; r1's photo is in no release and not in git. Told the lead, did not go round it.
2. `engine/bench/nicks.py`: calls the top of a standing 0.36 mm bead a nick 1.1 mm deep "in a plain face" (4 of 28 beads, sign-off refused). Its dome facets turn over 8 degrees, so the top is a sharp spot, and the quadric through the bead's shank falls away over it. A spot that stands OUT should never count. Went round it with finer beads (6 degrees a facet), limit untouched.
3. `engine/seats.py` `pave_field`: no way to give the bead's size; always 0.45 at 0.9 mm stones, where the photo has 0.32. This made "pave beads heavy". Beads are put again in the build at `meta['bead_frames']`.
4. No check sees a wrong slope: petals nearly flat instead of rising 1.15 mm passed the outline (0.966) and 3 of 3 readers. What finds it: shine against the round prong heads, and the corners of equal parts.
5. `bench.know "minimum wall 18k lightweight ring shank"`: NOT IN THE POOL, though METHOD section 6 tells the agent to ask it. The shank floor (1.0) is there under other words.
6. Smallest bead: three answers, 0.35 (VS-22), 0.40 (min.bead.18k), 0.43 to 0.65 (settings#pave_bead). Used 0.36 for the photo's 0.32.
7. `settings#pave_gap`: "a single row with beads between the stones: 0.35 gap". This photo's single row stands at 0.05. The photo won.
8. "how is a three prong head supported under petals": only sculpting pages. The brief has no kind for a flower ring and no page for metal petals; for a new round it quotes the piece's own old notes as the most similar piece.
9. `versions` found nothing lighter for a thin ring ("open_back takes out 0.0 %"): it needs its own `light=True`.
10. `stones_compare`: an outline drawn loosely round the row gives FAIL (11 stones, 37 % bare); drawn round the stones it passes. The tool says so in its text; its answer does not say that the outline is loose.
11. `look.outline` counts the stones' light holes and the photo's painted triangle as missing metal (about 0.01).

## Minutes (UTC)
| step | from | to |
|---|---|---|
| rules, method, photo, baseline sign-off (2.5 of it) | 17:50 | 17:55 |
| measuring slope and corners, new petals and beads | 17:55 | 18:07 |
| posts, split root, arm, edges (6 builds, 2 to 47 s each) | 18:07 | 18:17 |
| sign-off, nick fault, sign-off again | 18:17 | 18:24 |
| likeness, stones, sheet, notes | 18:24 | 18:31 |
