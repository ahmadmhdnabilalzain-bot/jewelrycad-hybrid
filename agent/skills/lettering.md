# Skill: lettering as design: Arabic calligraphy (khatt), name necklace (name plate), monogram, seal ring, engraved word

Words asked with: Arabic name, calligraphy pendant, naskh, thuluth, diwani, kufic, dots (nuqta), seal (stamp, intaglio), initials.
Font sets the letters, never your hand. Building on a surface: `bench.words` ([relief](relief.md)). "judgement" below is
a jeweller's eye with no source: look for it, never build a number from it.

## 0. Can you read it? If not, ASK THE CUSTOMER
Write the word down letter by letter from the photo, dots counted. **Stop and ask when any letter, dot or join is a guess**,
and always for a sacred word or name (Allah, a verse, a Prophet's name, a cross inscription): never complete it from
memory, never "fix" it. Ask: the text typed in its own script, the spelling of a name (one name has several), the meaning
if unclear. Put the typed text in the order, and `words.problems(metal, (word,), ordered=...)` checks the metal against it.
No answer yet: hand over with the word named as open. A wrong sacred word is not a small defect.

## 1. Look at the photo
- Script: **naskh** (plain, round, one baseline), **thuluth** (tall upright alifs with hooked heads, letters stacked),
  **diwani** (slanted, curling, letters nested, dense), **kufic** (square or angular, even strokes, horizontal baseline),
  ruqah (short, straight, everyday). Ornate use of each: `design_vocabulary/design_craft.yaml#arabic_scripts_for_jewelry`.
- Thick and thin: a flat reed pen draws a stroke at full nib width or at its edge, so the weight changes with direction,
  not by taste. Read where the photo's strokes swell and copy that; an even tube where the pen swelled reads as wire.
- Dots: each is a **rhomb** (diamond) made by one touch of the same pen, so its side follows the nib; two dots sit as two
  rhombs side by side or slightly overlapping, three as a triangle. Round balls for dots read as beadwork (judgement).
- Proportion of the alif, counted in dots, tells the script: about 5 (to 7) in naskh, about 9 or more in thuluth
  (teaching sites, low confidence: <https://kalimah-center.com/naskh-arabic-calligraphy/>,
  <https://burujacademy.com/blog/arabic-calligraphy-styles/>). No source found for diwani or kufic.
- Stacked or interlaced composition (a shape: circle, bird, drop): note which letter passes over which, and that it is one
  drawing, not typed text.

## 2. Build it
| Piece | Tool (`engine/lettering.py`) |
|---|---|
| Name necklace, cut-out name | `name_plate(text, height=8)`: letters, dots and accents in one body, two eyes set to hang level |
| Bar pendant with the word on it | `lettered_plate(text, 'raised' or 'engraved')` |
| Name ring | `lettered_band(text, 'raised', id_mm)` |
| Word on your own piece | `bench.words.Words(..)`, `words.lay`, `words.problems` |

- `height` is a capital H (the alif stands near it). At 5 mm `محمد` is about 19 x 3.5 mm, at 10 mm about 33 x 6 mm;
  Latin `Sara` as a cut-out refuses at 5 mm (necks under 0.6) and holds at 8. Read the refusal: it names what to change.
- **Scripts: `font=` `'naskh'`, `'kufic'`, `'ruqah'`, `'nastaliq'`** (joined Latin: `'script'`), on every tool above;
  one `height` gives the same alif in each. **No thuluth, no diwani, no stacked composition:** say so in the remarks;
  offer a traced drawing (`bench.rectify`, strokes checked sign by sign) only when the photo is sharp and the word is
  confirmed, or naskh named as naskh. Never pass another script off as the one in the photo.
- **Arabic cut-out plates are not delivered until outside readers pass the reworked tool** (they refused the earlier one,
  2026-12-23: false joins, dot pairs in one lump, rings swallowing end letters). Until then raise the name on a plate.
- **Cut-out plates: naskh and `script`; never kufic** (two outside readers took a ha's foot for a dot). `name_plate` builds:
  - **No false joins.** Alif, dal, dhal, ra, zay, waw and a hamza on the line never join on their left: they stay 0.55 apart,
    and the word is held by a level 0.8 rail **under all the writing**, one 0.6 neck up to each joined group. A bar along
    the baseline reads as lam: a spelling fault.
  - **Dots** stay whole diamonds with 0.55 of air, pairs and triples keeping their arrangement, each on its own neck no
    longer than 3; one group goes over its own tooth.
  - **Eyes** stand 0.55 off the end letters on their own neck; a jump ring round one of a 0.9 plate needs an inner diameter of 1.2.
  - It refuses (raise or engrave on a plate, or offer the other construction): kufic, ruqah, nastaliq, a dot, letter or eye
    with no clear neck, and ؤ, whose hamza in this font hangs on a hairline.
  - **The other construction, offer it too:** the whole name raised on a plate (`lettered_plate(name, 'raised')`): nothing
    joins or hangs. The customer chooses.
  - A stroke's point is ended in a round 0.6 end, never a spike; no inside corner is under radius 0.25. Have someone who is
    not told the name read it.
- Kufic (raised or engraved) sets dots as rhombs side by side; ة keeps the font's tall stroke, so its dots sit high: show
  the customer the render first. Nastaliq needs 4.5 mm letters.
- Joins and baseline at 5 to 15 mm: the joins between letters are part of the stroke, as wide as it; keep one baseline
  unless the photo stacks letters; six letters do not join forwards (`design_craft.yaml#arabic_letters_that_do_not_connect`)
  so a cut-out word is held from under, never along the line. Look at each joint: it must read as script, not as a scar.

## 3. Sizes that cast (the tool's floors; it widens or refuses)
| | stroke | eye inside a letter | gap between letters | stands up / goes in |
|---|---|---|---|---|
| cut-out plate | 0.6 | 0.4 | 0.55, on a rail | plate 1.2 thick as built |
| raised | 0.4 | 0.25 | 0.35 | up to 0.45 |
| engraved | 0.4 | 0.25 | 0.35 | up to 0.5, 0.9 metal left under |

Trade floors for comparison: raised text 0.3 stroke, at most 0.6 high, 0.3 apart; recessed 0.3 stroke, at most 0.5 deep
(`metals_casting/casting_rules.csv` cast.detail.raised_text, recessed_text). Dots no smaller than the stroke is wide; raised and
engraved, a clear gap between a dot and its letter, or it reads as a blot; cut out, as section 2 says.

## 4. Seal or not: when it is mirrored
- **Seal or stamp** (the photo shows a sunk, reversed word, or the order says it prints wax or ink): cut it **mirrored**,
  so the print reads right ([seal engraver](https://www.samarajames.com/seal_engraving.html) (UNCONFIRMED: search preview)). Deep, sloped walls.
- **A word to read on the ring or pendant** (crest, name, verse): never mirrored.
- Unsure from the photo (a signet with a sunk word): read it in a mirror; if only then it reads, it is a seal. Say which.
- Build it with `lettered_plate(text, 'engraved', mirror=True)` or `words.Words(.., mirror=True)`; `read_back` and
  `words.problems` then check the mirrored word. In a flat render it must read only when the picture is flipped.

## 5. Placing: optical centring
Centre what the eye weighs, not the bounding box: the band of letter bodies between the baseline and the tooth height, with
long tails and tall alifs allowed to overhang. A word placed at the exact middle tends to look low, so lift it a little
(army lettering manual, <https://armycommunications.tpub.com/SS0525/SS05250019.htm>; amount: by eye). Equal air left and
right; round or pointed ends may sit nearer the edge than straight ones. A name plate must **hang** level: `name_plate`
places the eyes, `bench.hanging` checks.

## 6. Latin monogram (initials, cipher)
- Three initials of one person, the surname **larger in the middle**: first, SURNAME, middle. All one size: name order
  (first, middle, surname); some houses differ, so copy the photo, or ask ([etiquette](https://www.theknot.com/content/monograms-how-to)).
- Interlaced: strokes cross over and under alternately, one outline shape (`design_craft.yaml#monogram_composition`).
  Build as strokes with `bench.rectify` and `bench.relief`, not `words` ([relief](relief.md)); a gap of at least 0.35 mm
  at each crossing so the under stroke reads.

## 7. Check, and what wrong looks like
`lettering.read_back(solid, p)["ok"]` or `words.problems`; then render flat on at the size worn and have the word read back
by someone who is not told it. Wrong: letters separated or left to right (Arabic typed as isolated letters), a dot touching
its letter (raised or engraved), on the wrong tooth or missing, a joint that reads as an extra letter, even-width strokes where the pen swelled, a filled eye,
a mirrored word that should read, a word sitting low.

## 8. Another script or a foreign sign (Chinese, Japanese, Hebrew, Cyrillic, runes, symbols)
Take it as **typed characters** (pasted, never retyped or copied by eye from a picture), send a proof drawn in the very
font and size to be cast, and have the customer confirm it character by character before anything is made (jewellers ask
for this before engraving: grade C, search results, <https://www.bjamil.com/blogs/expertise-en/engraving-guide>). A translation is
the customer's to vouch for, not yours. The tool refuses a character its font lacks: **no tool**, say so; never swap in a
look-alike or draw the sign freehand.

## 9. Smallest safe sizes
Start from the floors of section 3 (the tool's own); no sourced least letter height for gold (a laser engraver's service floor is 1.5 mm high,
0.2 lines: <https://help.printify.com/hc/en-us/articles/39536650178193-What-are-the-design-guidelines-for-fiber-laser-engraved-jewelry>,
search result; not a casting rule; grade C: ask the caster). Under the floors, enlarge the word or the piece, or drop to hand engraving after
casting and say so. A child's piece: [wearing](wearing.md).
