# AI-made customer pictures (founder row 127)

Branch `claude/night-ai-pictures`. The skill is `agent/skills/impossible_details.md`, the code `engine/bench/corrections.py`,
its tests `engine/bench/test_corrections.py`, the test pictures and their key `analysis/impossible_details/`.

## What the engine already hands to the app

- `handover.json` and the delivery's result: `corrections`, a list of plain sentences, present only when something was
  changed. A sentence that needs an answer contains "Please tell us: <question> Unless you say otherwise we make
  <proposal>."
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

The engine does not yet give the question as its own field (only inside the sentence). The page needs
`{text, question, proposal}` for point 3: a small change in `corrections.for_customer` and its two readers, not made
tonight.

## Not done and weak

- The words added for the judge about declared parts are not calibrated, and the closing judge is not told of them.
- The bounds (each box at most a tenth of the piece, all together a fifth, at most 8) are our judgement, not measured.
- A small undeclared difference (under the outline floor, no hole or opening) still rests on the judge alone.
- Boxes are in the pixels of `photo.png`.
