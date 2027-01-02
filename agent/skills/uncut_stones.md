# Skill: stones not cut to standard, and their settings

Words asked with: rough (uncut) crystal, shell cameo, coin mount, flush inlay, old cuts (old mine, rose cut), star setting, side stones tilt, narrowing pavé, calibré.

Cabochon, invisible, tension, trillion, half moon, briolette, gypsy, illusion: [settings_rare](settings_rare.md). Pearls:
[stones](stones.md), "A drilled pearl on its peg". "judgement" = no source; never build a number from it.
Grades: **[A]** measured by us on designers' files or museum pieces with sizes, or a standard, patent, textbook, trade
school or gem laboratory that was opened; **[C]** a maker's or caster's own data sheet, opened; **[C]** (also every
unmarked rule) forum, shop, search result not opened, or our judgement: a number marked C is a range to ask the caster or
setter about, or to measure, before it is built.

**First, always: get the stone's own sizes.** Length, width, depth, and for a slab its thickness, measured with calipers
or a scan of the stone itself. A photo gives the outline only. Not given: ask, and name the mount as provisional.
**Heat:** shell, pearl, coin, enamel and soft or filled stones go in **after** all casting and soldering, held cold
(judgement). Only CZ is cast in place ([stones](stones.md)).

## Rough crystal (raw, uncut point or nugget)
- **When:** irregular faces, no table or girdle on the photo.
- **Do:** claws or tabs placed on the stone's own faces, enough of them that it cannot move, or a bezel fitted round its
  widest section ([Halstead](https://halsteadbead.com/articles/claw-stone-setting), search result) **[C]**. Never a round or
  calibrated seat. Open under the point so it does not rest on its tip (judgement).
- **Measure on the model:** `final_check.measure` of the mount against the stone's mesh given as a fill: each claw
  touches, none passes through. No scan: no honest check; say so.
- **Usual mistake → mend:** a neat faceted stone drawn in place of the rough one → model the rough outline; claws of one
  length → each claw ends on the face it holds.

## Shell or hardstone cameo (carved)
- **When:** a flat or domed carved plaque, figure in another colour.
- **Do:** a bezel cut to the cameo's traced outline, high enough that nothing of the cameo stands above its edge, a ledge
  or inner wire for it to rest on, glued; shell breaks under a hard rub-over
  ([Ganoksin, setting cameos](https://orchid.ganoksin.com/t/setting-cameos/1839), search result) **[C]**. `seats.stone_rim` for an
  oval; an irregular outline is traced. Shell thickness: no source, ask for the measured one.
- **Check:** wall all round, ledge under the whole edge, back open only if the carving is to show light.
- **Mistake → mend:** the carving cast in gold and called a cameo → the cameo is bought (a fill), only the mount is cast.

## Coin held without heat
- **When:** a struck coin as the centre of a pendant or ring.
- **Do:** never cast, solder to or drill the coin. A bezel that closes on its rim: screw-top frames open with a small screw
  and are sold by coin diameter; two coins of one nominal size can still differ
  ([maker's listing](https://www.apmex.com/product/26448/14k-gold-screw-top-plain-front-coin-bezel-22-mm), search result) **[C]**,
  so measure **this** coin: diameter and thickness. Otherwise claws over the rim, bent after casting.
- **Mistake → mend:** a mount made to the catalogue size → ask for the coin's measured size first.

## Stone inlay ground flush
- **When:** flat colour level with the metal, no bezel seen.
- **Do:** cell and stone as [colour_and_finish](colour_and_finish.md) step 5 says (`bench.clay.inlay` returns the stone cut
  to fit). The setter fits the slab proud and grinds it with the metal, so the delivered mesh shows the finished level and
  the order says "ground flush after setting" (judgement).
- **Mistake → mend:** cell with a rounded floor the flat slab cannot sit on → flat floor, upright walls.

## Old cuts: old mine, old European, rose cut
- **When:** squarish soft outline with a high crown (old mine), round with a small flat circle seen at the centre (old
  European, the open culet), flat back and domed facets (rose).
- **Do:** an old mine or European stone is deeper than a modern brilliant: seat and hole from its **measured** depth
  ([Rapaport](https://rapaport.com/magazine-article/old-cut-charisma/), search result) **[C]**. A rose cut has no pavilion: a flat
  ledge like a cabochon (`seats.cabochon_seat`), closed or open back as the original.
- **Check:** depth of metal under the stone against its measured depth; the culet clear.
- **Mistake → mend:** brilliants drawn where the photo shows old cuts (made in this project) → say which cut, keep its
  facets and outline; no tool draws old-cut facets: say so.

## Star setting (stone in a star of rays)
- **When:** one small round stone flush in a flat or domed field with engraved rays round it.
- **Do:** the flush seat of [settings_rare](settings_rare.md), then 6 to 8 rays (count the photo's) as tapered V grooves
  that widen toward the stone; beads where the photo shows them. Rays are cut by graver after casting: model them as the
  finished look, shallow, and say so (judgement). About 0.7 to 0.9 metal before the seat is cut and 0.4 to 0.6 left (ask the setter)
  ([Ganoksin, flush setting](https://orchid.ganoksin.com/t/how-to-gypsy-flush-set-your-round-stone/56996), forum, search result) **[C]**.
- **Mistake → mend:** raised star-shaped claws → rays go **into** the surface.

## Side stones: tilt [C]
- **When:** stones down a shoulder, or a three-stone or five-stone head.
- **Do:** each side stone's table follows the surface under it: take its seat frame from the shoulder's own normal, never
  parallel to the centre stone's table. Left and right mirrored. The angle is read from the side photo; no sourced degree.
- **Measured [A]** (stone bodies in the designers' practice files, one ring and one bracelet only): on a small dome,
  stones of 1.65 lean 6.6 to 7.9 degrees from their neighbours at a pitch of 1.54 to 1.58 (7 stones); on a flat bracelet
  link, 3.75 stones stay parallel (0.6 degree) at a pitch of 3.77 (5 stones). No practice file has side stones on a
  shoulder, a graduated pavé or a shell: tilt on a shoulder, pavé step and shell thickness stay unmeasured.
- **Check:** angle between each seat's axis and the surface normal about zero; gap to the neighbour the same at girdle
  height on both sides; the finger hole untouched by culets.
- **Mistake → mend:** all tables level, a wedge gap under the side stone → turn the seat, not the stone alone.

## Pavé that narrows with its ribbon [C]
- **When:** a tapering shank, leaf or ribbon full of stones.
- **Do:** stone size steps down with the width, one calibrated size at a time (`seats.MELEE_MM`), neighbours kept at the
  pool's gap and the two border walls kept constant; where one row no longer fits, the row ends in plain metal or a bead,
  never a shaved stone (judgement). `bench.pave` with the field's own width.
- **Check:** `bench.pave.check`, `held_beads`; sizes fall steadily, none jumps back up.
- **Mistake → mend:** one size all along, walls swelling at the thin end → graduate.

## Calibré (stones cut to fit a line)
Each stone is cut to its own drawn shape, so ordinary stones do not fit (judgement). **Warn and offer** round or baguette
stones in a channel; deliver calibré only with the cutter's drawing or the stones' sizes.

## What a master setter refuses (say it, offer the other way)
| Asked | Refuse because | Offer |
|---|---|---|
| Invisible setting with ordinary stones | no grooves ([settings_rare](settings_rare.md)) | channel, tight pavé |
| Tension with emerald, opal, CZ | breaks or falls ([settings_rare](settings_rare.md)) | tension look with a hidden bar |
| Cast-in natural stone, pearl or coin | heat (judgement) | set after casting |
| Claws over a briolette | nothing to hold | cap or wire through the drill hole |
| Rub-over bezel hammered on shell or opal | cracks (judgement) | ledge and glue, soft claws |
