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

## One faulty picture built end to end: not done

- `r2` (chain bracelet, clasp a closed ring), engine's cast links, bought rings and lobster: the likeness passed with
  nothing excused and the clasp is asked (it is 11 % of the piece), but the sign-off **failed**: 38 `assembly: holds`
  failures (links as long as the picture's are not proven to hold), the lobster stands in the gold (my placement), and the
  picture's openings are not matched (its links run into each other, so they cannot be cast as drawn).
- The engine's own default cable chain (180 mm, 18k) passes the whole sign-off: 42 parts, 14.92 g, nothing failing. So the
  `holds` failures belong to the long links of this attempt, not to every chain.
- A picture made from the engine's own chain can prove the road only (question, answer, mend, sign-off), **not** that a
  customer's picture is matched. It is not to be counted as a solved picture. The real case stays open.

## Proposal, approved by the lead, not built: links that run into each other

The customer wants "the same chain"; a picture whose links interpenetrate cannot be matched opening by opening.

- **The mend** is the chain itself (the main form), so it is only ever **asked before paying**: "The links in your picture
  run into each other and could not be made. May we make the same chain, each link 0.5 mm longer?" No yes, nothing
  is left out.
- **Kept**: kind of link, number of links, length of the bracelet, wire thickness, pitch. Only the link's own length and
  width may change, at most a tenth (our judgement). Example from `r2`: pitch 6.07 mm and wire 1.5 mm need a link of at
  least 7.87 mm on the wire's axis where the picture has 7.4 (+6 %).
- **Judged instead of each opening, in that place only**: the outline coverage as now; and, measured on the delivered
  file, never on what the script says: the count of link bodies (exact), the kind (cable: flat and upright by turns),
  wire, link length and width, and the pitch against the numbers read off the photo. Everything else in the picture is
  compared as now.
- **Planted wrong cases, each must be refused**: (1) curb or paperclip links for a cable chain; (2) 27 or 31 links where
  the picture has 29; (3) 1.2 mm wire for 1.5; (4) link a fifth longer; (5) the right chain with no yes from the customer;
  (6) the same declaration on a chain whose links do not run into each other.
- **Before building**: the engine must prove long links hold (it did not for 7.4 mm; the cause in
  `cad/bracelets/check.py` is not yet found). This replaces one photo check by another for one asked case: the lead's and
  the founder's call.

The lead's conditions (start after the suite's hash is merged):

1. The customer's sentence names the change in mm and says the look stays, in the customer's language.
2. The yes is stored with the order; the check reads the stored yes, never the build script.
3. Planted case 7: links right, but another thing in the picture changed (a charm or the clasp missing). Case 8: an openly
   visible gap between links closed up.
4. First find why `holds` fails at 7.4 mm in `cad/bracelets/check.py` (a finding for all chains). Read the escape search
   changed on `claude/night-piece-3` (94d874db) before that. A wrong check is mended with a planted link that does fall
   off; wrong links: the builder learns the limit.

Finding for step 4 (measured, nothing changed yet). `cad/bracelets/check.py` calls a link out once it is 2.5 mm from
where it started (`joints.check.REACH`). A long link has more free travel than that: wire 1.5, half length 3.7, pitch 5.6
may slide 4.1 mm. The same pair is **held at reach 8 mm**; a link cut open by more than its wire **still comes away at
8 mm**. So the check is wrong for long links, not the links. To mend: a reach that grows with the link (at least its
longest side), with that cut link planted in the test. piece-3's 94d874db only narrows where large bodies are searched.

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
- A see-through is left out only where a row lists it (point and opens/closes) and it lies in that row's box.
- 80 % of the mended element must lie in its boxes; differences under 10 px are taken for drawing edges.
- Boxes are in the pixels of `photo.png`.
