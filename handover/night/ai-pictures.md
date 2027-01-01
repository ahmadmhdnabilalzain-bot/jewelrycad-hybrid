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

## Links that run into each other: built as proposed (`engine/bench/chain_mend.py`)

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
- Long links had first to be proven to hold: step 4 below. This replaces one photo check by another for one asked case:
  the lead's and the founder's call.

The lead's conditions (start after the suite's hash is merged):

1. The customer's sentence names the change in mm and says the look stays, in the customer's language.
2. The yes is stored with the order; the check reads the stored yes, never the build script.
3. Planted case 7: links right, but another thing in the picture changed (a charm or the clasp missing). Case 8: an openly
   visible gap between links closed up.
4. First find why `holds` fails at 7.4 mm in `cad/bracelets/check.py` (a finding for all chains). Read the escape search
   changed on `claude/night-piece-3` (94d874db) before that. A wrong check is mended with a planted link that does fall
   off; wrong links: the builder learns the limit.

### Built

- The reading gives a `link` row, `asked: yes`, with `chain: {kind, links, wire_mm, length_mm, width_mm, pitch_mm}`. A
  chain whose links already thread each other, or would need more than a tenth longer, is refused at reading.
- The question is the engine's and names the change in mm and that it looks the same. The yes is stored on the order,
  `order['agreed'] = [{'element', 'length_mm'}]`; a script cannot set it. Without it the hand-over returns the question
  before anything is built.
- With it, the links are read off the delivered metal (count, length, width, wire, pitch, crosswise), in every version.
  Only then, a see-through inside the row's box, among the links and no larger than one link's opening, is not compared.
  The outline is compared as before. No other limit changed.
- Planted and refused: curb-like (flat) and paperclip links, 7 and 11 links for 9, wire 1.2 for 1.5, a link a fifth
  longer, wrong pitch, the chain as pictured (fused), no yes, a yes for another element, links that need no mend, a
  see-through wider than a link's opening, a small one away from the links.

Weak and not done:

- **Nothing writes `order['agreed']` yet**: the order chat (`web/`, not touched) has to store the yes.
- **The sentence is English only.** The engine holds no customer language; the chat must translate, keeping the mm.
- No whole hand-over of a chain with longer links has been run: the pieces are tested on straight 4 to 11 link chains.
- Cable only. The largest opening allowed is that of a link lying flat, so a tilted link's allowance is generous.
- A clasp ring of the links' own size (within 0.2 mm) would be counted as a link and refused.
- All limits (0.1 mm wire, 0.15 mm sizes and pitch, a tenth longer) are our judgement, not measured.
- The lead's cases 7 (a 4 mm charm left out) and 8 (a 1.6 mm gap closed up) passed the standing outline and openings
  checks, with or without a chain row (the outline floor is 82 % covered). For an agreed chain only, its box now holds no
  patch a wire thick or more that just the picture or just the build has (`chain_apart`). **On a real photo this may
  refuse a right chain** whose links lie a wire's width off the picture's: it has only seen drawn pictures. The same gap
  in the plain outline floor, for pieces without a chain row, is left as it is.

### Step 4 done: the holds check is mended (`engine/joints/check.py`)

`link_failures` called a link out once it was 2.5 mm from where it started. A long link has more free travel than that.
Now "out" means farther than the joint's own slack: the longest opening either body has where the other passes through
it, plus 1 mm, never under 2.5. It is read from the metal (`reach_for`), and only for a body that got 2.5 mm away: held
at 2.5 is held at any longer reach, so a held link costs what it did before.

Planted, in `test_joints_links.py`: whole links 5, 7.4 and 12 mm long are held; the same links sawn 0.2 mm wider than
the wire come apart; sawn 0.2 mm narrower than the wire they hold; a hinge pin half out escapes.

Stored linked pieces (`agent/pieces/*/build.py`), `link_failures` before and after, no verdict changed:

| piece | pairs | reach, mm | failures before / after | seconds before / after |
|---|---|---|---|---|
| N7 | 2 | 2.50–3.01 | 0 / 0 | 0.5 / 0.4 |
| glbr0031 | 32 | 2.50–6.91 | 0 / 0 | 14.2 / 13.3 |
| met446732 | 3 | 2.50 | 0 / 0 | 1.5 / 1.4 |
| met451447 | 4 | 2.50–3.43 | 0 / 0 | 60.8 / 61.5 |
| rehearsal_r4 | 3 | 3.20 | 0 / 0 | 4.5 / 5.0 |
| rehearsal_r5 | 22 | 2.50–12.56 | 0 / 0 | 16.6 / 16.7 |

H5, N5 and neck10010 give no linked assembly, so nothing is searched. The photos are not in git: the photo check was
switched off, and r5 was given a blank picture (it uses only its size, for the camera).

Weak:

- An opening is found flat on, along the body's thinnest axis. One that shows only from another side is missed, and
  that joint is judged at 2.5 mm as before (the error is a false "comes apart", not a false "holds").
- The search steps 0.15 mm, so "a hair wider than the wire" is planted as 0.2 mm wider.
- A body that does get out costs more now: reading the reach is 4 to 10 s on a finished piece of millions of triangles,
  and the longer search of a 12 mm link 8 to 9 s.

## For whoever builds a piece with a replaced part (from night-parts)

`Piece.parts` must cover the whole piece, not only the replaced lock: the parts may not overlap, must add up to
`Piece.metal`, and with `Order.joint` 'soldered' each must meet another. So any `own` corrections row needs the main
casting handed over as a part too (any name that is not a stand-in's).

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

## Patches only the photo or only the build has (`engine/bench/patches.py`): a note, refuses nothing

`break_through.check` adds "look at the photo: look here at (x, y) px: only the photo has metal, ..". A patch is named
when it is at least as thick as the piece's thinnest element in the photo, never thinner than 0.5 mm (camera error) nor
asked to be thicker than 1.5 mm (a broad piece must not hide a closed gap). Both limits are our judgement. Openings and
see-throughs are left to the checks that already ask about them. Planted in `test_patches.py`: a charm left out, a gap
closed, a stone missing at the edge and one too many, a broad piece with a closed gap; a sound build with 0.2 mm or 1 %
camera error is not named.

### Table over the stored pieces (2027-01-01, each built by its own `build.py` against its real photo, not signed off)

| piece | outline overlap | patches (photo / build only) | thickest, mm | false | would a person call it missing? | what they are |
|---|---|---|---|---|---|---|
| H5 | 0.59 | 53 (34 / 19) | 0.8 | 0 | no | the drawn chain runs beside the photo's, a fraction of a link off |
| N5 | 0.53 | 6 (4 / 2) | 0.9 | 0 | no | chain offset beside the photo's; two claw feet 0.5 mm short |
| N6 | 0.97 | 0 (0 / 0) | - | 0 | no | - |
| N7 | 0.92 | 2 (0 / 2) | 2.2 | 0 | no | tube end thicker in the build |
| glbr0031 | 0.97 | 1 (0 / 1) | 0.6 | 0 | no | clasp top 0.6 mm high |
| met238030 | 0.98 | 3 (0 / 3) | 0.7 | 0 | no | rim of the build 0.5-0.7 mm outside the photo |
| met446732 | 0.86 | 6 (6 / 0) | 2.6 | 4 | maybe: one | 1-4 shadow taken for metal; 5 collar edge; 6 the hinge knuckle that sticks out is not on the build's outline |
| met447021 | 0.97 | 0 (0 / 0) | - | 0 | no | - |
| met451447 | 0.94 | 10 (5 / 5) | 3.3 | 0 | no | disc domes and tube off by 0.6-3.3 mm |
| neck10010 | 0.54 | 37 (14 / 23) | 1.1 | 0 | no | chain and jump ring offset |
| panther | 0.95 | 0 (0 / 0) | - | 0 | no | - |
| rehearsal_r1 | 0.80 | 16 (3 / 13) | 5.3 | 2 | no | 3 and 12 are black holder clips taken for metal; the rest: shank drawn wider (to 5.3 mm) |
| rehearsal_r2 | 0.85 | 9 (6 / 3) | 1.0 | 0 | yes: one | chains and body offset; 9 is a 0.5 mm knob under the perch that the build lacks |
| rg154 | 0.98 | 0 (0 / 0) | - | 0 | no | - |
| rg158 | 0.93 | 0 (0 / 0) | - | 0 | no | - |
| rg173 | 0.96 | 0 (0 / 0) | - | 0 | no | - |
| rg193 | 0.93 | 0 (0 / 0) | - | 0 | no | - |
| rg230 | 0.97 | 0 (0 / 0) | - | 0 | no | - |
| ring008 | 0.92 | 0 (0 / 0) | - | 0 | no | - |
| scrollband | 0.93 | 1 (0 / 1) | 0.7 | 0 | no | rim of the build outside the photo |
| sunflower | 0.92 | 0 (0 / 0) | - | 0 | no | - |

21 pieces, 144 patches, 11 pieces with any. By eye: 6 are not a difference in the piece (4 shadow, 2 holder clips), 138
are real differences of outline; a person would call something missing for 1 (rehearsal_r2's knob) and maybe 1 more
(met446732's knuckle). None of the 138 others is a missing part: they are a chain or rim lying beside the photo's.

Not measured: met450957 (its photo's ground is not plain, so nothing is compared); rehearsal_r3 to r7 (no public photo
is named in the repository, and one could be the founder's own, so none was opened).

### Why it must not refuse yet
- A chain that lies a link's width beside the photo's fills the note (H5 53, neck10010 37). Refusing needs the chain
  compared as a chain (count, length), not pixel by pixel.
- The cut-out takes soft shadow and holders for metal (met446732, rehearsal_r1).
- A drawn build that is simply a little wide or narrow is named too: true, but not "missing".
- The "thinnest element" reads 0.05 to 0.12 mm on the real photos looked at first (rim noise), so the 0.5 mm floor
  decides in practice.
- Inside the silhouette nothing is seen (a stone missing over metal), nor the side the photo does not show.
- The planted photos are drawn, not photographed.
