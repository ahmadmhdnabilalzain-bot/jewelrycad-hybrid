# Package D: Non-ring pieces and surface detail

28 items: 5 P0, 12 P1, 10 P2, 1 P3

## SURFACE-01 (P0, bug, CONFIRMED) Line/tennis bracelet links do not hold each other: the tab slides straight out

- **Where:** `engine/bracelet.py:95`
- **Evidence:** surf1.py/surf2.py: line_link(5,"princess"), styles box_tab (pitch 5.37) and bar (6.9). Neighbour moved along +X by 0.2 to 8 mm: overlap volume 0 at every step, gap 0.3 growing to 2.0. Lifting 2-3 mm frees it too. LineBracelet.notes == [] so the bench is not told to peen, pin or solder. Bodies stay separate by design (37 links + box + tongue = 39).
- **Effect:** The bracelet falls apart when it is picked up. verify/castability cannot see it (separate bodies are expected).
- **Fix:** line_link: replace the open slot/tab by a captive joint. Cheapest: build each joint with findings.hinge_knuckles(length, n=3, karat) + a bought rivet pin, exactly as parts.cluster_link/hinged_line do, and return the pins as bought rows from nonring.line_bracelet. SELF-CHECK in test_bracelet: for every style and stone 3/4/5/6 mm, with the pin placed, translate the neighbour by 0.1..pitch in +-X, +-Y, +-Z; overlap must be > 0 before 0.6 mm of travel in every direction; rotate +-25 deg about the hinge axis with overlap 0 and gap >= 0.3.
- **In #334:** . **Effort:** M

## SURFACE-02 (P0, bug, CONFIRMED) box_clasp does not latch: tongue slides out with no catch, and neither half can be joined to a link

- **Where:** `engine/findings.py:460`
- **Evidence:** surf1.py: tongue moved 0 to 8 mm out of the box: 0 overlap, constant 0.3 gap. No lip, notch, spring leaf or push tab in lines 460-494. box and tongue have genus 0 (no eye). seat_frames unused. Same part closes bangle(kind="hinged") (bracelet.py 460) and parts.hinged_line. nonring.line_bracelet returns bought=[] so no bought clasp replaces it.
- **Effect:** Every line bracelet and hinged bangle is delivered without a working clasp.
- **Fix:** Use a bought clasp by default: cast only a tab with a hole/knuckle at each end sized to it, and add the clasp + figure-8 safety to `bought`. If a cast box clasp is kept: V-spring tongue (two leaves, notch 0.4 deep), a 0.4 lip in the box mouth, thumb tab, figure-8 pin, and a link joint on both outer ends. SELF-CHECK: tongue pulled out 0.1..3 mm at rest height must overlap the lip; pressed down by the notch depth it must slide free with gap >= 0.1; each half must have a joint that passes the SURFACE-01 check.
- **In #334:** . **Effort:** M

## SURFACE-03 (P0, bug, TRACED) Every bangle and cuff is one rigid fused loop: a closed/hinged bangle has no opening mechanism

- **Where:** `engine/nonring.py:386` (also reported as ORCH-16)
- **Evidence:** nonring.cast_part 386-394 scales the AI loop; build() 489-501 returns `man` unchanged for category bracelet. bracelet.bangle (460), which makes two halves (surf8: bangle_top, bangle_bottom, gap 0.3), has no caller in job.py/nonring.py; ROUND_IDS S/M/L unused. Target is always the inner perimeter 174.8 mm (surf8.py: bangle and cuff both 174.83), about 55.6 mm round. ORCH-16 covers only the ignored order size.
- **Effect:** A hinged bangle read from the photo arrives as a solid loop that cannot open; at 55.6 mm most hands cannot pass a closed bangle. Chain and link bracelets are fused rigid too.
- **Fix:** nonring.build for bracelets: (a) spec finding hinge/clasp or type hinged -> bracelet.bangle(kind="hinged", inner=ordered oval), with the AI motif fused to the top half via parts.assemble_piece; (b) cuff -> kind="cuff" with a 25-30 mm gap; (c) closed slip-on -> inner diameter from ROUND_IDS (60.3/66.7/69.9) or the ordered size; (d) any other link/chain bracelet -> parts.cluster_link, or stop with "needs a mechanism builder", never fused. SELF-CHECK: rotate the bottom half 0-70 deg about the pin: 0 overlap; closed state caught by the clasp; measured inner perimeter within 0.5 mm of the order.
- **In #334:** . **Effort:** L

## SURFACE-04 (P0, bug, CONFIRMED) The bail is placed on air when the top of the pendant is not a single peak (heart, V, wings)

- **Where:** `engine/pendant.py:52`
- **Evidence:** surf1.py: attachment_point uses the mean x of the top 0.4 mm of vertices. Heart plate: drop_eye and flat_ring give 2 bodies. V-wings plate: all four bails give 2 bodies. earring.make_earring(drop_eye) on the same shapes: 2 bodies per earring and no note at all. The pendant only adds the note "2 separate bodies after attaching the bail". ORCH-03/GEOM-03: verify passes loose bodies.
- **Effect:** Heart pendants and earrings, a very common order, ship with the bail as a loose piece.
- **Fix:** attachment_point: at the balance x (centre of mass) cast a ray down (-Y) at mid thickness to find the first metal; put the eye there, or, if that point lies more than 1.5 mm under the top, bridge the notch with a bar >= 1.2 mm between both peaks. After the union: if len(decompose()) rose, raise ValueError. Same change in parts.top_eye_xy (665) and make_earring. SELF-CHECK: heart, V, crescent, star for every bail and earring drop_eye: bodies == 1 and hang tilt <= 5 deg.
- **In #334:** . **Effort:** M

## SURFACE-05 (P0, bug, CONFIRMED) The post boss floats inside hoops and hollow studs

- **Where:** `engine/earring.py:80`
- **Evidence:** surf1.py: make_earring(finding="post") on an open ring and on a hollow shell: 2 bodies, a loose 3.99 mm3 boss, notes empty. Solid dome is fine. Position is the bbox centre, z from the vertices near the top (lines 80-88).
- **Effect:** Halo, open-circle and hollow studs ship with an unattached post seat.
- **Fix:** In make_earring: sample the back face (rays +Z from behind) and take the point nearest to the centre of mass, and above it, where a disc of the boss diameter is >= 90 % metal; if none, add a 1.2 mm bridge bar across the opening carrying the boss. Raise if the body count is not 1. SELF-CHECK: ring, shell, halo, crescent studs: bodies == 1 and boss contact area >= 80 % of its base.
- **In #334:** . **Effort:** M

## NOTESA-01 (P1, bug, TRACED) The multi-part construction (engine/parts.py: jump rings, interlocks, hinges, part graph, face features) never runs in a customer job

- **Where:** `engine/job.py:1680`
- **Evidence:** analysis/MULTIPART.md reports 5/5 bench pieces as separate castings with every joint >= 0.3; README.md:128 marks this done. grep: parts.py is imported only by engine/test_parts.py, test_face_features.py and tools/multipart_bench.py. job.non_ring_geometry (1680-1704) takes one whole-photo AI mesh through nonring.cast_part -> repair -> trim -> findings; no engine file in the job path reads spec.parts or the joint types that design_spec.py:70 defines (only pendant.py adds a bail jump ring). Same in pr334 engine/job.py (no parts import).
- **Effect:** Tassel, chandelier, linked and articulated designs that the reading describes as jointed parts are built from the single AI lump: fused where they should swing. The multi-part bench results do not describe the product.
- **Fix:** In job.non_ring_geometry, when the DesignSpec has parts with jump_ring/interlock/hinge joints, build through parts.py (move the piece assembly now in tools/multipart_bench.py into engine/parts.py as one function and call it from both); until then verify.check_design_match (or a new check) must FAIL such a job when the delivered body count is below the number of jointed parts, and README.md:128 must say bench only. Self-check: recorded CB16/CB18 readings through job.run_job give >= N solid bodies and castability clearance has 0 fusing pairs.
- **In #334:** . **Effort:** L

## NOTESB-01 (P1, bug, CONFIRMED) inlays reads calibrated sizes without the square/emerald aliases: emeralds and squares get oval sizes, tapered baguettes parse as round

- **Where:** `engine/inlays.py:119`
- **Evidence:** Probe: inlays.snap_size('princess',4,4) -> (5.0,4.0); ('princess',5,5) -> (5.0,4.0); ('tapered_baguette',7,2.2) -> (4.25,4.25). calibrated_sizes() (l.119-137) keys rows by the raw CSV shape ('square', 'octagon/emerald'), while recommend.calibrated_table (recommend.py:132) aliases them to princess/emerald. snap_size (l.140-153) then falls back to the oval table: emerald also uses oval rows. Rows without a 'W' key take W=L. Callers inlays.py:758, baked_stones.py:104; job.step_inlays. No existing report.
- **Effect:** A coloured square or emerald-cut stone read from the photo gets an oval-table size (square becomes 5x4); tapered baguette becomes a square 4.25. Wrong seat and wrong buy list.
- **Fix:** In inlays.calibrated_sizes apply alias={'square':'princess','octagon/emerald':'emerald'} to shape; for tapered_baguette parse its width key (W_wide) instead of defaulting W=L; in snap_size do not fall back to 'oval' for a non-round, non-cabochon shape with no table: keep measured (round(L,1), round(W,1)). Self-check: snap_size('princess',4,4)==(4,4); snap_size('emerald',7,5)==(7,5); snap_size('tapered_baguette',7,2.2)[1]<3.
- **In #334:** . **Effort:** S

## SURFACE-06 (P1, bug, CONFIRMED) Line bracelet delivers a different number, size and shape of stones than the photo reading, with no seats checked and no gems

- **Where:** `engine/nonring.py:505`
- **Evidence:** surf8.py, spec of 45 stones 4.0 mm: oval recommended 5.0 x 4.0 is built as 4.0 x 4.0; pear and baguette (6.0 x 3.0) are built as princess 4.0; round recommended 4.07 is built 4.0. 37 links are built for 45 read. job.step_seats then returns gems=0, volume change 0, verdict pass, while the stone row says count 45, cast_in_place True. The shape swap is in no note.
- **Effect:** Stones bought from the spec sheet (45 ovals 5x4) do not fit the 37 square seats; 3DM and renders have no stones.
- **Fix:** nonring.line_bracelet: take d and L from rec.stones[i]["size"] (width, length), pass stone_len to line_link (add the parameter, use the L x W seat of seats.fancy_seat); support pear/marquise/baguette or raise. Return lb stones as export.Stone per link (line_link already carries stone) and one stone row with count = n_links; make job.non_ring_geometry use them and skip detect_and_seat for line bracelets. SELF-CHECK: len(gems) == n_links == row count; each gem overlaps metal <= 2 % and is retained; dims equal rec.
- **In #334:** . **Effort:** M

## SURFACE-07 (P1, bug, TRACED) Every pendant and earring is scaled to 25 mm and every necklace centre to 30 mm, whatever its stones or type

- **Where:** `engine/nonring.py:393`
- **Evidence:** CLASS_SIZE_MM (44) and cast_part 391-394: scale = 25 / largest dimension. Main-stone size_mm_est is not used. weight.py uses the same class size, so the weight check agrees with the error. Extends ORCH-16 (which covers order sizes of bangle/necklace).
- **Effect:** A 7 mm stud is delivered 25 mm wide (about 45 times the volume); its stone seats then do not match the recommended stone.
- **Fix:** cast_part: scale priority (1) ordered size, (2) main stone: rec width / width measured by seat_detect on the unscaled mesh, (3) per type default: stud 8, huggie 12, drop 25, hoop 25, pendant 20; record which was used and warn on (3). SELF-CHECK: synthetic stud with a known 5 mm stone -> extent within 5 %; a job with policy (3) must carry a visible warning in the spec sheet.
- **In #334:** . **Effort:** M

## SURFACE-08 (P1, bug, CONFIRMED) Inlay recesses are cut without looking at the metal under them: onyx punches through, enamel leaves 0.05-0.25 mm

- **Where:** `engine/inlays.py:1493`
- **Evidence:** surf2.py: onyx (0.8 deep + 0.25 key pits) in 0.8 and 1.0 mm plates: genus 5, holes through; 1.2 mm plate: 0.4 floor, 0.15 under the pits. Enamel in 0.8: 0.3 floor / 0.05 under pits; in 1.0: 0.5 / 0.25. Report notes empty, watertight True. Tests use only a solid dome.
- **Effect:** Bangles (1.6), pendants (1.2-1.5) and light heads get pierced or paper-thin cell floors that do not cast.
- **Fix:** inlay_cells/build: per cell cast rays along -normal (surface_detail.plate_thickness does this) and take the 5th percentile t. depth = min(material depth, t - 0.6*karat factor); drop key pits when t - depth < 0.8; if depth < 0.3 (enamel) or < 0.6 (stone) thicken the back by the shortfall when it is hidden, else report verdict fail. SELF-CHECK: plates 0.8/1.0/1.2/1.6: genus unchanged and min floor >= 0.6 (or verdict fail).
- **In #334:** . **Effort:** M

## SURFACE-09 (P1, bug, CONFIRMED) Inlays and coloured stones that are not found in the photo are never listed as missing

- **Where:** `engine/inlays.py:453`
- **Evidence:** surf2.py: spec with enamel + 2 coloured eyes, detect() returns 0 regions and Plan.missing is []. Only regions that fail placement are added. This is the root cause behind ORCH-05.
- **Effect:** The enamel or the eyes silently disappear; the job says pass.
- **Fix:** After detect() in inlays.run/run_copies: for each spec inlay material and coloured-stone group compare the read count with the detected count and append {"material","read","found"} to plan.missing; job.step_inlays verdict = fail when missing is non-empty. SELF-CHECK: blank photo + spec with 2 eyes -> missing has 2, verdict fail.
- **In #334:** . **Effort:** M

## SURFACE-12 (P1, workflow, TRACED) Rebuilt lettering and fine face detail exist only in the launch gate, not in customer jobs

- **Where:** `engine/job.py:1712`
- **Evidence:** `detail_reading` of run_job is passed only by tools/launch_gate.py (157, 212); no caller in contract.py, retry.py, pipeline.py or workflows. The same `if detail_reading and not non_ring` also excludes name and initial pendants.
- **Effect:** The gate measures a better product than customers get; their letters stay AI blobs.
- **Fix:** Create the reading inside run_job when it is None and the spec has lettering/engraving/signet (same reader as launch_gate), cache it in the job folder, and allow non-ring with kind="plate". SELF-CHECK: a contract-path test with a stub reader must show step fine_detail run with the same reading as the gate.
- **In #334:** . **Effort:** M

## SURFACE-13 (P1, bug, CONFIRMED) Raised lettering can never pass its own read-back

- **Where:** `engine/fine_detail.py:289`
- **Evidence:** surf5.py, "SARA" 2.2 mm on a 2 mm plate: built as relief and measured with mode="relief": 13805 stroke cells, reads SARA. Measured as rebuild() does (default mode="intaglio"): 0 cells, reads "????", so rebuild raises Unchanged.
- **Effect:** Raised names and initials always fall back to the melted AI letters.
- **Fix:** fine_detail.rebuild: SD.measure(built, face, g, min(depth, 0.3), mode=layer mode). SELF-CHECK: parametrise test_fine_detail over intaglio and relief, both must read back "SARA".
- **In #334:** . **Effort:** S

## SURFACE-14 (P1, bug, CONFIRMED) Lettering supports only upper-case Latin: Arabic becomes "missing glyph" boxes and lower case can never be read back

- **Where:** `engine/surface_detail.py:721`
- **Evidence:** surf5.py: SD.glyph for every letter of two Arabic names returns the same 37-ring placeholder (DejaVu Serif has no Arabic), no warning. _alphabet(text) upper-cases, so "Sara" can never equal the reading. Glyphs are laid one by one, left to right: no joining, no right-to-left, no script fonts.
- **Effect:** Arabic, script and mixed-case names (the core of name jewellery) fail the read-back and keep the AI letters.
- **Fix:** Add uharfbuzz + fonttools + python-bidi: shape the whole word, one outline per word (union of glyph contours with kerning/joining), fonts chosen by script (OFL: Noto Naskh/Kufi Arabic, a script face, a serif). glyph(): raise when the font has no glyph (cmap lookup). read_text: compare the built word with the target word raster (IoU >= 0.8 whole, >= 0.6 per connected piece) instead of an A-Z alphabet. SELF-CHECK: "Sara", "sara", two Arabic names, "é": built and accepted; a word with one letter missing: rejected.
- **In #334:** . **Effort:** L

## SURFACE-16 (P1, bug, CONFIRMED) Textures on flat pendants land mostly on the rim, not on the face, and still pass

- **Where:** `engine/texture.py:1200`
- **Evidence:** surf6.py, hammered 25 mm disc pendant: verdict pass; vertices textured (> 0.01 mm): front face r<8 28 %, front r<12 20 %, rim 71 %. _step_texture uses bangle_chart for every non-ring although its docstring promises a plane.
- **Effect:** A hammered pendant looks smooth in front.
- **Fix:** _step_texture: for category other than bracelet use a planar chart (u=x, v=y) and weight = clip(n_z), region "front". Add to measure(): textured share of the visible front; fail under 50 %. SELF-CHECK: the disc: front share >= 60 %; a bangle unchanged.
- **In #334:** . **Effort:** M

## SURFACE-20 (P1, bug, CONFIRMED) Pair handling: small handed designs are copied, and handed outlines would be mirrored together with their lettering

- **Where:** `engine/earring.py:39`
- **Evidence:** surf6.py/surf4.py mirror_score: raised spiral 0.0022, letters 0.0000-0.0008 -> copy. Outline lobes: 0.8 mm -> 0.0047 and 1.6 mm -> 0.0111 -> copy; mirror only from about 3 mm (0.0229) at the 0.02 threshold. Mirroring lettering on an asymmetric outline is traced, not run.
- **Effect:** Left and right face the same way (profiles, wings, spirals), and a name could be reversed on one ear.
- **Fix:** make_earring(pair="auto"): decide from the spec (motif symmetry none/rotational -> mirror; lettering -> mirror the body before the text, text laid on both sides unreversed) and use mirror_score on a front height map normalised by relief area, threshold 0.05 of that area. SELF-CHECK: spiral, wing, 1.6 mm lobe -> mirror; disc -> copy; letter + wing -> body mirrored, text readable on both.
- **In #334:** . **Effort:** M

## SURFACE-27 (P1, test, TRACED) No test asks whether a mechanism works or whether a bail is attached

- **Where:** `engine/test_bracelet.py:1`
- **Evidence:** test_bracelet/test_findings/test_parts check clearance only, never retention or the clasp; test_pendant and test_earring use only discs; test_inlays* use a solid dome; test_fine_detail has no relief case.
- **Effect:** SURFACE-01, 02, 04, 05, 08 and 13 all pass CI today.
- **Fix:** New engine/mechanism.py: retained(a, b, release=None, step=0.1), swings(a, b, axis, deg), attached(metal, n) used by tests AND by verify as check "mechanism" for every category except ring (retention, clearance >= 0.3, assembly path, expected body count per category). SELF-CHECK: the present line_link and box_clasp must fail it.
- **In #334:** . **Effort:** M

## NOTESA-05 (P2, bug, TRACED) A cabochon measured from a lump much smaller than the photo's stone takes the lump's size

- **Where:** `engine/inlays.py:742`
- **Evidence:** analysis/INLAYS_HIDDEN_SIDES.md:100,124: CB05 cup 3.0 mm against about 5 mm in the photo. inlays.py:742-745 accepts the bump whenever max(bump L,W) <= 1.5*max(L,1); there is no lower bound, so the photo region's L,W are overwritten by a smaller AI lump.
- **Effect:** The emerald seat and the carat weight on the sheet are for a much smaller stone than the customer's photo shows.
- **Fix:** In the accept branch keep the bump's centre/normal/faces but take size from the photo when max(bump[3],bump[4]) < 0.75*max(L): L, W = photo L, W (and cut the bezel to that). Self-check: synthetic dome with a planted 3 mm lump and a 5 mm photo region yields StonePlan size >= 4.5.
- **In #334:** . **Effort:** S

## ORCH-31 (P2, test, TRACED) Non-ring end-to-end tests cannot see a wrong size or missing stones

- **Where:** `engine/test_nonring.py:233`
- **Evidence:** The cuff is ordered at wrist 165 mm, which is oval_for_wrist's default, and the P1 pendant reads 12 pave stones with no assertion that any is set.
- **Effect:** Hides ORCH-16 and ORCH-01.
- **Fix:** Order two non-default sizes and assert the measured result; assert stone counts.
- **In #334:** . **Effort:** S

## SURFACE-10 (P2, bug, CONFIRMED) White, yellow, turquoise and orange enamel are ignored without a word

- **Where:** `engine/inlays.py:377`
- **Evidence:** surf2.py: inlay_materials returns {} for "white enamel", "yellow enamel", "turquoise enamel", "orange enamel"; it knows only black, blue, green, red, pink, purple. HUES (174) has no such class.
- **Effect:** White enamel, one of the most common, becomes plain gold.
- **Fix:** Add white (low saturation, high value, not specular: reject pixels whose neighbourhood variance is metal-like), yellow, turquoise, orange classes to HUES and inlay_materials; an unknown colour must go to plan.missing (SURFACE-09), never be dropped. SELF-CHECK: one synthetic patch photo per colour is detected with IoU >= 0.8.
- **In #334:** . **Effort:** M

## SURFACE-17 (P2, bug, CONFIRMED) Texture chosen by loose word matching: "not hammered" gives hammered, "further" gives fur

- **Where:** `engine/texture.py:1009`
- **Evidence:** surf2.py: notes "not hammered, smooth polished band" -> hammered; "further detail" and "fully furnished" -> fur over the whole outside; "bark-free" and "embarked" -> bark.
- **Effect:** A polished ring can be delivered covered in fur or hammer marks.
- **Fix:** plan_from_spec: use only spec.techniques and metal.finish; if notes stay in, match r"\b(word)\b" and reject when not/no/without/free is within 3 words. SELF-CHECK: those five sentences give no layer; "hammered band" gives one.
- **In #334:** . **Effort:** S

## SURFACE-18 (P2, bug, CONFIRMED) Signet rings lose every other texture and the texture step is not told about stones

- **Where:** `engine/texture.py:1181`
- **Evidence:** surf6.py: plan_from_spec for a hammered, satin signet gives [hammered, satin] but the signet branch returns before planning. apply_signet(mesh, spec, up) has no protect argument, while step_texture passes seat zones to the other branch only.
- **Effect:** A hammered-shank signet comes out plain; a stone beside the table can be cut into.
- **Fix:** After apply_signet continue with layers = plan_from_spec minus table layers, region "shank"; add protect to apply_signet and drop strokes inside the zones. SELF-CHECK: hammered signet with one side stone: both layers in the report, seat volume unchanged.
- **In #334:** . **Effort:** M

## SURFACE-19 (P2, bug, CONFIRMED) The 0.15 mm minimum engraving depth overrides the rule for metal left underneath

- **Where:** `engine/surface_detail.py:1759`
- **Evidence:** surf5.py: plates 0.3, 0.6 and 0.9 mm all report depth_capped_by_plate True and depth_mm 0.15, leaving 0.15, 0.45 and 0.75 mm. Also `cap` is kept from the previous layer when a later layer has no thickness reading (traced).
- **Effect:** Letters on thin plates leave metal that does not fill or tears in polishing.
- **Fix:** build_detail: if th_in_p10 - 0.15 < 0.6*karat factor, thicken the back or skip the layer with verdict fail; reset cap = None at the top of each layer. SELF-CHECK: plate 0.3 and 0.6 -> fail or thickened; two layers (thin then thick) -> second depth is not capped.
- **In #334:** . **Effort:** S

## SURFACE-21 (P2, bug, TRACED) Hoops become drop earrings and an AI-modelled bail is trusted without a look

- **Where:** `engine/nonring.py:456`
- **Evidence:** BOUGHT_WIRE strips finding.hoop from the mesh, but earring_finding has no hoop case and returns drop_eye. pendant_bail returns "none" for any other bail.* and nobody checks that a hole exists; chain width is never passed to make_pendant.
- **Effect:** A hoop is cut away and replaced by an eye; a pendant can arrive with a closed bail or one the chain clasp cannot pass.
- **Fix:** earring_finding: hoop/huggie -> keep the hoop as metal, split and add hinge_knuckles + click post. pendant_bail "none": probe the top 30 % for a through hole >= 2.5 mm across Z/X, else add drop_eye. Pass chain_width (default 1.5, clasp tag 3.5 x 1.5 must pass). SELF-CHECK: solid fake bail -> drop_eye added; hoop spec -> hoop volume kept.
- **In #334:** . **Effort:** M

## SURFACE-24 (P2, bug, TRACED) Hidden-side rebuild is unused, and would swap the better half of the head if it were used

- **Where:** `engine/hidden_sides.py:417`
- **Evidence:** Only tools/evaluate_inlays_hidden.py imports hidden_sides. complete_mirror 417-425 replaces one half by the other when it is >= 0.5 % heavier under symmetry "mirror", so a fuller correct side can lose to a melted one.
- **Effect:** Dead for customers; dangerous if wired as is.
- **Fix:** Do not wire it. Take plan/gallery rules into the CAD templates and delete the module once #334 is the only path.
- **In #334:** . **Effort:** S

## SURFACE-25 (P2, workflow, TRACED) Time: texture runs castability 2-3 times, and #334 loses the #379 speed fix

- **Where:** `engine/texture.py:1133`
- **Evidence:** step_texture calls castability_of on input and output (and again on the retry). On #334 castability_of lacks solid=C.solid_of(mesh) from main (#379). Plain hammering of a small disc took about 40 s without castability on the loaded machine. inlays.run_copies fits n^2 poses; _clusters builds a graph on up to 4 M samples.
- **Effect:** Minutes lost per design against the time limit.
- **Fix:** Port the solid= argument to #334; pass the job castability of the input in as baseline and check only the output; run_copies: fit one pose and reuse pair_map for the copies; _clusters: voxel-label (scipy.ndimage.label at 0.15 mm) instead of query_pairs. SELF-CHECK: same verdicts on the test meshes, wall time logged and at least halved.
- **In #334:** . **Effort:** M

## TESTS-02 (P2, test, CONFIRMED) Necklace class-size assertion is one-sided (`a or b`): any size up to 33 mm passes, including a wrong class size

- **Where:** `engine/test_nonring.py:87`
- **Evidence:** `assert abs(max(e) - 30.0) < 2.0 or max(e) <= 33.0` reduces to max(e) <= 33.0 (lower bound never applies); line 131 is also upper bound only. Copied engine to a reader probe, set CLASS_SIZE_MM necklace 30->16 and earring 25->14, ran test_nonring.py sections 1-3: exit 0.
- **Effect:** A non-ring piece delivered at about half size passes the sizing test (ORCH-31 covers only the end-to-end section).
- **Fix:** Line 87: assert abs(max(e) - 30.0) <= 0.5, e. Line 131: assert abs(cpe.report['size']['extents_mm'] longest - 25.0) <= 0.5 (assert on the whole cast_part mesh extents, with a lower bound). When SURFACE-07 changes the sizing policy, keep both bounds.
- **In #334:** . **Effort:** S

## SURFACE-26 (P3, bug, CONFIRMED) bar_link without inlay is still an open frame

- **Where:** `engine/parts.py:200`
- **Evidence:** surf2.py: bar_link(inlay=None) "plain polished bar" has genus 3, two joints explain 2; the light window goes through. parts.py is used only by tools/multipart_bench.py today.
- **Effect:** Shows once parts.py is wired in.
- **Fix:** Make the light cut blind (floor 0.8) when inlay is None. SELF-CHECK: genus == 2.
- **In #334:** . **Effort:** S
