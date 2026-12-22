# Brief 14: Whole test suite on the joined code

**Do:**
1. On the base branch run every test file the way `.github/workflows/ci.yml` does, each in its own process with a time limit, as
   many at once as your machine carries. Record file, result, seconds, peak memory.
2. For each failure find the cause: a real bug, an outdated test, or this machine. Fix it only if the file belongs to no other
   brief; otherwise report it with the exact cause and a suggested fix.
3. Test files over 5 minutes: say what makes them slow and make them faster without checking less.
4. Tests that depend on order, clock, network or each other: fix them.
5. Repeat on the newest base each time the coordinator session asks.

**Ends when** the table of all test files is in the pull request, every failure explained, and the whole suite's time stated.
