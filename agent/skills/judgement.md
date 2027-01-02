# Skill: a master designer's judgement: order of decisions and what gets sent back

The photo is the order: judgement settles what the photo hides or blurs, says where to look on it, and finds a weak
build before sign-off. It never moves what the photo shows. "Measured" numbers are ratios read off straight-on
public-domain museum photos: angle, lens and reading leave about ±5% error, a record gives one overall size only, and
the pieces are few ([the reviews](../../knowledge/expert/design_vocabulary/master_reviews.md)). They say what to expect and check, not what to impose. "(judgement)" is trade opinion without a source.
Reading the photo and the build order: [composition](composition.md). Who does it which way: [the masters](../../knowledge/expert/design_vocabulary/masters.md).

## Settle in this order

- **First decisions, before any mesh:** write in the notes (1) the leader and its size against the piece, (2) the outline at thumbnail size, (3) the one long line, (4) the depth steps, (5) the gauge ranks, (6) which surfaces are bright, textured, dark, (7) last the small stones and texture. When a later step disagrees with an earlier one, the later one gives way (judgement).
- **Usual mistake at the start:** detail modelled before the outline and depth are right; the build looks busy and still wrong. Mend: render the grey silhouette beside the photo's cut-out (`bench.look.silhouette`) before any texture (judgement).

## Hierarchy and proportion, measured

- **Leader of a framed or centred piece** (brooch, pendant, medallion, cluster): measured 0.31 to 0.43 of the piece's shorter side (moonstone 0.36 of its disc, centre stone 0.40 of a pendant's width, main dome 0.43 of an earring's width, centre panel 0.31 of a brooch's height). Check: leader's extent / piece's extent in the front view. Far under 0.3 reads as equal parts; far over 0.6 the frame reads as a bezel only (judgement). Not for line pieces, animals or bands.
- **Three ranks by size:** measured leader : second : grain about 1 : 0.57 : 0.1 (dome 14.6 mm, side domes 8.4 mm, granules about 1 mm, Met 250672). Usual mistake: second rank nearly as big as the leader, two rivals. Mend: shrink or lower the second rank until the thumbnail shows one thing first.
- **Concentric borders:** each band about 0.09 to 0.14 of the diameter, the inner field about half (Castellani mosaic brooch: field 0.52, fret 0.13, gold rim 0.11 each side). Bands alternate plain and busy (bright wire, then open or patterned, then plain). Usual mistake: borders all one gauge and one texture, so they merge; mend with a step in height between each.
- **Frame round a centre stone:** its collet, then one ring of small repeats, then a few larger stations at the compass points (Met 236764). The stations carry the eye round; without them the ring reads as a gear (judgement).

## Line

- **One line leads.** Pick the longest curve the eye travels (stem, neck, shank shoulder, spray); build it first and hang every other part on it. Check: draw it on the render; if it breaks at a joint or two lines of equal weight cross, mend the weaker one (judgement).
- **Taper:** a stem, ribbon or shoulder narrows one way only, root to tip; a swelling in the middle reads as a sausage. Check the width at five stations along the path (judgement).

## Volume and depth by school

- **Flat schools** (revival mosaic and wire work, Art Nouveau enamel, Art Deco): depth / shorter face side measured 0.12 to 0.3 (Castellani 0.13, Gautrait 0.12, Lalique pendant 0.16, Giuliano 0.24, Fouquet brooch of about 1903 0.29; V&A records O126861, O73049 and O126474 for the last three kinds).
- **Volume schools** (Belperron, Grima, sculptural animals): depth / shorter face side 0.5 to 0.7 (Belperron earring 0.71, [V&A O142189](https://collections.vam.ac.uk/item/O142189); Grima brooch 0.55, [V&A O1136495](https://collections.vam.ac.uk/item/O1136495)). Check `mesh.extents` and a side render. Usual mistake: a domed mass built as a flat slab with a rounded edge; mend with a true section (the dome rises from the rim, highest once), hollowed behind.
- **Depth steps:** ground, supports, leader: each rank its own level with its own shadow under one low light (`bench.look.raking`). Two ranks on one plane read as print (judgement).

## Rhythm

- **Equal units or graded:** read which the photo does and copy it. A collar or amulet row is often strictly equal (ten equal claw units, Met 784629); a fringe or line is often graded to the centre. Never grade what is equal to "improve" it.
- **Drops wider than their pitch:** alternate the lengths so they hang clear (measured: drops 4.4 mm wide on 3.4 mm pitch, lengths staggered and falling to the sides, Met 487067). Usual mistake: one level row, drops fused or colliding. Check the smallest gap between neighbouring drops in the hung pose.

## Empty space

- **Rest beside ornament:** masters leave a plain part that lets the worked part speak: plain cord at the nape (a quarter to a third of a necklace, Met 784629), a plain waisted middle between two decorated ends (hairpin, ends about 0.2 of the length each, Met 58438), a smooth rim round a dense field (Met 452941). Never fill such a rest.
- **Openwork:** openings are shapes, repeated and related; on a Byzantine bracelet (Met 468419, seen at an angle, so not measured) they are clearly wider than the metal between them (judgement). Check the openings from the photo's camera (`bench.openings`). Floors for the smallest opening are in the plate rules, not here.

## The eye's path

- **Blur test:** blur the matt or raking render and the photo by about 2% of their width; the brightest or darkest patch must be the same place in both, and it must be the leader. A grey even blur means no hierarchy (judgement).
- **Order of travel:** leader, then along the leading line, then to the terminals and drops. A second bright spot far from the line pulls the eye off the piece: matte it, lower it or move it back to the photo's place (judgement).

## Where to stop

- **Add nothing the photo does not show on a seen face.** On hidden faces continue the front's logic with less ornament, never more. Remove test: hide one element in the render; if the photo does not have it, or nothing is lost, it goes (judgement).
- **Ornament has a smallest size:** what will not read at the printer's and polisher's limit is grouped into fewer, larger forms rather than shrunk ([machines](machines.md)); say so in the notes.

## What a master sends back

| Sent back because | How to see it | Mend |
|---|---|---|
| two things fight to be seen first | thumbnail, blur test | shrink or lower one |
| the outline is mushy or lumpy | silhouette beside the cut-out | redraw as few long arcs, sharp where the photo is sharp |
| everything at one height | raking render | cut three depth steps |
| one gauge everywhere | close render of frame and infill | thicken frame, thin infill to the floor |
| parts sit on a plate or merely touch | side render, `bench.quick_check` | grow them from a stem, fuse with a real overlap |
| repeats uneven, or living leaves cloned | list sizes and pitches | equalise the set rows, vary the living ones |
| mirror flats wide as a finger nail | render under a soft light | crown them slightly or texture them |
| a fine front on a raw back | back and side renders | [back](back.md) |
| it will hang, spin or snag wrongly | `bench.hanging`, edge-on view | [wearing](wearing.md) |

## The master's check, one line a kind

The brief quotes the line of the piece's kind; its rules and reviews are above and in [the reviews](../../knowledge/expert/design_vocabulary/master_reviews.md).

- **Every piece:** settle leader, outline, one long line, depth steps, gauges, then texture; blur the render: the leader must show first; add nothing the photo lacks; profile the side; estimate grams before building sheet work solid. (judgement)
- **Ring, master's check:** the face grows from the shoulders with no step, shoulders taper one way, texture finer toward the palm, leader before second rank (about 1 to 0.57, few pieces); wrong: a solid lump where the original is pierced or hollow. (Met 453187)
- **Brooch, master's check:** leader about 0.31 to 0.43 of the short side; flat schools 0.12 to 0.3 deep per short side, volume schools 0.5 to 0.7; borders step in height; the stem hides the pin. (measured, few pieces)
- **Pendant, master's check:** leader about 0.4 of the width, one ring of small repeats with four stations, one hanging point over the centre of mass, the drop free; wrong: chains as thick as the body. (Met 236764, 207266)
- **Earring, master's check:** what swings swings, each part on its own ring; drops wider than their pitch alternate length; a pair mirrors; wrong: solid domes where sheet gold weighed 6 to 7 g. (Met 250672, 253134)
- **Necklace, master's check:** equal units stay equal, a fringe graded stays graded; radial drops point at the neck's centre; a quarter to a third at the nape stays plain; a bead or ring between units so it bends. (Met 784629, 547636)
- **Bracelet or bangle, master's check:** openings clearly wider than the metal between them (judgement), one unit repeated exactly, the hinge or clasp a designed column, inner face smooth; wrong: a solid band with lines. (Met 468419)
- **Cufflinks, tie bar, anklet, master's check:** one bold shape readable small; concentric bands about 0.1 of the diameter each with a height step; repeats exactly equal; nothing that catches cloth or skin. (judgement)
