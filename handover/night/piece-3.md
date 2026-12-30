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

## Minutes (UTC)
| step | from | to |
|---|---|---|
| rules, method, photos | 18:30 | 18:32 |
| kada: openings measured on the unrolled photo; old piece signed on today's code (6 min, beside) | 18:31 | 18:37 |
| kada: hoop new | 18:37 | 18:40 |
| kada: heads, 6 rounds of build and look (45 to 95 s each) | 18:40 | 18:51 |
| kada: both weights quick_check (5 min), facets and hinge edge mended | 18:51 | 18:58 |
