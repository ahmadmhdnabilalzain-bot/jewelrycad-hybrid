# Where the minutes went: rehearsal r1, r2, r3

Sources: `log.md` and `NOTES.md` of `agent/pieces/rehearsal_r{1,2,3}`. Total = last minute stamp in the log.
"nl" = not logged: no time of its own in the log (counted as 0; any such work sits in another row).
`≤` = a bound: the gap may also hold other work. `∥` = work ran in parallel; wall time is counted once.

| cause | r1 | r2 | r3 |
|---|---|---|---|
| reading the photo / repo | 1 | 1 | 5 |
| camera | nl | nl | 3 |
| building | nl | 26 ∥ | ≤33.7 |
| sign-off runs and waiting | ≤21.1 ∥ | ≤26 | ≤5 |
| judge rounds | ≤24 | ≤4 ∥ | ≤14 |
| rebuilds, wrong first choice | nl | nl | nl |
| missing tools / root fixes | nl | 15 | 25 |
| other / unaccounted | 108.9 | 9 | 34.3 |
| **total minutes** | **155** | **81** | **120** |

A gap went to a cause when the entry closing it names that one thing. A gap with mixed entries went to
unaccounted. A logged run time took its share first; what was left over went to unaccounted.

## Where each cell came from (`m` = minute stamp; `a-b` = the gap)

### r1
- Reading 1: m1 (photo fetched, `uv sync`).
- Sign-off 21.1: m7-10 = 3 (m10: run of 237 s); m16-21 = 5 (m21: 315 to 330 s a variant, two at once ∥);
  m50-56 = 5.8 (m56: 350 s a variant; notes written in the same gap); m145-155 = 7.3 (m155; NOTES: 439 s).
- Judges 24: m10-16 = 6 (round 1), m29-35 = 6 (round 3), m38-50 = 12 (round 5). Each also holds any edits and builds.
- Unaccounted 108.9: m1-7 = 6 (m2 camera by hand, m4, m6, m7 read, m5 first solid: mixed);
  m21-29 = 8 (round 2 and a root fix); m35-38 = 3 (round 4 and a sign-off); m50-56 rest 0.2; m145-155 rest 2.7;
  m56-145 = 89 (no stamps: detail report, finer mesh, retracing signs, one-sign check, round 6, a sign-off,
  swivel merge, round 7).

### r2
- Reading 1: m0-1. Camera: stamped m1 too, no time of its own.
- Building 26: m1-14 = 13 (m14 "built"; holds hand-written shape code and the Blender setup of m6; other agents
  built the hanging group and perch ∥); m30-37 = 7 (second build fails at export); m57-61 = 4 (bead wire);
  m64-66 = 2 (third build stopped).
- Sign-off 26: m17-23 = 6 (includes a 112 s build); m46-57 = 11 (second build and its sign-off);
  m66-75 = 9 (third build result). NOTES: one sign-off is 480 to 600 s.
- Judges 4: m23-26 = 3 (m25, round 1); m63-64 = 1 (round 2 result; may have run beside the fixes ∥).
- Fixes 15: m26-30 = 4 (feathering, colour masks, pearls on pins; also piece edits); m37-46 = 9 (pinches);
  m61-63 = 2 (whole leaves, with test).
- Other / unaccounted 9: m14-17 = 3 (unexplained); m75-78 = 3 (write-up); m78-81 = 3 (base merge).

### r3
- Reading 5: m0-3 (read), m3-5 (m4, m5: choices from the photo).
- Camera 3: m5-8 (m6 own fit code, m8 done).
- Building 33.7: m9-10 = 1; m34-44 = 8 (m44: crevice closing about 8 min a casting); m75-90 = 13 (m75: "13 min a
  casting"); m107-120 = 11.7 (m120: up to 703 s a weight). The weights must have overlapped ∥: two such runs in a row do not fit 13 min.
- Sign-off 5: m10-15 (first sign-off).
- Judges 14: m23-25, m25-29, m47-51, m51-55 (packing and reading).
- Fixes 25: m29-34 = 5 (`openings.py`); m44-47 = 3 (cut-out); m90-107 = 17 (`needles.py`).
- Unaccounted 34.3: m8-9 = 1 (wrong back post and photo cut-out share it); m15-23 = 8 (detail fix and sign-off);
  m34-44 rest 2; m55-73 = 18 (round 3 edit, build, judges); m73-75 = 2; m75-90 rest 2; m107-120 rest 1.3.

## Largest causes (r1+r2+r3 = 356 min)
Unaccounted 152.2 (r1 alone 108.9). Then building 59.7, sign-off 52.1, judges 42; fixes 40 is close behind.

## What the logs cannot answer
- How long any judge round took by itself (packing, reading, waiting).
- What r1 spent in minutes 56 to 145, and its camera, building and tool time anywhere.
- Time lost to wrong first choices (r1 sunk signs, r2 skipped page, r3 back post): none is timed.
- Waiting apart from working: whether edits went on while a sign-off or readers ran.
- How much the second agents of r2 worked, and how long each one took.
- Whether the two weights of each sign-off ran together, except r1's first full result.
- Build time apart from sign-off time in most runs, and the r1 and r2 setup of Blender.

## One sign-off, profiled (rehearsal_r1, standard weight, 1.36 M faces, 4 cores)

| stage | seconds |
|---|---|
| casting analysis | 42 |
| quality gate (36 of them: the same casting analysis again) | 52 |
| write the files | 103 |
| check the written files | 33 |
| machine table (two more samplings of the skin, 38 and 44) | 97 |
| whole sign-off | 334 |

Since then the gate is given the analysis, and the files and the later samplings run beside it (`bench.side_by_side`).

## Before and after (same saved mesh, old code and new, 4 cores, 16 GB; `sign_off.json` identical but for file paths)

| piece | faces | before, s | after, s | memory beyond the built piece, after |
|---|---|---|---|---|
| rehearsal_r1 standard | 1,359,116 | 313 | 159 | 7.9 GB |
| rehearsal_r1 lightweight | 2,199,302 | 370 | 216 | 9.8 GB |
| rg230 | 240,668 | 47 | 23 | 1.9 GB |
| ring008 | 218,632 | 54 | 25 | 2.3 GB |
| rg154 | 181,618 | 47 | 27 | 1.8 GB |

Both weights of r1 one after the other: 683 s before, 375 s after. The two weights are different meshes, so no stage's
result is shared between them. Memory is the price: before, the two r1 sign-offs used 4.8 and 7.5 GB beyond the piece.
`SIGN_OFF_GB` caps what the side branches may claim; `0` gives the old one-process run.

## Again after the base took the cheaper skin sampling (PR 485)

Same saved meshes, `sign_off.json` identical to the base's. These replace the r1 rows above.

| rehearsal_r1 | base, s | this work, one process, s | this work, side by side, s | memory beyond the piece: base / side by side |
|---|---|---|---|---|
| standard | 259 | 209 | 136 | 4.8 / 5.2 GB |
| lightweight | 301 | 261 | 174 | 7.5 / 7.5 GB |
