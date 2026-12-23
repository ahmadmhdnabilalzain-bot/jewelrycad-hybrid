# The casting standard

Signed on the written STL and 3DM, not on what is in memory. **M** = measured by `bench.checklist.sign_off`, a fail stops
the piece. **E** = looked at in the pictures and answered in words. One rule lives in one place: the numbers here name
the file that owns them, and that file wins.

## The file
- [ ] M One closed solid per casting; no open edge, sliver, hidden hollow or doubled metal (`final_check` stl.*, voids)
- [ ] M Millimetres, true size, no shrinkage added unless ordered (`export.shrink_factor`)
- [ ] M 3DM holds the same metal, every stone and every bought finding (`final_check` 3dm.*)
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
- [ ] M As many stones as the PHOTO shows, right cut and size (count them yourself, before building)
- [ ] E Every element of small stones: `stones_compare.compare` says PASS, or each FAIL was looked at and explained; what its line calls NOT READ (bare metal, bead size), and light, were judged by eye on its picture
- [ ] M Each one held: girdle supported all round, enough metal over it, culet free, none touching (`cad/quality` stones)
- [ ] E The setter can reach every prong and bead with a tool; the stone goes in from above (`bench.claws` opens them)
- [ ] E Soft or treated stones: the setting and the casting schedule suit them (`stone_policy`)
- [ ] E Light reaches the back of every transparent stone, and a cloth can clean it. **Except** where the style closes
      it: a foiled or closed-back setting (kundan, polki, Georgian rose cuts) stays closed
      (`design_vocabulary/techniques.yaml` styles)

## Worn
- [ ] M Ring: finger hole at the ordered size over the whole width; sizing metal left at the bottom
- [ ] E Nothing scratches the finger or catches hair and wool; the head does not spin the ring
- [ ] M Bracelet, bangle, chain: length or inside size as ordered; links move freely, cannot come apart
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
