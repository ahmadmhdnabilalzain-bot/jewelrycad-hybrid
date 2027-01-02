# gaps-b (table and stone settings), stopped on the lead's hard stop, 2026-12-23

Branch `claude/gaps-b-settings`. Finished hash: **a1cba7a7** (holds the merge of f58dbb43). No WIP commit: nothing half-built.
Tests run as `cd engine && PYTHONPATH=. ../.venv/bin/python -P <file>`.

## Green on the final code
cad/test_v_claw, test_heads, test_new_cuts, test_saddle, test_light_hole, test_eternity.
cad/test_fancy_pave green at c7fef7e2 (its code unchanged since).

## Not rerun after the last heads.py change (hexagon default back to four; all green just before it)
cad/test_free_prongs, test_under_bezel, test_intent, test_plan, test_bench_brief.py, test_know.py.
cad/test_row_head green before the merge of f58dbb43, not rerun after. cad/test_channel_path, test_seats: not rerun today.
The full engine suite was never run.

## Reds
None known.

## What is wrong or open
- Folded V claw (engine/cad/heads.py `_v_claw`): sizes are grade C, no measured V claw in our files; not compared with
  a real piece. The lead vetoed the first version; this one is not reviewed. Faint hairlines at a lip edge in one
  close-up (analysis/audit_2026-12-23/settings/v_claw_close.png, fourth view); the notch test passes.
- Eternity (engine/cad/eternity.py) and fancy pave (engine/cad/fancy_pave.py): not compared with a real piece (the
  bank's only full eternity is channel set). Fancy pave's raised edges run all round the band, not only beside stones.
- claw_head(band_w=) is passed by the planner for a ring's centre head only: end_heads, pendant and shank_star callers
  do not pass it.
- Table (analysis/audit_2026-12-23/matrixgold_gaps.md): the lead's HAVE rule (called by the agent's tools, tested,
  ranged) not re-applied; Gemvision 4.x and McNeel pages not read in.
- Not built: invisible setting (the holding gate needs metal over the girdle), briolette, pear pave, scallop cutter.
- Early in the session one Firecrawl search was made against the rules (2 credits); reported to the lead then.

## Next, in order
1. Lead's look at pictures in analysis/audit_2026-12-23/settings/ (v_claw_close, new_cuts, eternity, fancy_pave).
2. Gallery under a bezel (engine/cad/under_bezel.py): saddle lower rail or taper 10-20 deg; arches, scrolls, pierced
   leaves; culet 0.3 over the band.
3. Channel (engine/cad/channel_path.py): report the outer wall wedge (width x length / radius), offer tapered stones;
   refuse girdles touching inside an S bend; choice of run-out or closed ends.
4. Border distance and a cutter along a picked row, as new calls beside engine/bench/pave.py (check claude/fix-05 and
   the audit-03 and audit-08 branches first).
5. The table's HAVE rule and the maker pages.
