# Rules for every session of 30 December

You are a sub session. The lead is session `session_013JoX2dZotL6wmxp6S1NcyY`; the order in your first message says what is yours. The founder is asleep
and has approved the plan of `HANDOVER.md` section 5 (ledger #121). **Ask nobody; decide on the safe side, write the decision down, go on.**

1. Read first: `HANDOVER.md` sections 2, 3, 8, 9, 10, then the page your order names. Nothing else until you need it.
2. Work on your own branch only (`claude/night-...`, from your order). Commit small, push often. Never push to another branch, never to `main`,
   never force. No pull request: the lead integrates.
3. Report with `send_message` to the lead, at most three times: a blocker the lead must settle, a finished part, the end. A report is short: branch, hash,
   what is now true, tests run with their result, what is NOT done. Only "finished" hashes; say so when something is not.
4. Before the last report merge the newest `claude/eloquent-mccarthy-i5h0l3` into your branch and rerun what it touches. Leave a page
   `handover/night/<your name>.md` (under 60 lines): state, numbers, traps, next steps.
5. **Never** loosen a limit, skip a test or rewrite an expectation to get green. A test that is out of date is reported with the reason. A new check must
   refuse a planted fault and must not refuse a true designer file.
6. A fault you find outside your order: mend it if it is small and nobody else's (the orders are listed below), else report it.
7. Tests are scripts: own folder, `PYTHONPATH=engine`, `python -P` in `engine/cad` and `engine/bench`. Three at a time, split the slow ones, long ones in the
   background. Not the whole suite: the lead runs it on GitHub's machines. Do not start GitHub workflows yourself.
8. No subagents, no Claude API, no paid tool (Tripo, Runpod, Google) unless your order says so. No new dependency. No Rhino or MatrixGold code.
9. The repository is public. Never commit: brand (CB) build files, traces or pictures; keys; private data; designer files; a new photo without a licence line
   in `tools/image_sources.tsv`; model names. A hole in security goes to the lead by message, not into git.
10. Closed to you: `holdout_targets.zip`, `training_designer_stl.zip`, the repository `jewelrycad-private`, `knowledge/exam` answers.
11. Commit messages end with your own attribution lines. When done, stop: do not look for more work.

| Session | Files it owns tonight |
|---|---|
| merge-a | camera, `bench.start`, general body from a photo, worn and linked parts |
| merge-b | stone settings (claws, bezels, fancy pavé), likeness and judging |
| merge-c | sculpting surface, part library, network surfaces, galleries |
| merge-d | lettering, knowledge masters and craft, pavé field, the hour limit |
| reds | `detail_metrics.coarse_faceting`, piece categories, `crevices` |
| casting | `castability.py`, thin patches, wires, declared walls |
| freeform | `engine/cad` free form, ripples |
| light | `bench/versions.py`, `lighten`, shown loss |
| pictures | customer pictures, outline of a transparent picture, hand-over of the setting record |
| findings | `findings_table.md` and what is open there |
| pool-1, pool-2 | `knowledge/` (1: worn and linked kinds; 2: open questions, casting, settings) |
| ram, griffin | their sculpted heads |
| piece-1 to piece-4 | their pieces under `agent/pieces/` only |
