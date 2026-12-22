# Brief 10: Photo reader and judges

**Do:** package E (`analysis/audit_2026-12-21/packages/E.md`), all of it, most serious first. Check the current provider
documentation for schema and output limits before you change a request.
- Readings must be equally good for every kind of piece: today's checks and examples are mostly rings.
- An unreadable, blurred or non-jewelry photo gives a clear request for a better photo, never a guess.
- A cut-off or empty answer is an error with a reason, never a perfect score.
- No live paid call: test with recorded or made-up answers and list what only a live call can prove.
- Do not edit `web/` or `engine/job.py`: list what they need in the pull request.

**Ends when** every finding is fixed with a test, or shown to be wrong.

**Handed over from the packages (2026-12-22):** `engine/cad/compare.py` (about line 316) accepts a truncated answer; the
reading gives a cushion no length; `cad/intent.py` ignores what `compare.corrections` asks for on anything but a ring.
