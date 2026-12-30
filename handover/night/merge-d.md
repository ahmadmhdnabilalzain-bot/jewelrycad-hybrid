# merge-d: masters and craft knowledge, the hour limit, pavé, reading burden

## State
- Step 1: masters 87b4895 merged, our `agent/skills/openwork.md` kept. The lead has it (d653088).
- Step 2: craft 3f2428f3 merged. Line 266 of `test_bench_brief` was red before the lettering work: the pool base
  (5ddaa90) lacked b527e77, so the length cut took every lesson.
- Step 3 (#114): no total limit. Steps have their own (60 min each), a hung step raises `StepHung`, the job is not
  closed and is taken up from the kept state. $25 and 400 turns stay.
- Step 4: closed, nothing taken. Border stones: worst open angle 85.1° (limit 150); fix switched off, 197 to 200.
- Lead's addition: `seats.pave_field(bead_d=)`, refused under 0.35 (resin, 18k/14k).
- Step 5: a brief prints 6 decided rows. A plain ring's hand-over demands 6 pages (was 14), ~51,000 characters.

## Not done
- `web/ENGINE_CONTRACT.md` still says one hour per design (`web/` is closed, #107).
- The older mesh pipeline keeps its 3 h (`gate_rules.LIMIT_SECONDS`); `estimate.py` still caps minutes at it.
- Nothing notices hand-overs that get no better; only a step that hangs alerts.
- `pave_field` takes no karat: the 21k 0.50 and 22k 0.55 bead floors are not enforced there.
- fix-01's "at most 2 pages" is not reached.
- rg154's build still puts its beads by hand; it can now pass `bead_d=0.36` (piece-2's file, not touched).

## Traps
- A worktree whose `.venv` is a symlink fails every build in the sandbox ("Can't bind mount"): copy it (`cp -al`).
- A test file whose functions take fixtures runs only as a script (`test_lettering*.py`, `test_handed_over.py`).
- `test_know`'s question bank is rank-sensitive: a few added words in a skill line pushed CONVENTIONS out of the top 8.

## Next
- Cut the brief's demanded pages further: shorter "Decided" rows.
