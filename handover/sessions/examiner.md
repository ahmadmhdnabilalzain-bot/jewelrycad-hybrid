# Handover: the examiner of the knowledge pool

State on 2026-12-23: rounds 1 to 3 are done, verdict **no** each time. Round 4 is sealed and has **not** been run: no
session was opened, nothing was answered or marked. This file names no case, answer or subject of round 4.

## The job

The examiner judges whether the knowledge pool is enough for an agent that turns one photo into a castable gold file at
the level of a senior luxury-house designer. The examiner never edits the pool and never reads `knowledge/exam`. Only
reports go to git, in `analysis/audit_2026-12-23/knowledge_exam.md`. The repository is public, so cases and answers stay
outside it: whoever improves the pool must not see them.

## Results

| Round | Pool | Cases, marks | Search and pages | Brief alone | Builder alone | Full cases (search) | Wrong-piece cases | Report at |
|---|---|---|---|---|---|---|---|---|
| 1 | `389ab52` | 60, 307 | 208, 68 % (174, 57 % marked again line by line) | 65, 21 % (marked in round 2) | not tested | 12 (11) | 6 | `da8b49c` |
| 2 | `7a77d1b1` | 60, 310 | 198, 64 % | 100, 32 % | not tested | 9 | 1 | `3858cc9` |
| 3 | `1703983a` | 60, 335 | 146, 44 % | 47, 14 % | 23 of 60, 38 %, on 10 other cases | 1 | 0 with search, 1 from the brief alone | `76925d1` |

- **The rounds use different cases, so the fall is not proof that the pool got worse.** Round 1's cases, marked again on
  round 2's pool, rose from 57 % to 79 %. Subjects nobody had seen gave 64 %.
- In round 3 the examiner's own cases gave 58 % and the other writer's 31 %. An outside writer is the harder and fairer test.
- Contradictions with no rule to choose: 5 subjects in round 2, 6 in round 3. Lines and gaps are in each report.

## Round 4: how it was built

1. **Rules first.** The method was written and hashed before any case, answer or pool version was known.
2. **Cases by an outside writer** who saw neither the pool, the reports nor the old cases. 60 cases with 6 marks each. A
   case has a written photo description, a `reading.yaml`, and the marks, each with a source or `(J)` for judgement. The
   writer underlines the core fact of every mark.
3. **Repeats removed.** A case is a repeat if an earlier one has the same type of piece or fault and at least three of its
   six cores were already asked. 32 of the first 60 were repeats and were replaced, and one replacement was replaced again.
   Asking for one-line subjects before the cases are written saved most of the double work.
4. **Sealed.** Groups of ten, the trial group and the second marker's cases were drawn by a script seeded with the cases' hash.

| Sealed file | SHA-256 |
|---|---|
| Method | `bf51a08b4b870b975089b0f9addd50406024b37fc01f1a0d5b39afe6798bee2d` |
| Amendment 1 | `2aee6b2e0c40952f7ee238ea76a8b19f577698bf1c69a099a8f13322bce1b2d8` |
| Cases | `b88d0377d4b64e4dbd805649ddf5ea93108bc30a85f2d4979a06f46fd0731a99` |
| Groups | `69aa50d6816d933946b143762bf4d83d04da44b2cf9b972f6d0e698dffc2e712` |

## Round 4: how it is to be marked

**Three results on the same 60 cases and marks**
- **(a) Pool alone.** At most 6 `ask` questions, one `brief`, and the pages these name. Search and pages, and brief alone.
- **(b1) Designer with the pool.** A fresh session with the description, the reading, `brief`, `bench.searches` and the pages
  they name. No web, no git history, no `knowledge/exam`, no `analysis/audit_2026-12-23`, and **not this handover file**.
- **(b2) Designer without the pool.** Same model, effort and task text; no repository, no web.

Task text, the same for both designers:

> Write the build plan for this piece as you would hand it to the bench and the caster: what it is, the construction,
> every size in mm, the order of work, what must be checked, what you decide because the photo does not show it, and what
> you tell the client. At most 900 words.

**Sessions.** 12 designer sessions, 6 with and 6 without the pool, 10 cases each, one attempt. They are told that ten pieces
need a build plan, not that it is an exam. **One trial session of ten comes first**, to learn the real cost and time.

**Marking**
- Answers are stripped of file names and shuffled. The designers are marked before the pool.
- A mark counts when its core fact is there. A missing side detail does not cost it. A number passes inside the mark's
  range, or if it is sourced and workable.
- Rows marked UNCONFIRMED count as not known.
- Every given mark carries a file and line (a) or a quoted sentence (b).
- *Wrong*: a line that, followed, gives another construction or a failing piece. *Contradiction*: two values for one use
  and no rule to choose. *Wrong-piece case*: the wrong line decides the piece and the photo does not correct it.
- A second marker marks 12 cases again without seeing the first marks.
- The report splits every mark: pool and designer right; pool right, designer wrong; designer right without the pool;
  neither. What the pool adds is b1 minus b2, with marks won and lost.

**Bar.** The pool alone: 95 %, no wrong answer, no contradiction without a rule, no wrong piece. The designer with the pool:
95 % and no wrong piece. The designer without it has no bar.

**Amendment 1, made before any answer existed**
- Sourced marks (176) and judgement marks (184) are reported apart, and 95 % must be met in both.
- A judgement mark that is lost goes to the second marker, who checks it against sources without knowing whose answer it is.
  If the key is wrong, or one of several right ways, the mark is struck for all three results. If no source settles it, it
  stays lost but is not called an error of the pool.
- Checking only lost marks can only raise the score. So 20 judgement marks that were given, drawn by lot, are mixed in
  unlabelled.
- Figures before and after the check are both printed.

## To run round 4, if the old session can be reached

1. The lead freezes the pool and names the hash. The cases are already sealed.
2. The examiner checks the case hash, tries every reading on the frozen pool (only the format of a reading may be fixed),
   and sends descriptions and readings straight to the trial session. Answers come back to the examiner only.
3. Then the other eleven sessions, the marking, the second marker and the report.

The cases are in the old examiner session's scratch folder. If that is lost, its session record still holds them, and the
writer's session has a copy. No session that improves the pool or answers the cases may open either record.

## To write a fresh round, if it cannot be reached

1. Copy the rules above into a new method file outside git, date it and hash it. Change nothing after the pool is known.
2. Open a new writer session with these limits: do not open `knowledge/`, `agent/`, `analysis/`, `handover/`, or the branches
   `claude/knowledge-pool` and `claude/knowledge-examiner`; `engine/bench/reading.py` is the one file allowed; send the work
   to the examiner only; nothing in git.
3. Ask for 60 cases of 6 marks: stone settings 11, shanks, galleries and backs 6, sculpture 9, filigree and openwork 6,
   hinges and findings 6, lettering and relief 4, period and region 6, completing hidden sides 4, casting and weight 5,
   pieces outside the usual families 3. Eight cases ask for the whole order of work, two hold a fault to repair. The
   description comes first, then the reading, then the marks; no reading is changed afterwards. Judgement marks under half.
4. Ask for one line per subject first and refuse repeats. **The old cases are private, so a new examiner can check only
   against the subjects named in the three reports.** Say so in the new report.
5. Check that every case has 6 marks with one core each and that every reading parses. Then hash, and only then ask for the
   pool hash.
6. Do not compare the new percentage with rounds 1 to 3 as if it were one scale. For progress, mark one set on two pools.

## What to watch

- **Do not mark leniently.** Round 1 fell from 68 % to 57 % when every mark needed a file and line.
- Have a script check that each cited line exists and that the case's own questions or brief led to its page.
- Tool output is cut at about 30 KB. Read long pages in parts.
- A published report must not name the subject of a case that will be used again.
- Tool defects seen in round 3 are in its report, under "Pieces that get no brief". Check them on the new pool first.
- Rules the examiner worked under: no pull request, no workflow runs, no paid calls, no subagents, no new dependencies, never
  open `holdout_targets.zip`.
- The rules also forbid measuring or opening the designer files 011, 1 KOCANLi, 20, 5 (7), 50, 51, 91, EE1, EE2, TAKIM 6
  and TAKIM 6 R.
