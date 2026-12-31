# The casting standard

Signed on the written STL and 3DM, not on what is in memory. **M** = measured by `bench.checklist.sign_off`, a fail stops
the piece. **E** = looked at in the pictures and answered in words. One rule lives in one place: the numbers here name
the file that owns them, and that file wins.

## The file
- [ ] M One closed solid per casting; no open edge, sliver, hidden hollow or doubled metal; a hollow drains by a 2 mm hole or more, or by three or more openings of 6 mm2 together (`final_check` stl.*, voids, hollow.drain)
- [ ] M Millimetres, true size, no shrinkage added unless ordered (`export.shrink_factor`)
- [ ] M 3DM holds the same metal, every stone and every bought finding (`final_check` 3dm.*)
- [ ] M No bought part (pearl, chain, ring, post, pin) stands in the gold, by solids; a pearl is modelled whole, never trimmed to the mount (`bench/finish.bought_problems`)
- [ ] E Every RISKY and soft-gold note of the sign-off is passed on with the piece
- [ ] M Surface fine enough to polish: no facets a customer can see (`cad/quality` detail, surface)

## Metal
- [ ] M Every wall, wire and edge at or over its casting floor (`castability` thickness): shank 1.0, scrollwork 0.5 x 0.6,
      filigree 0.25, prong 0.50 at its waist in 18k and 14k, more in 21k and 22k (`gold_production/engine_defaults.yaml`
      `prong_waist`, and `prong_diameter_small_stones` for the diameter to model; `castability` itself fails only under 0.33)
- [ ] M Metal can reach every part: thick feeds thin, no heavy lump behind a thin neck (`castability` flow). A warning is
      answered with the feeder's place
- [ ] M Openings 0.4 mm or more (a seat's light hole 0.35, as the designers cast it), or closed on purpose; no hole deeper than it can be invested (`castability` clearance)
- [ ] E Every joint has a fillet; no wire touches at a point; no knife edge that catches
- [ ] E Nothing hangs free that will bend: a long wire end is tied down or thick enough
- [ ] M Weight fits the kind of piece (`analysis/CONVENTIONS.md` §8) and the quoted grams are the file's

## Stones
- [ ] M As many stones as the PHOTO shows, right cut and size (count them yourself, before building; `sign_off(..., photo_stones=)`, `[]` for none: without it the piece is not signed off)
- [ ] E Every element of small stones: `stones_compare.compare` says PASS, or each FAIL was looked at and explained; what its line calls NOT READ (bare metal, bead size), and light, were judged by eye on its picture
- [ ] M Each one held: girdle supported all round, enough metal over it, culet free, none touching (`cad/quality` stones)
- [ ] E The setter can reach every prong and bead with a tool; the stone goes in from above (`bench.claws` opens them)
- [ ] E Soft or treated stones: the setting and the casting schedule suit them (`stone_policy`)
- [ ] E Light reaches the back of every transparent stone, and a cloth can clean it. **Except** where the style closes
      it: a foiled or closed-back setting (kundan, polki, Georgian rose cuts) stays closed
      (`design_vocabulary/techniques.yaml` styles)

## Worn
- [ ] M Pendant, necklace, earrings: the size is ordered (`Order.length_mm`; a pendant's or earring's body, a hoop's outer diameter). Nobody ordered one: take `cad.pendant_size.size_of`'s and tell the customer
- [ ] M Bought chain: `Order.chain_bought_mm`, and `length_mm` is then the cast part's largest size; the spec sheet states both and their sum
- [ ] M As many stones as the photo's reading counts, hidden side included (`Order.stone_counts`)
- [ ] M Words the customer asked for: `Order.ordered_text` (and `Order.seal` for a seal), and the piece declares them (`Piece.words`)
- [ ] M Ring: finger hole at the ordered size over the whole width; sizing metal left at the bottom
- [ ] M Any piece with a hollow, or a worn wall under 0.5 mm: `Order.wall_mm` declares it, and on anything but a ring `Order.hollow` names it ('scooped back', 'pin bore'), else it is refused; the file is measured against it and the sheet says it
- [ ] E Nothing scratches the finger or catches hair and wool; the head does not spin the ring
- [ ] M Bracelet, bangle, chain: length or inside size as ordered; links move freely, cannot come apart
- [ ] M Necklace, bracelet: the length is measured round the assembly, never taken from the script: put the whole loop in it, the bought chain and clasp too
- [ ] M Separate castings of any kind: `sign_off(..., assembly=)` says what holds each, and nothing comes away (a pair of earrings is two things)
- [ ] M Pendant hangs straight: the bail is over the weight; the chain passes through (`checklist.check_bail`). Faces forward and does not nod: `bench.hanging`
- [ ] E Earrings: posts at the right height so that they do not tip (`bench.hanging`); the pair is mirrored; weight an ear can carry
- [ ] M Necklace, pendant, drop earring: every free part rests facing forward, nothing crosses there, every drop can swing (`bench.hanging`)
- [ ] E Clasp opens by hand, closes safely, and has its safety where the weight asks for one

## The design
- [ ] E Element by element against the list of step 1: present, right place, right size, right side up
- [ ] E `judging.tally` of three fresh readers says the same piece (card: `agent/JUDGE.md`)
- [ ] E The hidden sides look designed, not left over
- [ ] E Nothing looks melted, swollen or copied by a machine: lines run clean, curves are one curve. Machine-regular repeats
      (claws, beads, links, gallery arches) are equal; a graduated or living row (leaves, petals, feathers, locks) varies
      as the photo shows
