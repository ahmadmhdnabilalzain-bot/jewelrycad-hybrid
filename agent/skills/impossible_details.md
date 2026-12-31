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
  not missing: decide it as a hidden side ([back](back.md)), no row. A hoop or bangle drawn as a closed ring, face on,
  has its hinge or its wire out of sight: suppose it and **build a real one** (a hinged hoop, a post and catch).
- **A part sold apart**: an ear post without its back, a chain not shown with its pendant. Supply it; no row.
- **Blurred or small**: under a few pixels nothing is proven. Read it the ordinary way; do not "mend" noise.
- **A real trade form you do not know**: a tension setting has no claws, a torque no clasp, a cuff no hinge, a slip-on
  bangle no opening. Ask `ask` before you decide.

**Always a question, never our own change** (`asked: yes`): the stones, the main form (`band`), writing or a maker's mark,
a **pair whose two differ** (they are sold so), and an **empty mount** (a stone may be meant, or the customer's own).

**Stones, one rule.** A stone added, removed, moved, resized or recut: ask. Only its metal changes (claws, beads, the seat
reaching it) and the stone stays where the picture has it: mend. A stone too far from any metal for claws to reach: ask.

**Ends and loose wires.** A band's end that is finished (a ball, a taper, a polished round) is design. One cut blunt or
bare, or stopping short of what it should carry, is a fault; compare with the other side. A wire or bar with one end in
the air is a fault unless it is a known kind (a pin, a threader, a toggle bar) **and** complete as one: point, head, hold.
Undecided in either: ask.

**Closed chains.** A closed chain with no clasp in view is never a fault of a link. About 60 cm or longer it passes over the
head: leave it. Shorter, or length unknown where it would not pass: propose a clasp as **our addition**, `asked: yes`; no
link of the design is exchanged for it.

**Loose beside the piece.** A part lying apart that is sold so (an ear back, a chain's pendant with its own bail) is fine.
One that should be fixed (a charm, a stone, a link) is a fault: ask where it goes. **Brooches and shawl pins** need a pin
with a point, a hinge or head, and a catch or the fabric to hold it.

**A clasp: how much must be seen.** One sign of opening is enough to leave it: a cut line, a gate with a hinge at one end
**and** a rest at the other, a lever, a tongue end, a safety. It is impossible only when the whole clasp place is in view and nothing there can open; or what opens can be seen
and cannot hold: a tongue with no slot to enter, a gate with no hinge or no spring side to close on, a catch that opens
where the pull is.

**Look closer for the small ones**, part by part, enlarged: a claw that ends beside the stone and grips nothing; a link
closed round nothing; a screw that stops short of the second side; a nut with no hole; a seam that is missing where the
halves must part.

A doubt that stays is not "impossible": build as shown, or ask. Asymmetry is design until something cannot work.

## Look for, part by part

| Part | How you see it | Stands in |
|---|---|---|
| `clasp` | the list above; a missing one: "Closed chains" | one clasp: [clasps](clasps.md) (`joints.box_clasp`, `joints.catches`, `joints.clasp_loops`) in the same outline |
| `hinge` | knuckles with no pin, a pin through nothing, halves with nowhere to turn (metal across the joint). Count the knuckles: they belong to the two halves by turns | `joints.hinge` with an odd row of knuckles, turned by `bench.hinge` ([moving parts](moving_parts.md)) |
| `bangle` | cannot open and its inside is too small to pass the hand (under 57 mm, `cad.bracelets.sizing.MIN_SLIP_ON_ID`). **With no size given and nothing of known size in the photo this rule cannot be used**: no row | a hinge and clasp on the photo's own seams (`cad.bracelets`, kind `bangle_hinged`) |
| `link` | two links merged into one, passing through each other, or hanging on nothing | whole links of the same outline, joined (`cad.chains`, `bench.links`, `cad.bracelets`) |
| `claw` | a claw that touches no stone, is missing where a stone then has nothing to hold it, or like stones with different counts | the count of the like stones beside it (`cad.heads`, `engine/seats.py`) |
| `stone` | floats without metal, overlaps another, facets that do not close, one size jumping in an even row, a mount left empty | bring the metal to the stone (a floating stone: a `claw` row, claws and seat reach it). A change to the stone itself: ask |
| `pave` | rows run into each other, beads or stones melt into one | rows laid again inside the same outline (`bench.pave`) |
| `band` | width jumps with no design reason, or the band stops or vanishes behind the head | one continuous shank, the widths the photo shows carried through (`cad.shanks`, `bench.rail`) |
| `pair` | left and right of a pair differ | **ask**, proposing the sounder side mirrored (`bench.pair`); build the photo's two |
| `post` `bail` `ear_wire` | joins nothing, or the chain or ear has no way through though the whole of it is in view. A nut not in the photo is no fault; the order names post and nut as one matching set | a real finding on the same spot ([findings](findings.md): `findings.ear_post`, a bail, `joints.lever_back`) |
| `lettering` | strokes that are no letters of any script | **never guess a word, a sacred one above all**: ask for the exact text; no row without `asked: yes` (`bench.words`) |
| `other` | a shadow or reflection that contradicts the form (a hole that casts none, a gap lit from behind that is closed) | the form the rest of the photo proves |

## Write it down

In `reading.yaml`, one row per place; the elements list says what you **build**.

    corrections:
      - part: clasp
        element: box clasp               # the replaced part as an element of its own, role minor, no stones
        shows: a closed ring where the clasp should be      # plain words, for the customer
        why: it has no tongue or spring, so it cannot be opened       # plain words, for the customer
        rule: a clasp opens and catches (clasps.md)                   # the rule or the measure it breaks
        built: a box clasp of the same width                          # what the files hold
        asked: no                        # yes: `question:` holds the one question, `built` is your proposal
        box: [412, 610, 486, 668]        # photo pixels round that place only: left, top, right, bottom
        openings: [{at: [450, 640], change: opens}]   # each see-through the mend itself changes: opens or closes; else none
        casting: own                     # own: its own body in Piece.parts, named by `element` (assembly.md); else one

The customer is asked about each row in the chat **before paying** (the list is made from the reading alone), and the spec
sheet carries it. **Only a minor element with no stones and no writing is mended without asking.** Its own metal goes in
`Piece.element_metal` (a bought part: `findings`) under the element's name. **Inside the box** it must be there, sit in the
box, and nothing else may differ from the photo; a part left out or a lump added is refused. A see-through the box holds is
still held to the photo unless the row lists it (`openings`). One box may hold at most a
tenth of the piece, all boxes a fifth, at most 8 rows (our judgement, not measured). **Never refuse the photo for any of
this** (only photo quality may): a fault too wide for a box is one question with your proposal (`asked: yes`); nothing is
left out for it. No limit is loosened for a mended part: it casts, holds and opens by the same rules as any other.

**Cable links that run into each other** (no pitch, wire and link length can all be as pictured) are one `asked: yes` row
of part `link` with the numbers you read, along the middle of the wire:

    chain: {kind: cable, links: 29, wire_mm: 1.5, length_mm: 7.4, width_mm: 4.8, pitch_mm: 6.07}

The question is written for you and names how much longer each link gets (a tenth at most; more is a question without this
field). Build only after the order holds the yes: hand over, and you are sent back to `stop` with that question. Then build
the same number of links, wire and pitch, the links that much longer.
