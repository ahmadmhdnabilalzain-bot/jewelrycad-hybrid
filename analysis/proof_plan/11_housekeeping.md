# Brief 11: Tests that cannot fail, documents, knowledge tables

**Do:** package J (`analysis/audit_2026-12-21/packages/J.md`).
- First the tests that cannot fail (TESTS, GEOM, JUDGE, ORCH, STONES items): a test that passes on broken input hides bugs.
- Then the knowledge tables: check each number against an opened source and write the source next to it. If the code uses the
  number, list the effect and do not change the limit without proof.
- Then the documents that say untrue things: README, CHECKPOINT, PLAN. Keep the ledger's rows; never rewrite an instruction.
- Do not delete large files or anything under `analysis/` in this pull request: list them.
- Leave alone the files other briefs own; a finding there goes under "Needs".

**Ends when** every finding is fixed with a test, or shown to be wrong, or listed under "Needs".
