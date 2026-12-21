# Package C: Full-CAD builder

48 items: 3 P0, 21 P1, 23 P2, 1 P3

## CAD334-02 (P0, bug, CONFIRMED) #386's content gate passes signets that were built as plain bands

- **Where:** `engine/cad/content.py (#386):149` (also reported as KNOWDATA-01, CADLIB-01)
- **Evidence:** Built CB14, CB13, rg112 and stark from their recorded readings (no sketch) in pr386: each came out as one shank element with 0 stones. content.check returned pass True, graded ['stones','motif'], failing [] for all four (scroll and acanthus signet, skull, calligraphy, wolf head). For CB14 quality.gate_assembly also returned pass and castability pass. The motif rule uses head surface / head footprint, and a bare band's own top meets the 1.2 bar. When the job has a sketch, the sketch_area 0.35 check may catch some; not tested, no signet sketch here. Root cause of the drop: CADLIB-01.
- **Effect:** A customer who orders a crest signet can be sent a plain band with every automatic check green (tension N2 also passes as a 4-claw head).
- **Fix:** Grade by element, not by area: every head style, motif and technique in the reading must map to a built Part (role + template) or the gate fails with its name. Add the 4 signets, N1 and N2 as must-fail tests.
- **In #334:** . **Effort:** M

## CADLIB-02 (P0, bug, CONFIRMED) Stones the intent cannot lay out are dropped, and the gate is told to expect the smaller number

- **Where:** `engine/cad/intent.py:1953`
- **Evidence:** Three-stone spec (centre round + side round count 2, arrangement 'single'): intent has 1 stone, 1 built, only it.notes says 'has no layout rule yet: left to the builder'. job.py:1931 passes expected_stones = len(d['stones']) = 1, so the count check passes. Recorded readings: fivestone 4 of 5 (n_side rounding, line 1157), H3 14 of 22, rg173 0 of 1 accent, scrollband 0 of 4, rg190 and rg230 0 of 1. Nothing reads it.notes. #385 and #386 pass the same number.
- **Effect:** A ring with missing stones is reported as complete.
- **Fix:** job.step_cad: expected_stones = sum(g.count for g in spec.stones if g.count) from the DesignSpec, with a list of dropped stones and their written reasons from intent (clear_band_pave) allowed only up to 5 % of melee and never for role centre/side/accent. In intent, replace the note at 1953 with it.missing.append(group), which plan.build turns into PlanGap. band_stones: for an odd count with no centre stone put one stone at theta 0 and (n-1)/2 each side. Self-check: three_stone builds 3, fivestone 5; a spec with an unknown arrangement raises PlanGap.
- **In #334:** . **Effort:** M

## CADLIB-03 (P0, bug, CONFIRMED) Any round claw head of 2.4 mm or less kills the whole process (segfault in _rail)

- **Where:** `engine/cad/heads.py:449`
- **Evidence:** heads.claw_head('round', d, d) run in its own process: d = 1.2, 1.5, 1.8, 2.0, 2.1, 2.2, 2.3, 2.4 -> SIGSEGV; 2.5 ok. faulthandler stack ends in _rail -> path.offset2D(offset - d/2, 'arc'). Same on main (2.0 and 2.4 crash, 2.5 ok; main line 370). Reading rg168 (2.08 mm centre) crashed in my run; rg154 has the same centre size and its crash is recorded in CHECKPOINT.md (not rerun). The guard `offset - d/2 > -0.4*W*scale` lets the inner circle collapse and OCC crashes.
- **Effect:** A signal cannot be caught by the PlanGap/except path: the job dies with no result and no escalation. Small accents and three-stone sides are exactly this size.
- **Fix:** heads._rail: compute inner half-width ri = min(L,W)*scale/2 + offset - d/2. If ri < 0.15 mm build a solid disc (outer only). For 'round' build both wires with cq.Workplane().circle(r); for other cuts offset outline_points with shapely buffer(join_style=1) and make a wire from the points, never OCC offset2D inward. Also run cad_build in a child process in job.py so a native crash becomes an escalation. Self-check: subprocess test over every cut x W in 1.2..3.0 step 0.1, return code 0 and one valid solid each.
- **In #334:** . **Effort:** S

## CAD334-07 (P1, bug, CONFIRMED) A full eternity ring with a mirror-symmetric reading gets half its stones

- **Where:** `engine/cad/intent.py:1156`
- **Evidence:** Benchmark N1 (34 asscher, channel, arrangement eternity): intent and build hold 17 stones. Line 1156 halves the count per side when symmetry is mirror, then the placement loop runs one side only, `(+1, -1) if arrangement != 'eternity' else (+1,)`. The setting also becomes 'pave' instead of channel. Odd rows lose one stone (5 oval -> 4, 9 princess -> 8). #334's gate expects the intent's own count, so it passes; #386's content gate fails it (17 vs 34).
- **Effect:** Half-set eternity ring.
- **Fix:** Use the same condition in both places (eternity: one run of g.count); place an odd stone on the centre line.
- **In #334:** ; #386 (detects, does not repair). **Effort:** S

## CAD334-13 (P1, bug, TRACED) A photo-vs-CAD mismatch can end without a correction and without a failure

- **Where:** `engine/cad/compare.py:335`
- **Evidence:** corrections() treats a fixed list of keys as handled; one of these that yields no override appears neither in the overrides nor in the open list. After ROUNDS = 3 the last rebuild is not judged again. verify.undeliverable_steps ignores compare_* verdicts on #334, #385 and #386, although compare.py's docstring says what still differs is 'never delivered silently'.
- **Effect:** A ring the judge called different can still be delivered.
- **Fix:** Return unhandled keys as open; judge the final build once more; make an open mismatch or a compare fail undeliverable.
- **In #334:** . **Effort:** S

## CAD334-14 (P1, bug, TRACED) The API judge is told that the photo's own zooms are CAD renders

- **Where:** `engine/cad/compare.py:241`
- **Evidence:** Prompt: 'The first image on this sheet is a customer's photo of a ring; the others are renders of our CAD'. Row 2 of compare.sheet is zooms of the photo. Still there in #386 (compare.py:305); #386's separate judge_sheets.py labels the tiles correctly.
- **Effect:** The judge can credit the photo's detail to our CAD.
- **Fix:** Reuse the labelled tiles of judge_sheets.build_request in AnthropicProvider.
- **In #334:** . **Effort:** S

## CADLIB-04 (P1, bug, CONFIRMED) H1's ragged metal under the halo: the shoulder rise spikes under a pocketed centre stone

- **Where:** `engine/cad/plan.py (#334):894` (also reported as CAD334-04)
- **Evidence:** Rebuilt H1 with overrides band_width=wide, head_height=low on current code (image a reader probe): three horns stand under the halo. Captured arrays: final band thickness at theta 0,3,6,9,12,15,18 = 3.37, 2.62, 1.97, 1.97, 2.17, 2.83, 3.62 mm. The stone gap from head_gap is 1.88 at 0 deg but 0.45 at 9 deg, though the culet (0.42 above the bore, per the build report) is well under the band's top at 0 deg: rays in head_gap start at the band's top, i.e. inside the stone there, so they miss its pavilion and only the outer rays report. The cap is therefore loose at the centre, tight at 6-12 deg, loose again outside: spike, valley, shoulder (the ray-inside step is inferred from these heights, the arrays are measured). RISE_CAP_SMOOTH_DEG does not remove it. Flared to 10.48 mm wide, the bumps run across the whole head.
- **Effect:** Known proof defect on H1 (judge scored details 2). Looks like torn metal and cannot be polished.
- **Fix:** In plan.head_gap, for gems: cast from the bore side too and when the origin is inside a gem (odd hit count, or mesh.contains) set the gap to (first hit from bore - band top), i.e. negative. In rise_shoulders: (a) leave stones of heads whose kind is in SOCKET/DIP_ENCLOSED out of the cap, since the cup is subtracted from the shoulder anyway; (b) after the cap, make t_new unimodal: from the peak inward t = np.minimum.accumulate toward theta 0; (c) under a WRAP_PLATE halo fill to wrap_h + RISE_SINK_MM wherever room allows, so the band meets the halo with no window. Self-check: H1 with those overrides: the sign of diff(t) changes at most once for theta 0..45 and a front silhouette of the band under the halo has no local maximum between the shoulders.
- **In #334:** . **Effort:** M

## CADLIB-05 (P1, bug, CONFIRMED) Every plain band shows a seam line at about 100 deg where its two sweeps overlap

- **Where:** `engine/cad/plan.py (#334):325`
- **Evidence:** H1 rebuild (H1ov.png) shows a groove line across both band sides at about +/-100 deg, also visible in the mermaid render. build_bands sweeps the head part to 100 deg and the bottom part from 80 deg, each sinking FORK_INSET_MM over its last 10 deg. Per-part sections on mermaid: head part 5.10 wide at 98 deg against 5.19 for the bottom part, bottom part 4.60 at 84 deg against 4.69: the surfaces cross at a shallow angle. The risen path also uses 1 deg samples for both pieces, so near-coincident facets probably interleave (line seen, exact facet cause inferred).
- **Effect:** A visible line on the largest polished surface of almost every ring.
- **Fix:** Use one tube for a closed band: plan._tube_band already builds one manifold3d tube for spiral passes; add closed=True (join last ring of vertices to the first) and use it in build_bands for the no-arms case, for the rows case and in rise_shoulders. Drop shank_bottom, _sink_ends and the 80/100 split. Self-check: one part, one body, genus 1; normal turn between neighbouring rings along theta 70..110 under 2 deg on H1, H6 and mermaid.
- **In #334:** . **Effort:** M

## CADLIB-06 (P1, bug, CONFIRMED) Band curves carry the designers' heads: rings.json head sectors of 0 deg widen the band up to 5 times

- **Where:** `engine/cad/intent.py:230`
- **Evidence:** curve_template takes the median of exemplar curves outside each head sector. ring008 is recorded with head 0/0 deg but w_rel 8.8 at 0 deg and 6.6 at 20 deg (its head). For the flat-band archetype that gives intent widths H1: 5.33 at 0 deg, 14.8 at 5-20 deg, 12.3 at 25, 3.6 at 30 (halo is 12.5 wide). ring021 and ring008 readings the same. Second fault: exemplars join the median at different angles, so the curve jumps where one ends: mermaid 4.08 at 95 deg to 6.45 at 100 deg, and the BUILT band is 4.65 wide at 80 deg, 5.54 at 110, 3.37 at 180 (an hourglass); scrollband +2.72 at 95-100. Same values on main. _head_end clamps only the first 35 deg.
- **Effect:** Bands with a waist or bulge no designer drew; stone placement reads the 14.8 mm width.
- **Fix:** 1) knowledge/design_grammar/rings.json: re-measure ring008 (and check fivestone and scrollband, also 0/0); add a loader check in intent.exemplars that rejects a head sector of 0 when w_rel at 0 deg > 1.5. 2) curve_template: after the median, blend from the grammar curve to the exemplar curve over 20 deg past the largest head sector, then force w_rel to be non-increasing from the head to the bottom unless grammar says otherwise. Self-check: for all 26 ring readings, max \|diff w\| per 5 deg < 0.5 mm outside bypass/arm styles and w never increases by more than 0.1 mm going to the bottom.
- **In #334:** . **Effort:** S

## CADLIB-07 (P1, bug, CONFIRMED) Pave on an eye bypass floats in the air on one side of the ring

- **Where:** `engine/cad/intent.py:1236`
- **Evidence:** H2 reading plus a 20-stone pave row: the ten stones at +x have 0.65-0.72 of their sphere in the band, the ten at -x have 0.00. The union has 19 bodies: 18 loose beads of 0.093 mm3, which plan.to_mesh drops as debris (< 1.0 mm3) and records only in asm.meta. at() uses y(a) for both sides unless mirror == 'anti'; the eye strand runs from -(180+E) to 360+E with mirror False, so side -1 must read the strand at 360-a.
- **Effect:** Ten stones counted as set, with nothing under them.
- **Fix:** In band_stones.at()/dome(): if the carrier path has mirror False and spans more than 180 deg, look up t, w, y, r_in at theta = 360 - a_ for side == -1. In plan.to_mesh raise PlanGap when a dropped piece is a retainer of a placed stone (test each dropped piece's box against part.retainers). Self-check: every pave stone of that spec has >= 0.4 of its sphere in the band; union has 1 body before debris removal.
- **In #334:** . **Effort:** S

## CADLIB-08 (P1, bug, CONFIRMED) Rows of large stones cut the band into pieces

- **Where:** `engine/cad/plan.py (#334):1366`
- **Evidence:** adcad323 reading (6 emerald cuts, 5 mm, on a band about 2.4 mm wide): union gives 8 bodies: lower band 120.2 mm3, four fragments of 3.4-3.55 mm3 and beads. Image adcad323_top.png shows the ring open across the top. Band stones go straight to seat_stones, which cuts the seat into the plain band and adds beads. A reading set as 'channel' (12 princess) is also built as bead seats: no channel walls exist.
- **Effect:** Eternity, half-eternity, five-stone and channel rings, all common orders, cannot be built.
- **Fix:** New heads.stone_row(stones, retention): for each stone a collet/claw basket from claw_head, neighbours sharing claws at the girdle gaps, two side rails (>= 0.8 mm square) swept along the band curve through the baskets and a base rail on the bore; retention='channel' uses two walls >= 0.8 mm with a 0.15 lip instead of claws. Use it in plan.build when stone W > 0.6 x band width or depth > band thickness - 0.5; the band stops where the row starts. Until then raise PlanGap on that same condition. Self-check: adcad323, fivestone and channel spec: 1 body, all stones placed, section between seats >= 0.7 mm.
- **In #334:** . **Effort:** L

## CADLIB-09 (P1, bug, CONFIRMED) Heart, baguette, trillion and cabochon crash the CAD build

- **Where:** `engine/cad/heads.py:45`
- **Evidence:** claw_head with each -> ValueError unknown cut, on both trees. design_spec.SHAPES allows them and intent lays them out, so plan.build raises ValueError, not PlanGap.
- **Effect:** Any reading with these cuts fails; baguette side stones and cabochon centres are everyday high-jewellery work.
- **Fix:** Extend export.CUTS (proportions) and heads.outline_wire / outline_points / claw_layout / seats.seat_cutter: baguette = straight and tapered rectangle with 0 corners and 4 corner or bar claws; trillion = 3 bowed sides, 3 V claws; heart = two arcs plus cleft, V claw at the point, 2 lobes, 1 cleft; cabochon = round/oval outline, flat base, dome crown, bezel only. Also add pear, marquise, heart to intent.OUTLINE_POWER (line 53: unknown shapes use an ellipse). Self-check: matrix test all SHAPES x claw/bezel/halo: one solid, one stone.
- **In #334:** . **Effort:** M

## CADLIB-10 (P1, bug, CONFIRMED) Shank styles crossover and cathedral, galleries and joint blends are read but build the plain ring

- **Where:** `engine/cad/plan.py (#334):1538`
- **Evidence:** Same solitaire with shank.plain, shank.crossover and shank.cathedral: 349.452 mm3 each. The library has _crossover (shanks.py:307) and heads.cathedral (heads.py:883), but product code never calls shanks.build, heads.cathedral, pave_field, cluster_head, lattice_panel, engrave or granules (grep: only tools and tests). plan.build:1538 skips head.*.gallery with `continue`; joint fillet/span values are never read; build_centre ignores prong_style, prong_d and gallery heights.
- **Effect:** The report says what the design has while the metal is plain; the vocabulary is much smaller than it looks.
- **Fix:** In plan.build_bands dispatch on shank.style: crossover -> sweep the two crossover paths of shanks._crossover converted to the plan frame; cathedral -> add heads.cathedral arches from the shoulder (35-45 deg) to the head rail. For '*.gallery' call a gallery builder (an under-rail at the halo/cluster outline scaled 0.8 on 4-8 struts). Pass e['params'] prong_d/prong_style/n into claw_head. Raise PlanGap for any style, element or parameter with no consumer. Self-check: vocabulary test - each shank/head/gallery style must change volume by > 0.5 % or surface by > 0.1 mm max distance from plain, or raise.
- **In #334:** . **Effort:** L

## CADLIB-11 (P1, bug, TRACED) Openwork heads are one outline wire on posts: why filigree ring 011 has 12 % of the designer's detail

- **Where:** `engine/cad/plan.py (#334):1260`
- **Evidence:** build_motif makes a single closed round wire at one height plus posts; its element params carry infill 0.25-0.30 and filigree techniques, but nothing reads them (only outline_top, frame.outline_wire and top_above_finger are used). ornaments.filigree_panel / lattice_panel are not called by plan.
- **Effect:** Every openwork, filigree and lattice head is an empty frame.
- **Fix:** Land track M (origin/claude/track-m-filigree @a1227ab, #390; its own report: 011 at 88 % of designer area, 14.19 g vs 13.81 g, one body) and make build_motif raise PlanGap when the reading lists filigree/lattice/scroll and no infill builder ran. Self-check: surface area of 011 >= 80 % of the designer file's and one body.
- **In #334:** . **Effort:** M

## CADLIB-12 (P1, upgrade, CONFIRMED) All non-ring pieces stop at NotImplementedError; the builders already exist on unmerged branches

- **Where:** `engine/cad/intent.py:1893` (also reported as SURFACE-28)
- **Evidence:** design_intent raises for category != ring: 10 of 36 recorded readings (H4, H5, H7, crossrod, earring122, glbr0013/20/31, gpd0006, neck10010). Bracelets: track-k-bracelets @8b7c520 (#387, bracelets.py 1360 lines, plan.build_bracelet). Pendants/earrings: track-l-pendants @4e4bc5c (#389). I read only their diffstats, not the code.
- **Effect:** No bracelet, pendant or earring can use the approved CAD-only path.
- **Fix:** Merge #387 then #389 onto #334, one dispatcher in plan.build by category (ring / bracelet / pendant / earring), and apply SURFACE-01, -02, -04, -05 (link hold, clasp, bail, post) as acceptance tests on them. Self-check: all 36 readings return an assembly or a named PlanGap, none NotImplementedError.
- **In #334:** . **Effort:** L

## CADLIB-13 (P1, upgrade, CONFIRMED) Dome pave, signet, flower cluster and figurative heads have no builder

- **Where:** `engine/cad/plan.py (#334):1543`
- **Evidence:** PlanGap seen for: dragon (head.signet_table), pavedome (head.dome_pave; ring008 has the same style, not run), rg180 (head.flower_cluster), panther (figurative needs a sketch), rg158 and rg230 (openwork needs an outline). engine/pave_dome.py already builds domes and their pave (build line 216, pave line 567) but plan does not import it.
- **Effect:** These families always escalate: no STL.
- **Fix:** 1) head.dome_pave: call pave_dome.params_for(id), build, pave and wrap as Part (S). 2) head.signet_table: loft from the band section at 40 deg to the table outline (round/oval/cushion/shield) at z = r0 + 2.5..4, table edge fillet 0.3, optional recess for relief (M). 3) flower_cluster: merge track-j rosette.py (M). 4) relief on signets: merge track-j relief.py/dome.py (#388) with a face budget. Self-check: each named reading builds one body with the read stone count.
- **In #334:** . **Effort:** L

## CADLIB-14 (P1, upgrade, CONFIRMED) Joints are raw intersections: no fillet anywhere between claw, post, halo, shoulder and band

- **Where:** `engine/cad/plan.py (#334):1563`
- **Evidence:** Renders of H1, mermaid, adcad323 (audit/cadlib_tmp): bare straight cylinders (build_posts, d >= 1.0) meet the band and head at sharp corners; the halo is a flat plate with a separate 0.5 mm vertical skirt. Code: Assembly parts are only unioned; joints' fillet values unused (CADLIB-10).
- **Effect:** The main reason output looks like stacked primitives rather than a designer's work; sharp inside corners also cause casting tears and are hard to polish.
- **Fix:** Add plan.blend_joints(man, joints): for each joint take a local box (2 mm around the intersection curve of the two parts), build signed distances of both parts on a 0.08 mm grid, combine with polynomial smooth-min k = 0.4 (posts/shoulders) or 0.2 (claws), mesh with manifold3d.Manifold.level_set, union the result, clipped to the box and minus seat cutters and bore. Replace posts by a tapered collet (claw_head legs continued to the band, d 1.0 -> 1.4 at the foot). Self-check: at each joint min concave radius >= 0.2 mm, volume change < 2 %, stones' seats unchanged (STONES gate), added time < 60 s per ring.
- **In #334:** . **Effort:** L

## KNOWDATA-03 (P1, bug, CONFIRMED) Full-CAD bezel wall is 0.55 mm for every stone size; recommend and the bench table ask 0.8 above 8 mm, tapered to the lip

- **Where:** `pr334/engine/cad/heads.py:59`
- **Evidence:** bezel_head(round 3, 6.5, 10) meta wall 0.55 each; for a 10 mm bezel recommend says wall_base 0.80 (kd_probe4.py) and cad/intent puts wall_base/wall_lip in params, but plan.build_centre (plan.py:456) passes neither. knowledge/expert/bench_setting/engine_defaults.yaml wall_thickness: <=5 0.45->0.25, 5-8 0.45..0.8 lip 0.3, >8 0.8/0.4.
- **Effect:** Large centre stones get a bezel about 30% thinner than the shop rule; small ones have no thin burnishable lip.
- **Fix:** plan.build_centre: pass wall=params.get('wall_base') and lip=params.get('wall_lip') to H.bezel_head; give bezel_head a lip argument that tapers the outer wall above the girdle from wall to lip (designer splay about 10 deg). Self-check: radial wall at girdle = recommend value +-0.05 and at the rim = lip value +-0.05.
- **In #334:** . **Effort:** M

## STONES-02 (P1, bug, CONFIRMED) The CAD stone gate passes a stone whose culet is buried in metal (5 %, bar 8 %)

- **Where:** `engine/cad/quality.py:355`
- **Evidence:** probes/st_gate.py on the pr334 code: the shallow seat of STONES-01 with four claws, 6.5 mm round: stone_checks PASS, metal_share 0.0542, no problems. The bar is one number for the whole stone (STONE['sunk'] = 0.08, quality.py:61); prong bite is above the girdle, a buried culet is below it, and both share one allowance. Current good CAD builds read <= 1.5 % (H1 33 stones <= 0.26 %, H2 8 stones <= 1.5 %).
- **Effect:** A seat the stone physically cannot enter is signed off as set. #385 reads this grading for CAD stone_seats, so the false pass spreads.
- **Fix:** In stone_checks also measure the pavilion alone: cut the stone body with a half-space at girdle bottom - 0.15*W along the stone axis (manifold trim_by_plane), intersect with metal; fail 'culet buried' when > 0.5 % of the stone volume. Keep 8 % for the crown side only. Self-check in cad/test_quality.py: the shallow seat above fails; the H1/H2 rebuilds still pass.
- **In #334:** . **Effort:** S

## STONES-03 (P1, bug, CONFIRMED) culet_pockets takes the band's seat cutters away and gives back a pocket only on the centre line: stones over an off-centre arm are buried (root cause behind H2's 87 % / 64 %)

- **Where:** `engine/cad/plan.py:1118`
- **Evidence:** probes/st_h2b.py on pr334: H2's committed reading, live intent, cluster turned 60 deg so its ends lie over the eye's passes: as shipped [0.4405, 0, 0, 0, 0, 0, 0, 0.6189] FAIL; same build with culet_pockets disabled [0, 0, 0, 0, 0, 0, 0, 0.012] PASS. Code: `p.cutters = c - band` for every head, then `cut = cone ^ slab` with slab \|y\| < w0/2 - 0.3, w0 being the shank path's width at y = 0; an eye/bypass arm runs at y = +-3 mm. The original H2 case (87/64) was avoided in 235fedb by turning the cluster onto the eye's axis (my rebuild of the current intent: all 8 <= 1.5 %, pass), not by fixing the pocket. The gate does catch it.
- **Effect:** Any ring whose arm passes under a head stone away from the centre line (bypass, eye, split shank, toi-et-moi, wide cluster) gets buried stones, fails the gate and escalates, costing a full rebuild inside the 30 minutes.
- **Fix:** In culet_pockets: use the carrying arm's own path and width (_carrier_at) at the stone's angle: centre the slab at the arm's y there and use half = w_arm/2 - POCKET_WALL_MM. Where `(cone - slab) ^ band` is not empty (stone wider than the arm), subtract the head's original seat cutter for that stone from the band instead of the slab-limited pocket, then let the wall check decide; if the arm is cut under 0.3 mm, raise the head by the shortfall. Self-check: st_h2b.py at turns 0, 30, 60, 90: every stone < 2 % in metal.
- **In #334:** . **Effort:** M

## STONES-07 (P1, bug, CONFIRMED) Loose fancy stones lose their length direction: the seat is cut along x_axis, the stone is placed with x_axis None

- **Where:** `engine/cad/plan.py:1386`
- **Evidence:** probes/st_oval.py: seat_stones + stone_checks, oval 4.0x2.5 with x_axis [1,0,0] passes (1.1 % in metal), with [0,1,0] FAILS 17.3 % 'sunk'; marquise 4.0x2.0: 2.2 % pass, 22.8 % fail. The cutter uses s.get('x_axis') (l.1384), the StonePlacement gets None.
- **Effect:** Ovals/marquises/pears set into a band or motif in any direction but the default are drawn, exported to the 3DM and graded crossways; the gate fails a correct seat and the job escalates.
- **Fix:** l.1386: pass tuple(s['x_axis']) if s.get('x_axis') else None instead of None. Beads for a fancy stone also use min(size)/2 as radius (D, l.1376): place them on stone_outline points. Self-check: st_oval.py passes in 0, 45, 90 deg with share < 3 %.
- **In #334:** . **Effort:** S

## STONES-24 (P1, upgrade, CONFIRMED) BIGGEST UPGRADE: build stones only through the CAD path and retire freeform paving of AI meshes

- **Where:** `engine/cad/plan.py:1366`
- **Evidence:** pr334, 1 thread: H1 live intent 33 stones, build 30.9 s, all <= 0.26 % in metal, all retained; H2 live intent 8 stones, build 27.3 s, pass; archived intents: union 3-5 s, stone checks 4-24 s. The mesh path costs about 56 s per field per round at 1.9 M faces and 2,737-3,885 s for CB04 (task brief; LAUNCH_GATE.md l.104).
- **Effect:** Stones are exact, countable and gated in about a minute instead of most of an hour. This is the only route seen that fits 30 minutes with margin.
- **Fix:** Merge #334, make CAD the default for rings with a reading; after STONES-02/03/07/18 land, run the mesh path only for figures the CAD library cannot build, with a hard 300 s cap on step_seats that ends in an explicit 'not deliverable' and not a silent pass. Self-check: the seven sample readings (H1 H2 H3 H6 W1 W2 W3) build and pass stone_checks in < 120 s each on ubuntu-latest.
- **In #334:** . **Effort:** M

## SURFACE-11 (P1, bug, CONFIRMED) Full CAD (#334) drops enamel, inlay, engraving, hand engraving and all textures without a report line

- **Where:** `engine/cad/intent.py:1380`
- **Evidence:** surf7.py on the #334 tree: intent.ornaments with techniques texture.hammered, engraving.hand, enamel.champleve: 0 elements, report []. milgrain makes an element but plan.py about 1541 reports it "skipped ... not yet placed (cosmetic)". job.py 2073 `if not cad` skips step_texture; cad_geometry returns [] for inlay_solids. ornaments.engrave / textured_mesh are called only by test_ornaments.py.
- **Effect:** On the approved product path a hammered or enamelled ring is delivered plain, and no gate sees it.
- **Fix:** intent.ornaments: end with a loop over spec.techniques; anything not handled gets a PlanGap/report row {"technique","status":"not built"} that verify fails on. Then wire: textures -> ornaments.textured_mesh after tessellation on named CAD faces; engraving -> ornaments.engrave on the target face; enamel -> pocket feature with floor check (SURFACE-08); milgrain -> place it in plan.py. SELF-CHECK: one spec per technique id in knowledge/expert/design_vocabulary/techniques.yaml: built or reported, never silent.
- **In #334:** . **Effort:** L

## TESTS-01 (P1, test, CONFIRMED) Claw-head test passes with every claw cut off at the girdle: nothing checks that a stone is retained

- **Where:** `engine/cad/test_heads.py:60`
- **Evidence:** a reader probe: H.claw_head round 5 and oval 8x6, everything above the girdle top subtracted, then test_heads.seat_checks: all four checks ok, FAILS=[] (8/8 sides 'held'). cad.quality.stone_checks on the same metal: False, 'not retained: no metal over the girdle'. seat_checks only counts metal within 0.15 of the girdle ring and pavilion; claw count/diameter come from p.meta. Line `if len(ring) == 0: continue` also skips holding and bearing silently. Halo/pave fields are only sampled (12-15 stones).
- **Effect:** A regression in cad/heads that shortens claws, bezel lips or beads passes CI; stones fall out of the cast ring.
- **Fix:** In seat_checks add: from cad import quality as Q; r = Q.stone_checks(metal, stones); check(r['pass'], f'{label}: {r["problems"][:3]}') on ALL stones (drop sample=). Replace `continue` on an empty ring with a FAIL. Verified that stone_checks rejects the decapitated heads.
- **In #334:** . **Effort:** S

## CAD334-17 (P2, test, TRACED) The gate tests seed bad stones and gauges, never a missing element or a wavy band

- **Where:** `engine/cad/test_quality.py:195`
- **Evidence:** seeded() plants stone, gauge and surface defects. CAD334-02 and CAD334-04 both pass the gate and no test covers either.
- **Effect:** The two worst visible faults go through with green tests.
- **Fix:** Add seeds: signet without table, eternity with half its stones, W-shaped band top, and a mesh changed after grading.
- **In #334:** . **Effort:** S

## CADLIB-15 (P2, bug, CONFIRMED) Cuff opening is wrong size: 27.8 asked gives 33.0 mm, 35 gives 41.6 mm; and it faces the wrong way

- **Where:** `engine/cad/shanks.py:370`
- **Evidence:** Built and measured on both trees: opening is on -Y while the frame and docstring put the head/gap at +Y. asin(gap/2/b) uses the minor half-axis b, but the opening lies along the major axis a. 41.6 is outside the module's own CUFF_GAP_MM range. test_shanks checks only the inner size.
- **Effect:** A cuff that falls off the wrist, if this builder is wired in.
- **Fix:** gap_half = degrees(asin(gap/2/a)); shift th by +pi/2 so the gap is at +Y. Note a sweep ends normal to its path, so solve gap_half by one Newton step on the measured inner corner distance. Self-check: measured inner opening = asked +/- 0.2 for 25, 28, 32, 35 and at y > 0.
- **In #334:** . **Effort:** S

## CADLIB-16 (P2, bug, CONFIRMED) multirow with head_gap_deg fails on #334 (works on main); spiral ignores its top width and thickness

- **Where:** `engine/cad/shanks.py:345`
- **Evidence:** ShankParams('multirow', rows=3, head_gap_deg=40): RuntimeError 'the shank parts did not fuse into one solid' on #334, valid on main. Spiral with top 1.6 and 3.0: 222.515 mm3 both (222.517 on main). The +Y bar at the head stands in the gap, touching nothing; main did not test connectivity.
- **Effect:** Documented parameters that crash or do nothing.
- **Fix:** _multirow: for the +Y bar, when head_gap_deg > 0 place two bars at +/-(gap/2 + 6 deg) instead. _spiral: taper w and t with _taper(deg, wb, wt) as _cuff does. Self-check: one solid for gap 0/20/40; volume differs when the top width differs.
- **In #334:** . **Effort:** S

## CADLIB-17 (P2, bug, CONFIRMED) Asked claw count is ignored for all cuts but round

- **Where:** `engine/cad/heads.py:263`
- **Evidence:** claw_layout(n=8): cushion 4, princess 4, emerald 4, pear 5, oval 6; n=6: cushion 4, emerald 4, princess 4, pear 5. A cushion reading with 8 prongs builds 4. Same on main.
- **Effect:** An 8-claw cushion in the photo comes out with 4 and nobody is told.
- **Fix:** For cushion/emerald/radiant/asscher/princess: n=8 -> two claws per corner, n=6 on L/W > 1.2 -> corners plus mid long sides; oval 8 -> 8 at equal arc length; pear 6/7. Any other n: raise ValueError -> PlanGap. Self-check: len(layout) == n for all supported pairs, else raises.
- **In #334:** . **Effort:** S

## CADLIB-18 (P2, bug, CONFIRMED) Double claws come out as one fat claw

- **Where:** `engine/cad/heads.py:315`
- **Evidence:** Section 0.6 mm above the girdle with double=True: 4 islands of 1.21 mm2 (single: 4 of 0.66), not 8. Pair centres are +/-0.32 d apart. The test checks only that there is one body.
- **Effect:** Double-claw heads, a classic designer signature, look like clumsy single claws.
- **Fix:** Use d2 = max(prong_min_d, 0.75 d) and centres +/-(0.5 d2 + 0.12); fuse the pair only below the girdle. Self-check: 8 islands above the girdle, 4 below the rail.
- **In #334:** . **Effort:** S

## CADLIB-19 (P2, bug, CONFIRMED) Open milgrain runs break into loose beads while reporting them fused

- **Where:** `engine/cad/ornaments.py:440`
- **Evidence:** milgrain(line, 0.5, closed=False): length 1.0 -> 3 solids, 1.5 -> 4, 2.0 -> 5 with meta pitch 0.45; 0.7 and 2.9 -> 1. n = L//pitch + 1 but resample rounds the step, and the check tests the wished pitch. Same on main. Tests cover only closed runs.
- **Effect:** Beads fall off or are dropped as debris.
- **Fix:** n = ceil(L/pitch) + 1; used = L/(n-1); resample to exactly n points; keep the check on `used`. Closed: n = ceil(L/pitch). Self-check: one solid for L in 0.5..5 step 0.1, open and closed.
- **In #334:** . **Effort:** S

## CADLIB-20 (P2, bug, CONFIRMED) pave_field(radius) returns a flat plate

- **Where:** `engine/cad/heads.py:726`
- **Evidence:** pave_field(8, 8, 1.2) and radius=9 have identical bounds and stone direction (0,0,1), on both trees.
- **Effect:** A curved field would float over the band; the parameter lies.
- **Fix:** Map plate, stones, cutters and beads onto the cylinder: (x, y, z) -> ((R+z) sin(x/R), y, (R+z) cos(x/R) - R) with the plate refined to 0.3 mm in x; rotate cutters rather than bend them. Or remove the argument. Self-check: end stones' directions differ from vertical by x/R.
- **In #334:** . **Effort:** S

## CADLIB-21 (P2, bug, CONFIRMED) Bezel leaves the stone's culet sticking out below its own bottom

- **Where:** `engine/cad/heads.py:561`
- **Evidence:** Default height = lip + 0.6 pavilion: round 8 bezel ends at -2.07, culet at -3.45 (1.4 mm proud); oval 8x6 -1.55 vs -2.58. Both trees.
- **Effect:** Unless the caller lowers it, the culet touches finger or bench; the head has no gallery under it.
- **Fix:** height = lip + girdle + pavilion + 0.3 by default, tapered in 8-10 deg toward the bottom (a real collet), and report meta['culet_clear_mm']; plan passes a smaller height only when the band's pocket covers the culet. Self-check: bottom <= culet - 0.2 or meta flag set.
- **In #334:** . **Effort:** S

## CADLIB-22 (P2, bug, CONFIRMED) The sculpt guard passes loose bodies and any volume when the sketch is open

- **Where:** `engine/cad/sculpt.py:1360`
- **Evidence:** guards() on two separate boxes against an open reference: bodies 2, volume_vs_ref None, ok True. AI sketches are often open, so the volume check is normally skipped. Identical on main. plan adds the figure with no posts or joint to the band.
- **Effect:** A figure in pieces, or one that lost most of its volume, is accepted.
- **Fix:** ok also requires bodies == 1 (after dropping specks < 0.05 mm3) and, when the reference is open, a check of both bounding boxes within 3 % and surface distance p95 < 0.3 mm. In plan, require figure ^ band volume >= 2 mm3, else sink the figure 0.4 mm or raise PlanGap. Self-check: the two-box case fails.
- **In #334:** . **Effort:** S

## CADLIB-23 (P2, bug, CONFIRMED) Rope gauge and engraving depth are changed or broken silently

- **Where:** `engine/cad/ornaments.py:302`
- **Evidence:** sunflower: rope wire 1.6 with twist pitch 4.0 gives strand 0.8 at 5 x strand pitch, outside the module's own 3-4 x rule, so it reads as two loose wires. engrave(width 0.05, depth 0.9) cut 0.25 x 0.25 with no error; the values are only in meta.
- **Effect:** Wrong look with no warning.
- **Fix:** plan.build_rope: pitch = clip(twist_pitch, 3, 4) x strand and add a report line when changed. engrave: raise ValueError when depth > wall - 0.6 or width < 0.25 unless clamp=True, which plan passes and reports. Self-check: tests on both.
- **In #334:** . **Effort:** S

## CADLIB-24 (P2, bug, TRACED) Milgrain, side-stone heads and comfort fit are skipped quietly

- **Where:** `engine/cad/plan.py (#334):1541`
- **Evidence:** plan.build:1541 reports milgrain as 'not yet placed (cosmetic)' and carries on. Side stones read as a row (two pears, 0.22) are bead-set into the band (3 built, no own heads). The bore is always cut as a straight cylinder in plan.union, so an inside comfort curve cannot survive.
- **Effect:** Visible designer details lost.
- **Fix:** Milgrain: sweep ornaments.milgrain (fixed per CADLIB-19) along the band edge curves and bezel lip. Side stones >= 2 mm: own claw_head seated on the shoulder normal. Comfort: optional bore cutter = revolve with a 0.2 mm edge drop, finger ID measured at the middle. Self-check: bead count on the edge; three-stone has three heads; ID at centre exact.
- **In #334:** . **Effort:** M

## CADLIB-26 (P2, test, TRACED) Tests prove validity, not effect: no test asks whether a style or parameter changes the ring

- **Where:** `engine/cad/test_shanks.py:1`
- **Evidence:** From reading the tests (suite not run): the cuff test checks ID only, double claws one body only, milgrain closed only, head sizes start above the crash size; no intent test has three stones.
- **Effect:** Fake features stay green.
- **Fix:** Add engine/cad/test_vocabulary.py: for every shank style, head style, cut, claw count and gallery in grammar.yaml, build in a child process and assert: exit code 0; one body before debris removal; stones built == stones read; min section >= 0.7; geometry differs from plain or PlanGap. Split over CI shards (TOOLS-16).
- **In #334:** . **Effort:** M

## CADLIB-27 (P2, upgrade, TRACED) Halo and scroll work are single-tier and constant gauge

- **Where:** `engine/cad/heads.py:577`
- **Evidence:** halo_head builds one flat plate for all rows; ornament scroll wires have one diameter end to end; panels are flat; butterfly offsets are in absolute mm.
- **Effect:** Reads as CAD stock rather than hand work.
- **Fix:** halo_head: row r lowered by 0.35 x melee x r and tilted 12-18 deg out, plate edge scalloped (union of discs melee/2 + 0.25). Scrolls: taper wire d from 1.0 to 0.6 of gauge along arc length, ending in a ball 1.3 d; bend panels with the cylinder map of CADLIB-20; scale butterfly offsets by motif width. Self-check: two-row halo stone directions differ; wire section ratio end/start = 0.6 +/- 0.05.
- **In #334:** . **Effort:** M

## CADLIB-28 (P2, upgrade, TRACED) Build-time budget: heavy tracks will break the 30-minute limit and the 16 GB runner

- **Where:** `engine/cad/plan.py (#334):1666`
- **Evidence:** track checkpoints record TAKIM relief at 3-4 M faces with the gate running out of memory or about 1 h, and 011 at 3.6 M faces with castability near 13 GB. Here rg193 took 78 s and H1 with overrides 3 min 24 s including my rendering, on a loaded machine.
- **Effect:** Merging tracks J and M as they are makes complex rings miss the limit.
- **Fix:** plan.to_mesh: face budget 1.2 M; if over, simplify only smooth regions with Manifold.simplify(0.003) and keep seats/bores untouched; record seconds and faces per stage; overall deadline 25 min that turns into a named escalation. Boolean each head at its own tolerance (0.01) and relief at 0.03. Self-check: 011 and TAKIM under 1.5 M faces, gate RSS < 8 GB, whole job < 25 min on ubuntu-latest when runs are allowed again.
- **In #334:** . **Effort:** M

## KNOWDATA-04 (P2, upgrade, TRACED) Designer gallery wire 1.1 mm never built: the intent dict is turned into a bool and rails are a fixed 0.55

- **Where:** `pr334/engine/cad/plan.py:461`
- **Evidence:** cad/intent.py:893 sets gallery_rail={'wire':1.1,'above_finger':0.55} (pairs/ring021; grammar.yaml heads.head.prong_4); plan.py:461 passes gallery_rail=bool(...); heads.py:505 rail_d=max(0.55,0.53).
- **Effect:** Large-stone baskets look and are spindly next to designer files (frames 0.8-1.3).
- **Fix:** claw_head(rail_d=None): use params['gallery_rail']['wire'] scaled by stone, rail_d=clip(0.17*W,0.55,1.1). Self-check: 6.5 mm head rail section 1.0-1.2; 2 mm head 0.55.
- **In #334:** . **Effort:** S

## KNOWDATA-05 (P2, upgrade, TRACED) Claws have no waist although stone_policy and designer files use waisted prongs

- **Where:** `pr334/engine/cad/heads.py:328`
- **Evidence:** _claw_solid radii are a linear taper d_base->d_base*0.87; seats.RULES prong_waist_ratio .89 and stone_policy holder prong_style 'waisted' are not read by cad/heads. CONVENTIONS §3 (mid 0.51-0.55 on 0.55-0.62).
- **Effect:** Claws read as plain tapered pins; renders look less like bench work.
- **Fix:** In _claw_solid multiply radii by 1-(1-0.89)*sin(pi*s) over the post below the girdle, never under seats.RULES['prong_min_d']/2. Self-check: min section >=0.53 and mid/end ratio 0.89+-0.02.
- **In #334:** . **Effort:** S

## KNOWDATA-06 (P2, bug, CONFIRMED) Two pave bead size rules: stones built by seat_stones get 0.42 x stone, pave_band and seats 0.5 x stone, designers 0.60 on 1.2 mm

- **Where:** `pr334/engine/cad/plan.py:1361`
- **Evidence:** At 1.2 mm: plan.bead_d=0.504, seats.bead_diameter=0.60; bench yaml says 0.4 x stone. CONVENTIONS §3 measured 0.60 on about 1.2 mm stones.
- **Effect:** Same ring can carry two bead sizes; small beads are weak and easy to polish away.
- **Fix:** Delete plan.bead_d and use seats.bead_diameter (0.5 x d clipped 0.43-0.65); update bench engine_defaults beads.diameter to 0.5. Self-check: beads on 1.2 mm stones are 0.60+-0.01 in both paths.
- **In #334:** . **Effort:** S

## KNOWDATA-07 (P2, upgrade, TRACED) Shared-prong / eternity rows have no side windows under the stones

- **Where:** `pr334/engine/cad/heads.py:797`
- **Evidence:** pave_band and plan.seat_stones cut only radial light holes; no side opening exists (grep window in cad/heads.py, plan.py: none). CONVENTIONS / ADCAD-323: open windows under stones, solid prong blocks about 1.1 x stone.
- **Effect:** Eternity rows look like a solid strip from the side and weigh more than designer files.
- **Fix:** For row pave with band T>=1.6: cut one axial window per gap-centred stone, leave floor >=1.0 over the bore, rim >=0.5 under seats, blocks about 1.1 x stone wide. Self-check: axial ray passes under each stone; min wall >=0.5.
- **In #334:** . **Effort:** M

## KNOWDATA-09 (P2, upgrade, TRACED) Halo heads omit the two under-gallery frames that grammar.yaml requires as hidden construction

- **Where:** `pr334/engine/cad/plan.py:1475`
- **Evidence:** grammar.yaml heads.head.halo under_gallery {frames: 2, frame_t: 0.8-1.3}; grep under_gallery/frame_t in cad/heads.py and plan.py: none.
- **Effect:** Halo side view lacks the gallery a designer draws; the head is a thin floating disc.
- **Fix:** In the halo builder add two outline rails (t 0.95) at about 0.33 and 0.75 of the depth from girdle to base, joined to the posts. Self-check: side section shows 2 rails each >=0.8, halo connected as one body.
- **In #334:** . **Effort:** M

## KNOWDATA-10 (P2, upgrade, TRACED) Milgrain is always skipped on the full-CAD path although cad.ornaments.milgrain exists

- **Where:** `pr334/engine/cad/plan.py:1540`
- **Evidence:** plan.py:1540 reports 'not yet placed (cosmetic)'; intent.py:1397 also asks bead_d 0.3, below ornaments milgrain_model 0.4 (techniques.yaml default 0.5).
- **Effect:** A visible vintage detail in the photo is missing from render and file.
- **Fix:** Call O.milgrain on the top edge rings of the band/collet/halo with bead 0.5, pitch = bead, overlap 0.05, sunk 0.1; if bead<0.4 write 'hand milgrain' on the spec sheet. Self-check: one body; bead count about edge length/0.45.
- **In #334:** . **Effort:** S

## STONES-18 (P2, upgrade, TRACED) The CAD gate has no minimum metal between stones: girdles 0.01 mm apart pass

- **Where:** `engine/cad/quality.py:384`
- **Evidence:** stone_checks tests only body overlap > 0.001 mm3. plan.STONE_GAP_MM = 0.1 is enforced by clear_collisions only between loose stones of different parts, not inside a row or between head and band stones; packed clusters use a 0.06 gap (pitch_gap in the H2 intent).
- **Effect:** Two seats 0.02 mm apart leave a knife edge that does not fill in casting, and stones chip each other in setting.
- **Fix:** In the clash loop compute the outline distance of neighbouring girdles; fail under 0.05 mm for shared-claw clusters and 0.08 mm elsewhere, with position in rejects. Self-check: two 1.2 mm rounds at pitch 1.22 fail, 1.30 pass.
- **In #334:** . **Effort:** S

## STONES-19 (P2, bug, TRACED) Every band stone is drilled 3.0 mm deep whatever the band: no check of the light hole against the band's edge or bore side

- **Where:** `engine/cad/plan.py:1385`
- **Evidence:** seat_stones and _cluster (l.675) call H.seat_cutter(depth=3.0): the hole passes through any band up to 3 mm. A through azure is right on the bench, but its exit is on the finger side with no edge rule, and on a narrow or tapered arm the hole can break out of the side; only the general thickness check could notice.
- **Effect:** Side break-outs or sharp hole rims against the finger on narrow arms.
- **Fix:** Before the union, for each stone take the carrier's width at that angle (_carrier_at): require (w - hole_d)/2 >= 0.35 mm, else reduce hole_ratio to 0.30, else make it blind (culet + 0.1). Self-check: a 1.2 mm stone on a 1.5 mm arm keeps >= 0.35 mm wall each side.
- **In #334:** . **Effort:** M

## STONES-25 (P2, test, TRACED) The two proof-sheet defects have no regression test in the stone gate/plan tests

- **Where:** `engine/cad/test_quality.py:1`
- **Evidence:** H1's half-buried first shoulder stone: the sheet (analysis/track_h/proof/H1_proof.jpg, crop 3) is an older build (d39e4c7) where the first seat sits on the steep shoulder climb with its bead beside it; the sheet's own gate says stones 25-27 not retained. 754f7b5 (in the #334 head) slides the row past the climb and gives wide pitches their own beads; probes/st_h2.py H1 now reads 0.1-0.3 % and all retained (without the sketch fit, where no rise happens, so the risen case was not rebuilt here). H2: see STONES-03. I read test_quality.py's names only, not in full; test_intent.py covers cluster packing, not the eye nesting.
- **Effect:** Either defect can return unseen; the committed proof sheets still show the old failures.
- **Fix:** Add to cad/test_plan or test_quality: (1) a risen flared shank with a 7-stone row: every stone < 2 % in metal and retained; (2) an eye bypass with an 8-stone cluster at turns 0/30/60/90. Re-render the H1/H2 proof sheets from the current head.
- **In #334:** . **Effort:** S

## NOTESB-08 (P3, upgrade, TRACED) Open items (SCULPT_CAD): the plan never passes relief zones to the sculpt step, and the fit has no thickness floor

- **Where:** `engine/cad/intent.py:757`
- **Evidence:** engine/cad/sculpt.py docstring l.20-26 says relief (scales/strands) comes from the plan (cad.intent); grep for 'relief' in cad/intent.py and fit.py (main and #334) finds nothing, so sculpt_mesh gets the default 'none' (l.1397). analysis/SCULPT_CAD.md:147 'Next: a per-vertex inward limit or thickness floor' is absent (dragon p1 wall 0.165->0.106 mm).
- **Effect:** Figurative rings come out smooth (scales, fur, hair lost) and thin sheets get thinner: design-match and castability misses.
- **Fix:** cad/intent: when the reading lists scales/fur/feather techniques on a figurative head, add params relief=[{kind,pitch,depth}] to the sculpt component; in sculpt.fit_cage clamp inward displacement to (local thickness - 0.6)/2. Self-check: a scales fixture plan carries a relief zone; dragon p1 thickness after sculpt >= input p1.
- **In #334:** . **Effort:** L
