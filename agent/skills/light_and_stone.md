# Skill: planning polish, texture and granulation; how metal holds the look of a stone

Judgement for what the photo shows but does not explain. Tools and depths of textures: [surface](surface.md). Seats,
claws and floors: [stones](stones.md). "(judgement)" is trade opinion without a source.

## Plan the light

- **Three tones, named per face:** bright (mirror: edges, crests, frames), broken (grain, engraving, hammer, satin), dark (recess, openwork, enamel, oxide). Write which face is which before building; a face with no role is a face not designed. Check in the raking render that all three are present where the photo has them (judgement).
- **Broad bright surfaces:** dome them or facet them so the highlight moves; a wide dead-flat mirror reads blank and shows every polishing wave. Where the photo is flat (Deco, signet table) keep it flat and say so (judgement).
- **Bright beside broken needs a step:** model the polished frame higher than the textured ground so the jeweller can polish one without touching the other; 0.2 mm is the least a step reads at (judgement).
- **Edges draw the lines:** a crisp ridge or chamfer draws a bright line where the eye should travel; round every edge that the photo shows soft. Usual mistake: the same radius everywhere, so the piece looks moulded. Check `bench.look.raking` beside the photo.
- **Milled, beaded or rope rim:** a fine row turns a flat sheet's outline into a sparkle line (beads about 0.7 mm on a 39 mm gold leaf, measured, Met 44764; rope wire between smooth steps, Met 236767). Build it as separate grains or twisted wire (`bench.photo_cells.beads`, `bench.strands`), sunk a quarter into the rim.
- **Granules in grades:** granulation reads when grains sit in ordered grades (large boss, middle, rim grain), not as random sand (Met 250672). Below the printer's size: a smaller number of larger grains, and say so.
- **Engraved sheens** (the Buccellati family of hand engraving: parallel lines, crossed cloth-like lines, short lines in all directions, pierced honeycomb; [Sotheby's](https://www.sothebys.com/en/articles/the-design-techniques-that-define-differentiate-buccellati-jewelry)): parallel = `rigato`, crossed = `florentine`, all directions = `brushed` in `texture.apply_layers`. Direction follows each leaf or panel and changes at its border; one direction over the whole piece is the usual mistake.
- **Hammered or chiselled volume** (Toussaint's first panthers, [Sotheby's](https://sothebys.com/en/articles/How-Jeanne-Toussaint-Inspired-and-Popularized-the-Iconic-Cartier-Panthere); David Webb, [Sotheby's](https://www.sothebys.com/en/articles/the-glamorous-history-of-iconic-jeweler-david-webb)): the marks are large against the piece and follow the form; keep crests and faces that need to read smooth.
- **Colour by metal and enamel:** four golds or engine-turned grounds under clear enamel (Fabergé, [Royal Collection](https://www.rct.uk/collection/stories/faberge-in-the-royal-collection/1-faberge-the-artist-jeweller)). A cast build can give the cells and plating regions, not the turned shimmer: say so ([colour and finish](colour_and_finish.md)).

## How the metal serves the stone

| Way, who | The metal's job | Build and check |
|---|---|---|
| metal disappears (claw solitaire, high claws) | lift the stone, let light in from the sides | fewest, finest claws that hold; open gallery; wrong: a heavy cup round a diamond |
| metal frames (collet, rub-over: antique, Etruscan, Bulgari cabochons) (judgement) | a bright ring that states the outline | collet follows the girdle exactly, wall even all round; wrong: round collet on an oval stone |
| metal is a soft band over foil (kundan) | flush gold line between stones | [styles eastern](styles_eastern.md); wrong: claws |
| metal is the mass, stone set into it (Belperron, Boivin) | a carved volume holds the stones in its crest or surface ([Rapaport](https://rapaport.com/jewelry/her-style-was-her-signature-suzanne-belperron/)) | the volume is designed first, seats follow its curve; wrong: stones on little pedestals |
| metal is shadow (JAR) | darkened alloy under tight pavé so colour reads, shades graded ([Met essay](https://www.metmuseum.org/en/perspectives/contrast-and-balance-in-jewels-by-jar)) | smallest gaps and beads; darkening is plating, say so; wrong: broad bright walls |
| metal is a fine line (Art Deco platinum) (judgement) | knife edges and milled rails draw the geometry | straight walls, even millegrain; wrong: rounded thick rails |
| metal is the subject (Buccellati, goldsmith work) | engraved gold, stones as small accents | engrave first, few flush or star-set stones; wrong: added pavé |

- **One stone or many:** a single large stone wants a quiet mount and a plain shoulder; many small stones want one strong outline that holds them. Check the outline in silhouette: if it only exists because of the stones, add the frame the photo shows (judgement).
- **The invisible setting** (calibrated stones on hidden rails) cannot be made from a single casting with stones set by a normal bench: say so, build the nearest channel or close pavé and ask ([stones](stones.md)) (judgement).
