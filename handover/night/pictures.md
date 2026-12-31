# Night session "pictures" (branch `claude/night-pictures`)

## State: four points done, merged with the lead's cd896b81 (merge d84637fb)

| # | What is true now | Hash |
|---|---|---|
| 1 | Customer light has a card in front and behind; black flags only behind the piece. Gate measure `dark_flat` ≤ 0.045 refuses a dark flat face. | 3250303 |
| 2 | A transparent picture's glow and soft shadow are no longer read as metal (`preprocess.without_glow`). | d4e1de7 |
| 3 | A lost setting record stops the hand-over ("setting record lost ... seats.join"). | d708a42 |
| 4 | Python work after Blender 110 s to 57 s for 8 pictures; pictures byte-identical. | 757a358 |

## Numbers
- dark_flat, old light: pendant N5 0.132, signet three-quarter 0.073 (refused), bangle 0.012, pave ring 0.016
  (passed). New light: 0.023 at most. Sheets: `analysis/night/pictures_*.jpg`; limits: `analysis/RENDER_CHECK.md`.
- Price of point 1: contrast in yellow 0.71 to 0.36 (pendant), 0.56 to 0.33 (pave), 0.65 to 0.40 (signet): under
  the advisory 0.45, over the blocking 0.12. A person should look at the sheets and say if the softer gold is right.
- Point 4, signet, 8 views at 3000 px, 4 cores: 687 s before, 588 s after; about 50 s of that gap is Blender's own
  variation. Path tracing was 511 s of 687 s. Parent peak memory 2.6 to 5.5 GB.
- Cycles tried against a 160-sample reference: no light tree (higher error, +0.5/255 on the plain ring, slower on
  the pendant), fast denoiser (more outliers), spatial splits and no tiling (same pixels, no gain). Nothing taken.

## Traps
- A second black flag reaching above the horizon (10 degrees) turned a bar's top face black; it stops at -4.
- Any mesh rebuild drops `metadata['seats']`: join bodies with `seats.join`. The check is at hand-over, not in
  `Piece.__post_init__` (fix-03 item 3), because pictures and the fault bank rebuild metal with `replace()`.
- The sheets' "before" is the old light on the same mesh.

## Not done
- The full set is still about 10 minutes: what is left is sampling, and taking it costs quality.
- Lost record: a PARTIAL loss does not stop the hand-over (gem_fit's open lines cover it). Not measured for
  neck10010, panther, rg154, rg173, rg230, ring008, met238030. Assembly joints arrived with the merge; the
  hand-over already carries them and `test_handover_fields` now checks their value.
- Glow: a see-through stone outside the metal with alpha under 250 loses its part; about 2 px of soft edge remain.
- Touched outside my order: one call in `engine/bench/start.py` (merge-a's), `agent/pieces` N6, rehearsal_r6, r7.
- Tests: the 29 files that call the changed code, image list, sign record, docs; not the whole suite. After the merge
  of e7a70783, four fail, none from this branch: `test_handed_over` (known red), and `bench/test_writing` (`_standard`
  now needs `digest`), `cad/test_locket` (wall 0.44 mm under 0.5), `test_jeweller` (reader retry: pop from empty
  list). The last three fail with the same message on e7a70783 alone.
