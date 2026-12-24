# fix-04: audit slice 04_castable (does the sign-off's "castable" hold)

## Branch and hashes
`claude/audit-04-castable`
- Last code hash: **ab6cdaf5**. Later commits add only this note. No WIP commit on this branch.
- Since 569d7d8e: 61ffd944 hollowing drills 2.0 mm (was 1.6), 9cba76cd short thin wires refused, b6a68be8 declared
  ring wall (`Order.wall_mm`, `--wall`, check `wall.declared`), 53b75280 and ab6cdaf5 fault bank only.
- **Not for merging:** d2f6d486 (fix-27, `claude/fix-27-reader-answers`, `medial_class` blend). I agreed to it on
  `test_flow_steady` and `test_castability`; `test_nonring` never finished with it (stopped at 1 h). Treat it as WIP.

## Tests
Run from `engine/`: `PYTHONPATH=. uv run python <file>`.
- Green at 9cba76cd (`castability.py` unchanged since): `test_hair_wire`, `test_thin_wall`, `test_castability`,
  and the 11 designer practice files (same verdicts as before the wire rule).
- Green at b6a68be8: `test_declared_wall`, `test_final_check`, `bench/test_sign_off_written`,
  `bench/test_quick_check`, `bench/test_sign_off_complete` (19 min on a loaded box), `test_jeweller`.
- Green at 61ffd944: `bench/test_hollow`.
- **Not finished:** `test_nonring` on the tip (still running when this was written; never seen to finish).
- **Not re-run since 569d7d8e:** `test_jeweller_handover`, `bench/test_bench_finished`, `bench/test_bench_brief`,
  `test_flow_steady` (on this branch's `castability.py`), the CAD suites.
- `bench/fault_bank.py` exits 1: it has rows that are planted and not caught (below).

## Done
- `analysis/audit_2026-12-23/findings/04_castable.yaml` has a `status:` block: 14 of 16 fixed (CS-03 on fix-23's
  branch); CS-07 moved to slice 05, CS-16 handed to fix-23.
- After the audit (#108): wall and part findings also read on large flat faces (262b1ce4); wires standing free
  under 0.15 mm both ways fail; stone count and bought chain held at sign-off; spec sheet read back.

## Wrong or weak
- **Undeclared thin ring walls only warn** (`final_check.check_wall`); the ruling below is not built.
- `check_wall` reads plain rings only: not two-finger or swivel rings, not pendants or other hollows. An
  undeclared hollow of 0.5 mm or more passes. Its 1 mm2 patch floor and 0.5 mm edge margin are assumptions.
- A scooped back is stated nowhere on the spec sheet and declared nowhere.
- A plain band rippled 0.05 to 0.2 mm signs off (owner: slice 06). Rows `open: ripple ...` in the bank.
- A narrow gap, hidden or open (tried at 0.08 mm), is a note ("may fill"), never a refusal.
- Beads on one side and a stone held by two beads are not caught (sent to fix-08). One stone missing is caught
  only when `Order.stone_counts` is filled, and nothing fills it yet (with slice 06).
- The fault bank's seal-with-ordered-text row stops in `bench.words` without slice 11's e556c501.
- The message of 682c891c (reverted rule) describes designer files; the lead said leave history as it is.

## Pending, in order
1. **Undeclared walls (lead's ruling):** under a stone's seat an undeclared thin wall is an open line until the
   builder declares it, refused only below the designers' thinnest there (0.24 to 0.27 mm); elsewhere refused.
   `engine/final_check.py` `check_wall` (the `TODO(lead)`): it needs the stones, to know what is under a seat.
   Done when a test refuses an undeclared 0.2 mm wall under a seat and a 0.38 mm wall away from any seat, and
   keeps a 0.3 mm one under a seat open. Change `test_an_undeclared_thin_wall_is_told` with it.
2. Run `cd engine && PYTHONPATH=. uv run python test_nonring.py` alone, no time limit; then with d2f6d486.
3. Builders of pave and hollow pieces set `Order.wall_mm`; the sheet states a scooped back
   (`engine/cad/freeform_function.py` `_scooped_back`, `bench/checklist.py` `sign_off`).
4. Fill `Order.stone_counts` from the photo reading (key `stones_inferred`), with slice 06.
5. Rebuild and re-check ALL finished pieces once, after this and fix-08's finished-mesh check are merged. None
   was rebuilt. Name any that now fails.
6. After group 7 merges: add `bench.standard.sign_off_lines(metal, elements)` to `sign_off`'s notes (see the
   findings file).

## Decisions and numbers
- Wire rule: thin means medial radius under half the 0.15 mm printer feature; it must be round (not a blade)
  and run at least three times its thickness.
- `WORN_WALL_MM` 0.5 is `casting_rules.csv cast.wall.abs_min`; it decides what is said, the floors are unchanged.
- A 0.38 mm wall on a face nothing wears is over the plate floor (0.25) and is no fault.

## Traps
- `bench/fault_bank.py` needs `python -P` (bench's `units.py` shadows the engine's) and at most `--jobs 2`.
- `test_nonring` takes about 7 GB and more than an hour beside other work.
- The fine sampling for wires is a second field for `free_hair` only. Putting it in the main samples shifted the
  grades and failed a designer file.
- Keep designer file names and features out of commit messages.

## Lost with this machine
- Scratchpad scripts only: the designer exam (runs `castability.analyse(..., designer_file=True)` per file of the
  training zip release asset, never the holdout), timing and wall probes. Each is a few lines to write again.
