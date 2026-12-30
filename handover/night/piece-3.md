# piece-3: met446732 (gold kada), then met451447 (granulated armlet)

## State
(being worked on)

## Tool, check and pool faults
1. A wrong count passes: the kada had 10 openings round its tube, the photo has 9 (phase fit over 47 and 91 mm of hoop); sign-off and 3 of 3 readers passed it. The sign-off only says "holes were not checked against a photo". Nothing compares the count or phase of a repeating pattern with the photo.
2. No tool unrolls a round hoop through the camera; I wrote one (scratch). It is what found fault 1.
3. The signed kada had a knife edge in the skin beside its hinge, down to 0.06 mm. The standard's checks never named it; the light version's quick_check did ("plate patch 0.062"). The same place in both weights: `thin_metal` samples it by luck.
4. `clay._wall_under` refuses a 0.06 mm cut with "the metal is 0.00 mm thick" where the line lies on the seam between two rolls; there is a millimetre of metal under it.
5. `sign_record sign` runs the two weights in two processes that each import build.py: an edit between them signs two different pieces under one record.
6. `sign_record sign met446732` needs the photo given by hand; it does not know the museum's address that NOTES.md holds. images.metmuseum.org now answers 302 to images2: a fetch without redirects writes empty files.
7. Pool, "hollow bangle drain hole investment removal": NOT IN THE POOL, but agent/skills/weight.md:75 answers it (two outlets, where, how large).
8. Pool, "openwork pierced tube minimum bridge 18k": gives a bezel's wall and filigree wire, not the metal between openings of a pierced sheet.
9. Brief: a hinge and a clasp have no name in the vocabulary, so the brief says "no rule, no page, no tool", though agent/skills/moving_parts.md:9 and engine/joints cover both. `relief.repousse_style` is the only name for chased work; `chasing` is not found, and the refusal offers chain.singapore as nearest.
10. `reading.yaml` `writing`: struck coins with script that nobody can read fit neither yes nor no.
11. analysis/opus_sculptor holds a second, signed head for this kada (its lessons on the neck and the left knuckle's root) that the piece's own notes do not name.
12. Nothing asks whether a piece with a hinge can open. The signed armlet (3 of 3) jammed after 1 degree: rear pin 19 degrees off the front pin. Two proofs now stand in the pieces (`opens.py`); a check for every hinged piece would be the cure.
13. The hole check found 14 wrong holes in the kada; good and fair. But it reads "closed" where glare or dirt hides an opening's edge, and gives no picture: I had to draw photo and build side by side at each place. It should write that picture.
14. `hollow.drain` reads the closed piece: a worn pin plugs a room that is open when the parts are cast (armlet, 6.9 mm3; the half by itself passes).
15. `quick_check` on 4.2 M faces: 18 minutes, 12.8 GB; two of three runs were killed beside another job. "quick" and the README's "about two minutes" do not hold there. It prints nothing until the end.
16. `sign_record` dies with exit 1 when one of its helper processes is killed for memory; the reason is only in standard.log. It resumes from its cache, which is good; nobody says so.
17. `Manifold.min_gap` with a long reach on millions of faces never ends (7 minutes, stopped): measure wide gaps from point to point.
18. `facets.report` names places but not the direction of the coarse turn; the armlet's were along the tube, two wrong cures first.
19. `preprocess.classical_matte` keeps a contact shadow as part of the piece; `look.outline` refuses a plain photo and wants a cut-out first.
20. `sign_record` writes standard.log only when a step fails and leaves the old one lying: while a new run goes well, the log still shows the last crash. It should clear it at the start.
21. The old armlet passed every check with a collar that stopped 0.06 mm short of the hoop on one side (it tilts with the clasp, the hoop does not). Only the machines' detail line showed it, as "0.01 at (29.7, -7.1, 34.5)"; what met there I had to find by cutting sections. A check that shows a section at each refused place would save most of my minutes.

## Minutes (UTC)
| step | from | to |
|---|---|---|
| rules, method, photos | 18:30 | 18:32 |
| kada: openings measured on the unrolled photo; old piece signed on today's code (6 min, beside) | 18:31 | 18:37 |
| kada: hoop new | 18:37 | 18:40 |
| kada: heads, 6 rounds of build and look (45 to 95 s each) | 18:40 | 18:51 |
| kada: both weights quick_check (5 min), facets and hinge edge mended | 18:51 | 18:58 |
| kada: first sign-off of both weights, armlet beside it (26 min) | 18:58 | 19:25 |
| armlet: light version, granules one by one, cups, pin bands, disc places | 18:58 | 19:33 |
| kada: pictures, outline, clasp and split corrected | 19:16 | 19:26 |
| kada: hole check refuses 14; every opening read from the photo, 9 rounds | 19:36 | 20:19 |
| armlet: wear proof finds the jam; rear hinge new | 19:44 | 19:58 |
| armlet: quick_check (18 min), its three refusals mended | 20:05 | 20:32 |
| kada: clasp on the wrong side of the middle, seen on view 2, mended | 20:37 | 20:41 |
| kada: sign-offs 4 to 6 (one stopped for the clasp, one light refused on one hole, last 22 min clean) | 20:33 | 21:34 |
| armlet: slit at the front collar found and closed, wear proof of both weights | 20:44 | 21:18 |
| kada: pictures and opening proof from the signed STL | 21:35 | 21:42 |
