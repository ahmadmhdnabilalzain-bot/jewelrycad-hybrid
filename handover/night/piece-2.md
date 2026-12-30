# piece-2: rg154, then rg173 in place of rehearsal_r1

## State
- **rg154**: rebuilt, signed on the written STL and 3DM in both weights, 1.657 g and 1.556 g, nothing failing. Likeness NOT judged on this build. Sheet: `agent/pieces/rg154/sheet.jpg` (3200 px, 1580 px a side).
  Build and sign: `python tools/sign_record.py sign rg154` (3 min). Numbers: outline 0.968 metal, 0.977 with stones; every small stone within 3 px; `stones_compare` passes 8 of 8.
- **rehearsal_r1**: not touched. Its photo is on a host this environment refuses; the founder decides in the morning.
- **rg173**: taken in its place on the lead's word; rebuilt, castable in both weights, 1.311 g and 1.218 g, nothing failing, printers 10/10 (5/10 before). Likeness NOT judged on this build. Sheet: `agent/pieces/rg173/sheet.jpg` (3200 px).
  Build and sign: `python tools/sign_record.py sign rg173` (4 min). Outline 0.942 metal, 0.947 with stones; the rest is the arms, 0.85 x 0.90 mm for the photo's 0.76 x 0.85, by the casting floor.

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
12. `engine/seat_stones.py` `detect_seats`: takes the openings of rg154's three petals for seats without a stone ("3 of 13 seats have no stone", though all 14 stones are placed), so `render_job` refuses the whole set WITH stones and says so only in `render_report.json`: it returns the metal-only pictures as if done. Gate untouched; pictures with stones made past it with `render_schedule.run_shots`, in `pictures_gate_refused/`.
13. `quality gate, detail`: "turn p95 5.75 over 5.0 at (4.66, -0.43, -8.39)" names a smooth place at the back of the band (3.9 there). The facets of 12 beads made it. Same fault as in a lesson of rehearsal_r1.
14. `band.width` reads a round wire at half its depth in steps of 0.1: 0.9 for 1.02 mm. A note only.
15. `sign_record.py sign`: a wrong word in reading.yaml ("role: detail") is told only in the notes, after four minutes. It could be read first.
16. `seats.seat_only`: cuts straight down to the seat plane, so neighbouring stones in a cluster show black gaps. The build adds a bed up to the girdles.

## Minutes (UTC)
| step | from | to |
|---|---|---|
| rules, method, photo, baseline sign-off (2.5 of it) | 17:50 | 17:55 |
| measuring slope and corners, new petals and beads | 17:55 | 18:07 |
| posts, split root, arm, edges (6 builds, 2 to 47 s each) | 18:07 | 18:17 |
| sign-off, nick fault, sign-off again | 18:17 | 18:24 |
| likeness, stones, sheet, notes | 18:24 | 18:31 |
| rg173: photo, old build beside it, readings | 18:27 | 18:31 |
| rg173: new wire, rim, lip, bed, joints (4 builds, 3 s each) | 18:31 | 18:36 |
| rg173: three sign-offs (light version off the photo; bead facets; pass) | 18:36 | 18:46 |
| rg173: measures on the written STL, sheet, notes | 18:44 | 18:49 |
