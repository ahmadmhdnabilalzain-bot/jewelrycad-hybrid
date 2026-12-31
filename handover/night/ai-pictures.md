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

## Requirement for the order chat and page (`web/` was not touched): ask before paying

The founder's order is chat, then payment, then the build, and there are no refunds. So impossible details are found at the
**reading** and asked in that chat, never on a finished delivery.

1. The reading step writes `ask_before_paying.json` in the job folder, with nothing built: a list of
   `{text, question, proposal}` (`bench.reading.ask_before_paying`): one per declared correction, then every other open
   question of the reading (`text` and `proposal` empty).
2. The chat shows every entry before the Pay button: `text`, the proposal, `question`. Each needs a yes, or a no with words.
   A no or free text goes back to the reading. Do not say or guess that the picture was made by AI.
3. Keep the answers with the order, so the workshop sees what the customer agreed to.
4. Not built: the service that runs the reading before payment and carries these to the chat. Today the engine writes the
   file; nothing reads it.

## Not done and weak

- The words added for the judges about declared parts are not calibrated.
- The test pictures are plain renders of simple shapes, not photos.
- Blind readings (a fresh reader with the guide only; scored against keys written first): round 1, 6 of 6 planted found,
  0 false alarms on 20; both doubtful Google pictures passed without a question. Round 2 (`key2.md`), 22 of 24 planted
  found (missed: a stray wire through a band, a band ending short of the head), 1 false alarm on 24 (a heavy round link
  read as a clasp), 1 of the 22 found for the wrong reason. The guide was changed after round 2 and not read again.
- For a third round: pictures like photos; the round 2 renders have black patches on the bangle catches and links that run
  into the clasp box.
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
- A small undeclared difference outside the boxes (under the outline floor, no hole or opening) still rests on the judge.
- Inside a box, a see-through opening or hole is left out wherever it lies in the box, not only at the mended element.
- 80 % of the mended element must lie in its boxes; differences under 10 px are taken for drawing edges.
- Boxes are in the pixels of `photo.png`.
