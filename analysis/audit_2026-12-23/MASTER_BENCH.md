# Better than a senior designer on MatrixGold: what it takes

Founder, 2026-12-23 (ledger #96): "our blender and agent combination need to be stronger and sharper and better than a combination of the
most senior jewelry designer using matrix gold or any similar software. if the current plan is not able to reach that then you
need to find a solution."

## Is the plan of the audit enough? No

The audit's fixes make the agent reliable. They do not make it a master. Where we stand, from our own records:

| Work | Against a senior's file | Evidence |
|---|---|---|
| Stones, seats, links, hinges, exact bands | near it | `agent/pieces/glbr0031/sheet.jpg` |
| Smoothness, closed solids | ahead of the two files measured | `analysis/designer_vs_ours/README.md` |
| Rich openwork and filigree | behind: 12 % and 33 % of the designer's metal surface (old path, 2026-10) | same |
| Sculpted heads, scrolls, layered leaves | behind: r4, r5 and r6 got 0 of 3 | `agent/pieces/rehearsal_r{4,5,6}`, `met446732/sheet.jpg` |

88 of 96 recorded misses are shape, count, place or depth (`analysis/proof_plan/runs/first_round_misses.md`). The hand is
not the problem, the eye is: a senior sees the piece after every stroke, hundreds of times. Our agent writes a script, rebuilds
the whole piece (40 s and more for a small ring), and looks a handful of times.

## The solution: six parts

1. **Live bench.** One Blender process stays open with the piece in named parts. Change one part, only that part is rebuilt,
   and the picture stands beside the photo from the photo's camera. Target: 10 s from change to picture, 100 looks in a job.
   Tried 2026-12-23: 0.1 to 0.4 s to swap a part of 0.3 to 1.0 million triangles, 6 to 9 s for an 800 px gold picture, on
   4 busy cores, no GPU. A look today: 62 to 70 s for a small ring (audit 01).
2. **Sculpting surface.** A control cage with creases (subdivision, as in MatrixGold's own SubD tools), with the edge flow of the form, and an
   optimiser that pulls it onto the photo's outline and part edges and onto a rough form when there is one. The agent decides the form, the machine
   does the hundreds of small corrections. `engine/cad/sculpt.py` has the surface and the fit; the agent cannot reach them.
   Limit, measured: no number of ours sees wrong depth in one photo. Depth comes from looks, trade rules or a rough form.
3. **Master library.** Every part that was ever accepted becomes a parametric part with handles for the photo: heads, galleries,
   shanks, filigree fields, granulation, rope, petals, scrolls, clasps. A part enters only with a test and a proven size range.
4. **A team for one piece.** A senior works alone. Here one lead splits the photo into elements, several designers build them at the
   same time on the same camera, and an art director who builds nothing says what is worst after every round. All on Opus 5.6.
5. **Head to head.** The only proof. The same design by a real designer and by us, same camera, same gold, names hidden.

6. **The designer's standard.** The shared files say what a good STL is: walls, crisp edges, richness, regular seats, finished backs. One page the
   agent reads before it builds, one measurement of its finished file. Today only walls, sizes and smoothness are held against them.

## When may we say "better"

On at least 10 designs with a real designer's file, never used to build a tool, most of them sculpted or filigree:
- readers who do not know which is which pick ours as closer to the photo and better made **at least as often** as the designer's;
- ours is not worse on any measured axis: detail, thinnest wall, stones held, weight, finish, castable;
- each within the hour;
- then a human senior jeweller looks at the same pairs, and a caster casts some. Readers of ours are not a jeweller's eye.

**There are no such 10 files** (founder, 2026-12-23, ledger #100: the shared files are all there are, and they are meant as the standard of a
good STL). So what we can prove now is less, and we say it that way: ours **meets the designers' measured standard** (part 6), wins or
loses named practice pairs, and passes the founder's 11 photos and the sealed ones. "Better than a senior" stays unproven until a
human jeweller judges finished pieces or a designer builds the same new photos.

Until that table exists nobody says that we are better. Free sculpture (faces, animals) is the uncertain part; stones, precision,
weight, checking and speed are where we should pass a senior first.

## Order

| Step | Who | Done when |
|---|---|---|
| A live bench | session "live bench" | 10 s a look on three finished pieces, also from inside the agent's walls |
| B sculpting surface | session "sculpting surface" | a wrong head fitted to a photo, error before and after in mm, castable |
| C master library | session "master library" | the parts list with gaps, then parts, most wanted first |
| D head to head | session "head to head" | the test runs on designs we have, and shows where we lose today |
| F the designer's standard | session "the designer's standard" | the stripped copy of a good file is told what it lacks, no good designer file is blamed, and our pieces are ranked against it |
| E pilot | Opus 5.6 sessions, after A | the head of `panther` and the carved leaves of `scrollband` again, the new way, from the photo alone (release `gate-meshes`, `<name>.input.png`; never the designer's file); blind readers compare old build, new build and the designer's file. Not the museum panels: the founder calls them unclear (#98). Not r4 and r5: their photos are not here |

The pilot decides. If the new way does not clearly beat the old one there, the plan changes again before more is built on it.
Running already and part of this: 01 (measured outline), 02 (form fitted to the photo), 03 (pave as in the photo), 06 (thin
work), Blender skills (scrolls, layered leaves).

Limits that stay: no raw 3D-sketch surface is ever delivered (#59); no learning by spending (#49); no Claude API (#95); no
paid step without a price and a yes (#71).
