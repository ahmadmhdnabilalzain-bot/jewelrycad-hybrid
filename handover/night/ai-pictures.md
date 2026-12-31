# AI-made customer pictures (founder row 127)

Branch `claude/night-ai-pictures`. The skill is `agent/skills/impossible_details.md`, the code `engine/bench/corrections.py`,
its tests `engine/bench/test_corrections.py`, the test pictures and their key `analysis/impossible_details/`.

## What the engine already hands to the app

- `handover.json` and the delivery's result: `corrections`, present only when something was found, one object each:
  `{part, element, seen, why, rule, stands_in, sentence, asked, question, casting}`. `sentence` is what the customer
  reads; a question row has `asked: true` and its `question`.
- The same sentences are in the spec sheet's remarks and on the factory page ("Changed from the customer's picture").
- `web/lib/jobs.ts` (`publicBuild`) passes unknown result fields on, so by its code `corrections` reaches the browser.
  No component shows it. Not tried in a running app.

## What the order page must later show and ask (`web/` was not touched)

1. On the review step, above "approve" and before the Pay button: the heading "We changed something from your picture"
   and each sentence of `corrections`, as written. Show nothing when the list is empty. Do not say or guess that the
   picture was made by AI.
2. A tick the customer must set ("I have read the changes") before approve. Without it the change is told only in name.
3. A sentence with a question needs an answer before approve: "Yes, make it as proposed" or "No", with a text box.
   "No" or free text goes into the existing change request, which rebuilds; lettering is always such a question.
4. The same list again on the pay step, under the price, and in the mail that offers the files.
5. Keep the answers with the order, so the workshop sees what the customer agreed to.

A fault too wide to mend on our own arrives here as a question too. The app cannot ask a customer a non-photo question
before building (`web/lib/engineReports.ts`: `needs_attention` is for photos only), so it travels with the finished
delivery.

## Not done and weak

- The words added for the judges about declared parts are not calibrated.
- The test pictures are plain renders of simple shapes, not photos. Round 2 (48 renders, `key2.md`) has not been read yet.
- Round 2 plants no "post without a nut" or "screw half on": both are normal states in a real photo (the back is sold
  apart or not done up), so they are not faults.

## Seen while building the proof (not from this branch's changes)

- The engine's own hinged bangle, `K.build(K.Design('bangle_hinged', K.Order(inner_mm=58.0)))` at its default 7 mm
  width, fails its own sign-off: print detail, turn p95 6.86 degrees against a bar of 5 at (-31.9, -2.3, -1.7) mm, the
  hinge end. At 9 mm it fails at the clasp end (6.71). So a hinge fault (a bangle with no pin) cannot yet be mended to
  a signed file. No limit was changed.

## Open: our own judgement, not measured

- Each box at most a tenth of the piece, all together a fifth, at most 8 rows.
- Inside a box, 75 % of the photo's piece and of the build must lie within a fifth of the box's short side of the other
  (`corrections.NEAR`, `NEAR_SHARE`).
- A small undeclared difference (under the outline floor, no hole or opening) still rests on the judge alone.
- Boxes are in the pixels of `photo.png`.
