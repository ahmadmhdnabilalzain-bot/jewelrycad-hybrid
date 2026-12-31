# Skill: impossible details: a picture that shows what cannot be made or worn (AI-made pictures, founder row 127)

Part of the reading (METHOD step 1), on **every** photo. A picture may be made by AI; we neither need to know that nor ever
say it to the customer. **The design stays as shown. Only the part that cannot be is replaced**, by a real, castable one
that looks closest: same place, size, outline and finish.

## Three answers

| What you see | Do |
|---|---|
| **Impossible**: by mechanics, wearing or casting no real piece could be so | mend and tell: a `corrections` row |
| **Unusual** but it would work: an odd shape, deliberate asymmetry, mixed cuts, a gap, one long claw | build as shown, no row |
| **Two readings** the customer would see as different pieces | ask one plain question **with your proposal**: a row with `asked: yes` |

Before you call a thing impossible, rule these out, on the enlarged photo (`trace.zoom`):

- **Hidden**: behind another part, on the back, under a finger, outside the frame. A clasp or hinge the photo cannot show is
  not missing: decide it as a hidden side ([back](back.md)), no row.
- **Blurred or small**: under a few pixels nothing is proven. Read it the ordinary way; do not "mend" noise.
- **A real trade form you do not know**: a tension setting has no claws, a torque no clasp, a cuff no hinge, a slip-on
  bangle no opening, mismatched earrings are sold as pairs. Ask `ask` before you decide.

A doubt that stays is not "impossible": build as shown, or ask. Asymmetry is design until something cannot work.

## Look for, part by part

| Part | How you see it | Stands in |
|---|---|---|
| `clasp` | no tongue, spring, hook or way to open; two clasps, or none on a closed chain or bracelet too small to pass the hand or head | one clasp: [clasps](clasps.md) (`joints.box_clasp`, `joints.catches`, `joints.clasp_loops`) in the same outline |
| `hinge` | knuckles with no pin, a pin through nothing, halves with nowhere to turn (metal across the joint) | `joints.hinge` with an odd row of knuckles, turned by `bench.hinge` ([moving parts](moving_parts.md)) |
| `bangle` | cannot open and its inside is too small to pass the hand (under 57 mm, `cad.bracelets.sizing.MIN_SLIP_ON_ID`) | a hinge and clasp on the photo's own seams (`cad.bracelets`, kind `bangle_hinged`) |
| `link` | two links merged into one, passing through each other, or hanging on nothing | whole links of the same outline, joined (`cad.chains`, `bench.links`, `cad.bracelets`) |
| `claw` | a claw that touches no stone, is missing where a stone then has nothing to hold it, or like stones with different counts | the count of the like stones beside it (`cad.heads`, `engine/seats.py`) |
| `stone` | floats without metal, overlaps another, facets that do not close, one size jumping in an even row | seated, at the row's size, apart (`engine/seats.py`, `bench.stone_gap`) |
| `pave` | rows run into each other, beads or stones melt into one | rows laid again inside the same outline (`bench.pave`) |
| `band` | width jumps with no design reason, or the band stops or vanishes behind the head | one continuous shank, the widths the photo shows carried through (`cad.shanks`, `bench.rail`) |
| `pair` | left and right of a pair or a mirrored piece differ in a way no jeweller would choose (a half-formed motif) | the sounder side, mirrored (`bench.pair`) |
| `post` `bail` `ear_wire` | joins nothing, or the chain or ear has no way through | a real finding on the same spot ([findings](findings.md): `findings.ear_post`, a bail, `joints.lever_back`) |
| `lettering` | strokes that are no letters of any script | **never guess a word, a sacred one above all**: ask for the exact text; no row without `asked: yes` (`bench.words`) |
| `other` | a shadow or reflection that contradicts the form (a hole that casts none, a gap lit from behind that is closed) | the form the rest of the photo proves |

## Write it down

In `reading.yaml`, one row per place; the elements list says what you **build**.

    corrections:
      - part: clasp
        element: box clasp               # an element of this reading: its name, or its `words` outside the vocabulary
        shows: a closed ring where the clasp should be      # plain words, for the customer
        why: it has no tongue or spring, so it cannot be opened
        built: a box clasp of the same width
        asked: no                        # yes: `question:` holds the one question, `built` is your proposal
        box: [412, 610, 486, 668]        # photo pixels round that place only: left, top, right, bottom

The customer reads these rows before paying, and the spec sheet carries them. The checks and the judge take the photo as
not binding **inside the box only**: one box may hold at most a tenth of the piece, all boxes a fifth, at most 8 rows.
A larger fault is not a correction: ask the customer. No limit is loosened for a mended part: it casts, holds and opens
by the same rules as any other.
