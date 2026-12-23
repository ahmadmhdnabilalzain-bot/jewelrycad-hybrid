# What the first reader rounds found (rehearsal r1 to r5, and the public pieces)

Read from the notes, logs, `sign_off.json` files and commit messages of the pieces; r2, r4 and r5 from their branches.
"First round" is the first one with per-element grades on record; earlier yes/no rounds carry none. 96 misses (WRONG,
MISSING, EXTRA). CB19 and N7 have no graded round; eleven public pieces had a graded round with no miss. A row may group
elements that the records name together.

## The answer in short

- **The records mostly do not say why.** Cause unknown: 62 of 96. Stated: volume (read right, wrong depth or shape) 17,
  no tool 7, photo misread 6, lost to a casting step 3, a bug in a tool 1.
- **Almost all of it is shape, count, place or depth**, so a coarse build would have shown 88 of 96 (my reading of what
  each reader said, not a test). The other 8 are fine texture, or were made later by a casting or lightening step: a
  second look has to follow those.
- So the likeness is now looked at around minute 18 (`bench.coarse_look`, [METHOD](../../../agent/METHOD.md#the-hour)),
  and the reading has three questions per element (made of, relief against width, what lies over what).

## Would a rough form from an image-to-3D service have prevented the misses?

My judgement from the descriptions; no service was called and none was tested.

- **Likely: 11.** Sculpted volume: heads, muzzles, an ear, a mouth, beasts, carved leaf work.
- **Maybe: 22.** Faces, petals, plumage, cups and curls, where it would give the mass but not the parts a reader counts.
- **No: 63.** Misread signs and grain lines, stone counts and pavé layout, letters and ground texture, openwork patterns,
  links, settings, widths and openings, extras on hidden sides, losses from casting steps.

So it would help the figurative pieces (on r4 the builder wrote that "a form would have given the beaks and curls") and
leave two misses in three untouched. Before buying, the cheap test is one r4 or panther head from one bought form.

## Does the coarse look find them? One trial

The first build of rehearsal_r1 (commit `3f73ca0`), one fresh reader, the sheet only, 13 s. It named the crocodile and
the beetle (the two signs all three readers of round 1 called WRONG), and also the knob ends, the discs and jar, and a
creased lower band. One piece and one reader: a sign that it works, not a proof. It does not replace the verdict.

## All 96

| piece | element | grade | what the readers said | cause, as the records state it | class | coarse build shows it | rough 3D form would help |
|---|---|---|---|---|---|---|---|
| r1 | crocodile (front face) | WRONG 3 | log: "All: crocodile WRONG" | Signs placed by eye on a slanted crop (skills/relief.md; lessons.yaml). Redrawn; finally retraced on the flattened face with bench.rectify, 3/3 at round 6. Later rounds also blamed bright floors with no patina (log m35). | misread | yes | no |
| r1 | scarab (top face) | WRONG 3 | "All: ... scarab WRONG" | Same source. One silhouette, sunk level + patina, hatched wing case, retrace (NOTES round table). | misread | yes | no |
| r2 | parrot head and beak | WRONG 3 | "head/beak (3)" | "A smooth ball with a knob reads as a button": beak and brow need their own forms (skills/pendants.md). Forms added; WEAK 3/3 in round 2. | volume | yes | yes |
| r2 | neck feathers | WRONG 3 | "neck feathers (3)"; colour cells read as blobs | No tool lays raised enamel feathers on a sculpted skin (log m26). bench/feathering.py. Plumage still WRONG 3/3 in round 2; third build not read. | no-tool | yes | maybe |
| r2 | mount and belly plumage | WRONG ×2, MISSING ×1 3 | "mount and belly plumage" | As above (log m26; pendants.md). | no-tool | yes | maybe |
| r3 | see-through opening | WRONG 3 | opening does not match | Outline matched but section depth along the sight line did not; the fit never used the inner opening (log m29; bench/openings.py docstring). New openings check; tube section thinned, superellipse. | volume | yes | no |
| r3 | granules | WRONG 3 | "too big" | Built at 0.46 mm because "a cast granule under 0.4 does not form" (build.py at 12bf358). Cut to 0.35 mm, packed (34ae447). A casting floor enlarged them rather than removing them: nearest class. | detail-lost | yes | no |
| r3 | front domes | WRONG 2 | "small" | Cause not stated. Sizes then graded 2.2-1.6 mm as on the photo (34ae447). | unknown | yes | no |
| r3 | domes beside the disc | WRONG 1 | (no more said) | Not stated. | unknown | yes | no |
| r3 | hinge slot | EXTRA 3 | slot shows | Hand-made hinged post across a gap; bench had no closure for a sculpted tube (log m12-13). Round 4 closed the hoop, ear post. | no-tool | yes | no |
| r4 | band relief | WRONG 3 | small shallow equal spirals; original has large overlapping leaf scrolls, lobed outline (NOTES) | Not attributed. Relief had been smoothed 0.45 mm and drawn at 0.8 height (log m49), and the drawn motif was small. Bigger lobed leaves written, never built. | unknown | yes | no |
| r4 | beast heads | WRONG 3 | pleated cones, loose parts | No tool for chased/sculpted work and no rough form; "a form would have given the beaks and curls" (log m7). Shapes edited, not built. | no-tool | yes | yes |
| r4 | eye-dome cross-hatch | WRONG 3 | hatch lost | "the 0.45 mm smoothing" (log m57), added for the surface check (m49). Less smoothing, wider grooves, not built. | detail-lost | no | no |
| r4 | rosette centre | WRONG 3 | (NOTES: front ball soft) | Not stated. Crisper stepped button written, not built. | unknown | yes | no |
| r4 | back collar | WRONG 3 | (no more said) | Not stated. Narrower banded collar written, not built. | unknown | yes | no |
| r4 | hinge pin head at back | EXTRA | visible | Not stated (closure was hand-written on joints/, log m8). No cure recorded. | unknown | yes | no |
| r4 | split line by one head | EXTRA | visible | Not stated. No cure recorded. | unknown | no | no |
| r4 | holes on inner back | EXTRA | visible (NOTES only) | Drain windows of the hollowing; no cause or cure recorded as such. | unknown | no | no |
| r4 | stone curls | n/s (in NOTES "worst first") | thin hooks; original has thick stacked coils | Same "a form would have given the ... curls" (log m7). Thicker coils written, not built. | no-tool | yes | maybe |
| r4 | front ball | n/s (NOTES) | soft | Not stated. | unknown | yes | no |
| r5 | six lotus collars | WRONG | smooth cups, wire outlines | Not stated. Two tiers of thick leaves (round 2: WRONG again, faceted lumps). | unknown | yes | no |
| r5 | row of stones on the arch | EXTRA | should not be there | "it is a grain line in the photo" (log m40). Grain line replaced stones; SAME in round 2. | misread | yes | no |
| CB01 | mouth and chin | WRONG 3/3 | named wrong | - | unknown | yes | yes |
| CB01 | grain beads | WRONG | proud ball beads | pave tool ignored bead height on small stones (0.15 asked, 0.28 built) | build-bug | yes | no |
| CB01 | cheek | WRONG | bare gold | - | unknown | yes | maybe |
| CB01 | free end of band | WRONG | torn | - | unknown | yes | no |
| CB02 | pave | WRONG | loose clusters, bare margins, lone beads | - | unknown | yes | no |
| CB02 | head | WRONG | hard faceted pyramid, not blunt domed head | - | unknown | yes | yes |
| CB02 | scales | WRONG | straight flat plates, no waist or raised lips | - | unknown | yes | maybe |
| CB02 | paved jaw panels under head | MISSING | missing | - | unknown | yes | no |
| CB04 | upper forehead plate | WRONG main 3/3 | 5-6 small stones in a thin line; photo 8-9 | plate in clay too narrow and curved under the stones | volume | yes | no |
| CB04 | lower forehead plate | WRONG main 3/3 | tiny graduated stones; photo fewer, larger | same fix as upper plate (flat floor, raised rim) | volume | yes | no |
| CB04 | lower mane | WRONG main 1/3 | flat, locks not distinct | locks had been read off highlights; hand-drawn paths cured it | misread | yes | maybe |
| CB05 | muzzle, nose, mouth, face | WRONG main 3/3 | blunt, no nose pad, mouth line or chin | generated form wrong; pulled to landmarks and carved | volume | yes | yes |
| CB05 | white collar | WRONG main 3/3 | beads on a plinth, not one scalloped skirt | built as separate beads/discs; one flared solid cured it | volume | yes | maybe |
| CB05 | ear | WRONG 2/3 | fused into neck | generated form; hollow carved | volume | yes | yes |
| CB05 | eye | WRONG 1/3 | faces sideways, no brow | brow carved from traced lines | volume | yes | maybe |
| CB06 | skull pave | WRONG 3/3 | scattered, no rows | - | unknown | yes | no |
| CB06 | chin | WRONG 3/3 | square bar | - | unknown | yes | maybe |
| CB06 | teeth | WRONG 3/3 | flat blocks | - | unknown | yes | maybe |
| CB07 | slats behind openwork | EXTRA 3/3 (main 1) | vertical slats | - | unknown | yes | no |
| CB07 | ribs | EXTRA minor | ribs | - | unknown | yes | no |
| CB07 | far openings | WRONG minor | - | - | unknown | yes | no |
| CB08 | mermaid face | WRONG main 3/3 | face wrong | - | unknown | yes | maybe |
| CB08 | ground behind letters | WRONG main 3/3 | smooth black sunk panel, not lined worked ground | - | unknown | no | no |
| CB08 | central rock-like form | WRONG minor | - | - | unknown | yes | maybe |
| CB08 | hair | WRONG minor | - | - | unknown | yes | maybe |
| CB09 | leaf pave | WRONG 1/3 | bare metal beside ribs, stones spaced | - | unknown | yes | no |
| CB10 | leaf foliage | WRONG | broad smooth straps, not fine feathery leaves | photo too small to trace single leaves | misread | yes | maybe |
| CB10 | central stem | WRONG | reads as a ruled bar | - | unknown | yes | no |
| CB10 | openwork | WRONG 1/3 | - | - | unknown | yes | no |
| CB13 | lumps on rim/bezel | EXTRA minor 3/3 | pimples, nicks | - | unknown | no | no |
| CB13 | outer banner border line | WRONG minor 3/3 | separate dashes, not one line | - | unknown | no | no |
| CB14 | upper right scroll | WRONG main 2/3 | loose balls and slivers, not one curl | - | unknown | yes | maybe |
| CB15 | five-petal blossoms | WRONG 3/3 | loose rounded pebbles, centres not sunk | petals placed as beads by a program | volume | yes | maybe |
| CB15 | curl-end petals | WRONG 1/3 | not slender, pointed, overlapping | same | volume | yes | maybe |
| CB16 | face and neck pave | WRONG main 2/3 | small, even, too many | - | unknown | yes | no |
| CB16 | drop bezels | WRONG main 1/3 | deep drums, side drops edge-on | - | unknown | yes | no |
| CB16 | post under ring | EXTRA (inferred) 3/3 | thick plain post | - | unknown | yes | no |
| CB17 | muzzle and mouth | WRONG main | blunt, melted | - | unknown | yes | yes |
| CB17 | plain top links | WRONG main | dented, ragged ends | - | unknown | yes | no |
| CB22 | head scales | WRONG main 3/3 | swollen lumps, wide wandering cracks | scale lines cut into clay read as cracks; separate overlapping plates | volume | yes | maybe |
| CB22 | small stones behind dark stone | WRONG main 3/3 | few, spaced, loose beads | - | unknown | yes | no |
| CB22 | V before dark stone | WRONG minor | one stone, not a graduated run | - | unknown | yes | no |
| CB22 | snout tip | WRONG minor | flat block, no nostril | - | unknown | yes | maybe |
| CB23 | loop opening as photographed | WRONG main 3/3 | opening differs | far strand is soft with depth of field; pictures were sharp (fix gain not isolated) | no-tool | no | no |
| CB23 | band width | WRONG main 2/3 | too wide | - | unknown | yes | no |
| CB23 | stone spacing | WRONG main 2/3 | stones spaced apart | - | unknown | yes | no |
| N5 | four claw tips | WRONG main 3/3 | faceted pyramids, photo smooth domed | claw tool later given a smooth domed end | no-tool | yes | no |
| N5 | chain attachments | WRONG minor 3/3 | eyes stand proud | soldered eyes added as a casting change | unknown | yes | no |
| N5 | chain links | WRONG minor 1/3 | - | wire kept thinner than photo reads so links pass (link to grade not stated) | unknown | yes | no |
| glbr0031 | clasp box inner face | WRONG minor 3/3 | flat plate, photo deep recess | recess built 0.45 mm, shallower than photo | volume | yes | no |
| met446732 | tube openwork | WRONG 2/3 | straight diamond net, not lobed quatrefoils | openings drawn as the wrong shape | misread | yes | no |
| met450957 | shoulder beasts | WRONG 3/3 | smooth tubes, no readable head | - | unknown | yes | yes |
| met450957 | left and right openwork | WRONG 2/3 | closed loops, not hooked curls | - | unknown | yes | no |
| met450957 | piercings round centre | WRONG (grade inferred) | too few (8+ wanted) | - | unknown | yes | no |
| met451447 | four corner cups | WRONG 3/3 | flat rings, not hollow cups on stems | cups flat and turned too little to the lens | volume | yes | maybe |
| met451447 | second granulated knob | MISSING 2/3 | absent | - | unknown | yes | no |
| met451447 | strips beside hinge pin | EXTRA 3/3 | not on photo | - | unknown | yes | no |
| panther | head and face | WRONG main 3/3 | narrow flat-faceted wedge | head made of flat planes, not swelling masses | volume | yes | yes |
| rg158 | stone settings/prongs | WRONG 3/3 (minor 1) | large ball prongs | - | unknown | yes | no |
| rg158 | wave body and rim | WRONG main 3/3 | no smooth S rim | plate tool gives square faces where photo is rolled | volume | yes | maybe |
| rg158 | right tail | WRONG minor 3/3 | - | - | unknown | yes | no |
| rg193 | openwork plate | WRONG main 3/3 | lattice wrong | - (notes: webs and slots widened for casting; not tied to the grade) | unknown | yes | no |
| rg193 | small windows/large opening | WRONG minor 2/3 | - | - (same note) | unknown | yes | no |
| rg230 | right-hand end of spray | WRONG main 2/3 | fused, lumpy | - | unknown | yes | maybe |
| rg230 | small top/rear scroll | WRONG (main 1, minor 1) | - | - | unknown | yes | no |
| rg230 | middle C-scroll and junction | WRONG main 1/3 | - | - | unknown | yes | no |
| rg230 | scroll ends at bezel | WRONG minor 2/3 | - | - | unknown | yes | no |
| scrollband | palmette | WRONG main 3/3 | smooth wires with a rod | photo is cupped veined carving; built as smooth wires | volume | yes | yes |
| scrollband | scroll leaves and tails | WRONG main 2/3 | smooth wires | same | volume | yes | yes |
| scrollband | holes on inside of band | WRONG minor 3/3 | - | - | unknown | yes | no |
| sunflower | inside of band | WRONG main 3/3 | solid sheet, photo open grid | spine and solid bottom added so it casts | detail-lost | no | no |
| sunflower | shoulder side panel | WRONG main 3/3 | - | - | unknown | yes | no |
| sunflower | gallery under head | WRONG main 1/3 | - | - | unknown | yes | no |
| sunflower | side-edge openwork | WRONG minor 3/3 | small, not through | - | unknown | yes | no |

## Can a number see a volume miss without a reader? Tried, and no

The idea: compare one boxed element of the photo with the same box of the build drawn from the photo's camera in the
photo's kind of light, and say "flatter or deeper than the photo". **None of four measures separates the faulted
elements from the accepted ones, so no check was built.** A check that cries wolf is worse than none.

Data: the committed builds of four public pieces near their first graded round (`glbr0031` 2e6b28b, `panther` 4e0e7ac,
`rg158` 8861292, `scrollband` c81fc85), rebuilt from their photos; 6 elements the readers faulted for volume, 20 they
did not name. Boxes drawn by hand on each photo.

| Measure inside the box | faulted elements | accepted elements | AUC | caught with no false alarm |
|---|---|---|---|---|
| detail strength, build over photo (below 1: flatter) | 0.44 to 1.08 | 0.48 to 1.83 | 0.57 | 1 of 6 |
| correlation of the broad shading | -0.14 to 0.46 | 0.00 to 0.64 | 0.67 | 2 of 6 |
| correlation of the fine detail | -0.01 to 0.36 | -0.07 to 0.39 | 0.72 | 0 of 6 |
| photo lines the build lacks (`bench.edges`) | 0.14 to 0.33 | 0.02 to 0.83 | 0.62 | 0 of 6 |

AUC 0.5 is chance and 1 is full separation. The "caught" thresholds were picked after seeing the answers, so they
flatter the measures.

Why, as far as the pictures show: on polished gold the light and dark in a box come from what the surface mirrors more
than from its depth, so a small difference of angle or room changes them as much as a wrong volume does; the photos also
carry two metals, patina and drawn guide lines that the build's picture does not.

Limits: 6 faulted elements are few; `glbr0031`'s commit is the build that passed, with its one minor fault; "accepted"
means not named; only the photo's view was compared; `met451447` was left out (its photo is not in the repository) and
the CB heads have no build script in git. Of rehearsal r1 to r5 only two misses are recorded as volume (r2 parrot head,
r3 see-through opening), and `openings.compare` already answers the second.

What still works for volume is a reader's eye on the side views (`bench.coarse_look`). Untested idea, not built: hold
the build's own relief against width, element by element, to the `relief` answered in `reading.yaml`; it needs no photo
shading, but it is only as good as that answer.

**Relief from the mesh against the reading's `relief` (also tried, also dropped).** On the four builds above, with boxes and
relief written by a fresh reader from the photos alone, "read raised (0.4 up), built flat (under 0.08)" or the reverse
flagged nothing in 36 elements; the built values (0.13 to 2.0) follow the band's curve and neighbouring parts as much as
the element, and a looser limit flags accepted settings first. r2's round-one commits no longer build (`one_body`: sealed hollows).
