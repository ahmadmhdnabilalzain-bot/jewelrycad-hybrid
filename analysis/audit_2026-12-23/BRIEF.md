# Audit of 2026-12-23: brief for every audit session

**Why.** The target is: one photo of *any* jewelry becomes a castable, checked gold STL that is *the same piece*, in at most
one hour, by an agent working alone. After two months it is not reached: of the never-seen photos tried, none was finished
within the hour. This audit answers two questions: what is wrong, and **what is missing**.

You own one slice. Its files are the list under your slice's name in [`slices.json`](slices.json). Read first, quickly:
`HANDOVER.md` (sections 1, 3, 6, 8), `agent/METHOD.md`, `agent/EXAM.md`, `analysis/proof_plan/runs/first_round_misses.md`,
and the packages of the earlier audit named for your slice.

## What to do

1. **Read every line of every file in your slice yourself.** No subagents, no skimming, no grep in place of reading. Tables
   (csv, yaml) of more than 400 lines may be checked with a script; say so.
2. **Prove what you report.** Run a small probe and quote its output. A finding is CONFIRMED (a probe shows it), TRACED
   (read through the code, with the lines) or SUSPECTED. Never report style, taste, or a helper you would name otherwise.
3. **Earlier audit:** `analysis/audit_2026-12-21/packages/` holds 291 findings. For the packages of your slice, give each id
   its state today, from the code and not from a status page: `fixed`, `partly`, `open`, `moot`, with file:line as proof.
4. **Ask of every tool and rule:** would an agent that has only this repo, one hour, and a photo nobody has seen find it, use it
   rightly, and get the right shape? A tool that works only on the piece it was written for is a finding.
5. **Say what is missing**, not only what is broken.

Look hardest for: a check that passes a bad piece, or refuses a good one; numbers tuned on one piece; code that nothing on
the way to a customer uses; steps that cost minutes of the hour; pages that contradict the code; errors swallowed;
tests that cannot fail.

Severity: **P0** a wrong, unsafe or falsely passed product. **P1** stops the target (a never-seen photo, the same piece,
castable, one hour, alone). **P2** should be fixed. **P3** minor. At most 25 findings: the ones that matter, merged by cause.

## What to hand in

One file, `analysis/audit_2026-12-23/findings/<slice>.yaml`, valid YAML, nothing else changed in the repository:

```yaml
slice: 01_agent
files_read: 106            # and list under not_read what you did not read, with the reason
not_read: []
missing: |                 # at most 12 lines: what is missing in this slice for the target, the biggest first
findings:
  - id: AG-01              # two letters of your slice, and a number
    severity: P1
    state: CONFIRMED
    title: one sentence, the fault and not the fix
    where: engine/x.py:120
    evidence: what was run and what it printed, or the lines that prove it
    effect: what it does to the target
    fix: the smallest change at the cause, and the test that fails without it
    minutes_saved: 0       # of the hour per design, when it is about time; measured or estimated, say which
    effort: S              # S under an hour, M half a day, L more
earlier:                   # id: [state, proof]
  CAD334-01: [fixed, engine/export.py:820]
```

Security holes in the web app, payments or keys: **not** in the file (this repo is public). Send them in your message.

## Rules

`analysis/proof_plan/RULES.md` holds, with these changes: base branch is `claude/eloquent-mccarthy-i5h0l3`; commit your one
file, push it to your own branch, **open no pull request**. This phase changes no code. Never: a GitHub workflow, a paid
call (Tripo, Runpod, model APIs), a file named holdout, a customer's data. Setup: `uv sync`; for pictures `bash render/setup.sh`.
Run a test file as `tools/ci_shards.py` does, with `PYTHONPATH=engine`. The machine has 4 cores and 16 GB: one heavy build at a time.

**Then stay ready.** When the file is pushed, send the lead session a message of at most ten lines: the branch, the counts by severity, your three
worst findings, the one missing thing that matters most. Your next message from the lead will be fixes in the same slice.
