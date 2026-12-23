# Package A: Final check on the delivered files, castability

36 items: 5 P0, 10 P1, 12 P2, 9 P3

## CAD334-01 (P0, bug, CONFIRMED) The delivered STL is changed after the quality gate: seal_pinches adds or cuts metal that nothing grades (H2 lumps at the bottom of the band)

- **Where:** `engine/export.py:826`
- **Evidence:** deliver() calls seal_pinches after quality and castability. Ran it on my builds of H2. Tree 7c48e9c (the sheet's engine): 5 pinch edges at the band's strand-overlap seam, 8 rods+balls, ADDED 0.308 mm3 at theta 196 deg reaching r 10.07 where the band ends at 9.69, REMOVED 0.018 mm3 from the bore at 128 deg. That is where the sheet shows the lumps. #334 HEAD on H2: 2 pinch edges, 3 rods/balls, a 0.103 mm3 ball about 0.8 mm across beside the eye; on a live-fit intent it cut a 0.6 x 0.6 x 1.0 mm gouge in the bore. The far-side-stones idea is refuted: all 8 stones sit at z 9.87-10.07. The function is also on main.
- **Effect:** A ring graded clean leaves with a visible lump or a gouge inside the finger hole; the gate verdict is about a different mesh.
- **Fix:** Merge #386 (clean_for_stl needed 0 rods on both meshes and moved no vertex). Then cap the size of any seal ball and re-run the quality gate, or a graded-vs-delivered distance check (max 0.02 mm), on the STL read back from disk.
- **In #334:** ; #386. **Effort:** S

## GEOM-01 (P0, bug, CONFIRMED) The solid-shank floor looks only at +/-30 deg of the bottom and takes the median: a band 0.30 mm thick over one side PASSES castability with no warning

- **Where:** `engine/castability.py:785`
- **Evidence:** a reader probe, synthetic 1.6 mm US 7 band, 3 mm wide, analyse(kind=ring, solid=solid_of). 0.30 mm over about 60 deg of one side: verdict pass, thickness pass, reasons [], shank 1.612. 0.30 mm notch 14 deg wide AT the bottom: pass, shank 1.611 (median hides it). 0.22 mm side: warn. 0.16 mm side over 15.6 mm2: only warn, "within the proven range of EE1 0.132". A uniform 0.5 mm band does FAIL, so the floor itself works. Root cause: zone = \|dth\|<=30 deg and np.median(T[inner]) (L785-801); elsewhere the band gets the 0.18/0.25 plate floors, and a cut across one side of a closed loop is a "web", never a "bridge", because the other side still connects it. PR #334 run on the 0.30 cases: same pass/pass.
- **Effect:** The castability gate (verify, castfix, lighten, texture and finish guards, and cad/quality.gauge_check) calls a ring castable whose band will not fill, or will bend or snap when worn. CONVENTIONS sec. 4: shank >= 1.0.
- **Fix:** Grade local thickness per 5 deg bin round the whole band outside the head sector (min over bins of a low percentile), not one median at the bottom. Floors: 1.0 warn / 0.8 fail at the bottom, a calibrated lower floor at the shoulders (bar_ring designer waist is 0.84), openwork rails exempt. Re-run on the 47 designer files before setting the shoulder floor.
- **In #334:** . **Effort:** M

## JUDGE-02 (P0, workflow, CONFIRMED) design_match replays a judgment by design id; it never checks that the judged mesh is the delivered mesh

- **Where:** `engine/verify.py:175`
- **Evidence:** Ran RecordedVisionProvider for all 49 gate designs with blank 64x64 images: verdicts came back unchanged, 32 MATCH whatever was built, 17 never MATCH. judgment_key uses only the design id plus rebuilt region names; it is identical in pr334/385/386, and a CAD build (--cad) adds no region, so it replays the judgment of the Tripo mesh. The gate text admits "recorded = the Tripo form"; the unreported root causes are the CAD replay and the ceiling: 13 of the 17 have no alternative MATCH key, so a recorded run cannot exceed 36/49. pr385 scoreboard runs with no judge and lists design_match pending, which avoids it there; pr386 compare.py keys answers by build digest, but only for its own compare loop.
- **Effect:** A wrong shape passes design_match on 32 designs, and 13 correct shapes can never pass. The recorded gate number measures neither.
- **Fix:** Store a digest of the judged renders/mesh with each judgment (reuse compare.build_digest); on mismatch raise Unverifiable. Do not count recorded design_match on any CAD path.
- **In #334:** . **Effort:** M

## ORCH-01 (P0, bug, CONFIRMED) stone_seats passes when stones have no seat: it compares the policy with itself and never reads `seat` or counts seats

- **Where:** `engine/verify.py:349`
- **Evidence:** orch9.py: test_job.py's own full job (real step_seats) then V.verify(stone_seats): 13 stones read, 1 gem placed, accent row x12 seat=None -> 'pass 2 stone rows valid for cz'. orch2.py: rows 'placed only (seats not cut)', 'listed only (no halo ring...)', 60 pave and 2 side ovals with no seat -> all pass. Cause: job.step_seats:1034 fills setting/cast_in_place from stone_policy.construction_rules; verify:377-387 recomputes the same function. step_seats:1041 `continue`s for every group that is not the single centre (only detected pave fields and a halo are handled later).
- **Effect:** Side stones and undetected pave are priced and listed on the spec sheet, but the STL has no seat for them. Only design_match's pave veto (>=6 pave/channel/flush stones read) and the vision score can stop it; prong side stones have no geometric check at all.
- **Fix:** Fail a row whose `seat` is missing or starts with 'placed only'/'listed only'; require gems placed == stones read (within the PLAN tolerance); measure each seat on the delivered STL at its stone_placements position.
- **In #334:** ; #385 only for construction == 'full_cad' (cad_stone_seats); the mesh path is unchanged. **Effort:** M

## ORCH-03 (P0, bug, CONFIRMED) A loose body floating off the ring passes watertight, ring_id and castability

- **Where:** `engine/verify.py:434` (also reported as GEOM-03)
- **Evidence:** orch2.py: US 7 ring + 3 mm cube 13 mm away -> watertight pass ('2 bodies'), ring_id pass. orch4.py: castability of the same mesh = warn (feeders only; print/clearance/weight pass). job.attach_parts leaves parts it cannot reach and says castability will catch them; castability only flags islands < 0.3 mm3.
- **Effect:** The factory gets an STL with a detached lump. Only the vision judge could notice it.
- **Fix:** Fail when bodies != expected_bodies (1 for a ring, 2 for an earring pair, links for a line bracelet).
- **In #334:** ; #386 (but see ORCH-04). **Effort:** S

## CAD334-15 (P1, bug, TRACED) On #334 alone every CAD ring with stones fails verify

- **Where:** `engine/verify.py:501`
- **Evidence:** stone_seats reads the mesh path seats step, which the CAD path does not write.
- **Effect:** #334 cannot deliver a CAD ring by itself.
- **Fix:** Merge #385 with it.
- **In #334:** ; #385. **Effort:** S

## GEOM-02 (P1, bug, CONFIRMED) A mesh with one tiny open hole is "repaired" into 0.4 mm3 of shell dust and reported verdict pass, watertight

- **Where:** `engine/repair.py:481`
- **Evidence:** a reader probe: closed 619.5 mm3 ring, faces within 0.3 mm of one point removed (8 boundary edges of 101,800 faces). job.step_repair -> verdict "pass", volume_mm3 0.396, 491 bodies. shank.find_finger_hole then still reads 17.244 mm on the dust, so the job goes on. Holes r 0.6, 1.2, 2.5 give the same; a 2145 mm3 sphere gives 0.04 mm3. Cause: voxel_or_manifold_remesh closes gaps of about 1 voxel (0.04 mm), binary_fill_holes leaks through anything bigger, and repair() has no volume, body-count or shape guard. castability on the same open mesh caps the hole and reads 619.45 mm3.
- **Effect:** A Tripo or reused GLB with one open hole loses its metal silently; verify stops it only at the end (weight, match) after credits and render time. The CAD path measures its sketch through the same step (pr334 step_cad_reference). How often raw Tripo has true open holes was not measured: the recorded voxel-remesh runs kept their volume.
- **Fix:** Cap boundary loops first (castability._cap_holes already does it), then remesh; raise when the result is under, say, 70 % of the capped or winding-number volume, or its largest body is not most of the metal.
- **In #334:** . **Effort:** S

## GEOM-05 (P1, bug, CONFIRMED) A thin flat top plate is taken for the photo floor and cut off the ring

- **Where:** `engine/repair.py:141`
- **Evidence:** a reader probe: band + neck + 14x14x0.5 top plate, repair(mesh) with the job default floor=True: 646.3 -> 546.6 mm3, zmax 11.9 -> 11.33, trimmed True (15 %). Also 10x8x0.5 (7 %), 14x14x0.6 (18 %), 10x8x0.6 (8 %). Plates of 0.8 and 1.2 are kept (slab = 3 % of the longest side, 0.66 mm on this ring). Limits: covers >= 5 % of the bbox face, <= 40 % of the volume removed.
- **Effect:** A coin, disc, name-plate or flat flower top disappears; repair still says pass.
- **Fix:** Require a floor to reach past the piece outline or cover most of the bbox face, never trim the head side of a found finger hole, and make the step warn with the volume removed.
- **In #334:** . **Effort:** M

## GEOM-18 (P1, upgrade, TRACED) No polishing/finishing allowance anywhere, and the spec sheet does not say so

- **Where:** `engine/export.py:54`
- **Evidence:** Shrink: STL is true size, scale 1.000, stated on the sheet; an on-request factor scales the cast files only and is not stacked. Finishing: no engine code reads it. The repo's own knowledge has it: karat_min_dimensions.csv allow.finish.stuller and factory_file_requirements.csv ffr.stuller.metal_removal, "production can remove up to 0.2 mm" (confidence M). Floors go down to 0.18-0.25 mm.
- **Effect:** A 0.25 mm wire or shallow engraving can polish away, and a polished bore opens the finger size past the +/-0.05 mm the gate promises, with no note to the factory.
- **Fix:** Now: one spec-sheet line, "Dimensions are as cast; no polishing allowance; ring ID is before bore polish". Next: a per-factory allowance (default 0) for bore and shank, set by the founder after casting feedback, since CONVENTIONS says not to thicken past designer floors.
- **In #334:** . **Effort:** S

## GEOM-19 (P1, upgrade, TRACED) One final gate on the read-back STL: whole-band thickness, expected body count, no sealed void, finger ID, weight by alloy

- **Where:** `engine/verify.py:265` (also reported as ORCH-33, TESTS-06, TESTS-07)
- **Evidence:** GEOM-01, 03, 06, 08 and 13 are each a check on a different artifact or only part of the ring. #386 already reads the STL back for topology and is the natural place.
- **Effect:** Closes the ways an uncastable ring can pass today, on both the CAD and the mesh path.
- **Fix:** Extend stl_topology with positive bodies / cavities, take the expected count from the builder, and run the fixed shank check on that mesh. #334/#385/#386 do not contain #379: keep main's castability.py and lighten.py in the merge.
- **In #334:** . **Effort:** M

## ORCH-04 (P1, bug, CONFIRMED) PR #386: STL_INTEGRITY bodies == 1 would fail every earring pair

- **Where:** `engine/export.py:499` (also reported as GEOM-04)
- **Evidence:** orch7.py on pr386: earring.make_earring(...).left + .right -> stl_topology bodies 2 -> stl_ok lists '2 bodies'. nonring.build exports exactly e.left + e.right; no exemption by category in stl_ok, check_watertight or deliver. (The probe's extra non-manifold edges are on the raw mesh, before clean_for_stl, and are not claimed here.)
- **Effect:** Once #386 merges, every earring order escalates forever.
- **Fix:** Pass the expected body count from the category into stl_ok.
- **In #334:** ; not fixed; introduced by #386. **Effort:** S

## ORCH-05 (P1, bug, CONFIRMED) Missing inlay or coloured stones do not stop delivery: inlays 'fail' is ignored and 'skip' is recorded as 'pass'

- **Where:** `engine/verify.py:501`
- **Evidence:** orch2.py with every other check mocked green: inlays verdict fail -> verify passed True; skip with missing=[green stone] -> job._verdict_of records 'pass', verify passed True. verify.inlay_stone_rows returns [] unless the verdict is pass, and nothing reads report['missing'].
- **Effect:** A panther without its emerald eyes, or a design without its enamel, is deliverable unless the vision judge objects.
- **Fix:** Fail stone_seats when inlays is fail/skip or `missing` is not empty; make _verdict_of treat an unknown verdict as warn.
- **In #334:** . **Effort:** S

## ORCH-06 (P1, bug, CONFIRMED) render_quality passes on a partial render set, and after a failed render step

- **Where:** `engine/verify.py:158`
- **Evidence:** orch2.py: 6 renders listed, 1 on disk -> 'pass, 1 renders at catalogue quality'. Render step status 'failed', output.renders=[], one leftover png -> glob finds it and the whole verify passes (render grading mocked as catalogue). 'render' is not in undeliverable_steps.
- **Effect:** The customer can be shown fewer or half-finished images; a Blender crash after view 1 is not seen as a failure.
- **Fix:** Fail if any listed render is missing, if the render step failed, or if the view count is under the preset's; drop the glob fallback.
- **In #334:** . **Effort:** S

## RENDER-05 (P1, workflow, TRACED) The verdict and delivery wait for sixteen 4000 px renders, though the design judge needs at most 6 images

- **Where:** `engine/verify.py:202`
- **Evidence:** retry._verify_then_render (retry.py:476) runs the non-render checks, then render_deferred (2 options x 8 views at 'final'), then verifies again; check_design_match sends only renders[:6] of with_stones. Local 1024 px preview data: 770 s for 9 views and 1,032 s for 10 (analysis/render_step/seat_match_348/results.json), i.e. 86-103 s per view on CPU.
- **Effect:** A design whose STL passes in 17 min of geometry has no verdict for another 4.6 h.
- **Fix:** Split into two stages: 4 preview views (hero, front, top, plus one from below) for design_match and a basic image check, about 6-7 min; then mark the STL verified. Run the catalogue renders afterwards in a separate job and gate only the images on render_quality.
- **In #334:** . **Effort:** M

## SURFACE-15 (P1, bug, CONFIRMED) The finish mirrors stone seats: "protected" CAD is not protected in the symmetry step

- **Where:** `engine/finish.py:1007`
- **Evidence:** surf9.py: ring with a 6.0 mm seat off the plane by d; finish.exact_mirror(mesh,"mirror",True) applied for all d. Seat width after: d=0.05 6.10, d=0.10 6.20, d=0.20 6.40, d=0.30 6.60. apply() never passes `frozen`/protect to exact_mirror, although job.step_finish says a seat "stays exactly where it was cut". step_finish does not move the gem list either.
- **Effect:** Loose (or, when the other half is kept, too narrow) seats, and pave seats that no longer match the gems in the 3DM. Only for mirror designs on the mesh path whose stones are not exactly on the plane.
- **Fix:** finish.apply: skip exact_mirror when protect marks any face (symmetry already ran before the seats in job.py), or mirror first and then re-cut the seats. SELF-CHECK: the surf9 ring with protect set: seat bounds before == after within 0.005.
- **In #334:** . **Effort:** S

## CADLIB-25 (P2, bug, TRACED) Mesh finish: symmetry failure throws away all polish; a perfectly smooth half is treated as the worst

- **Where:** `engine/finish.py:820`
- **Evidence:** exact_mirror runs again at every rung of the ladder (line 1007), so if mirroring breaks castability every rung fails and the untouched mesh is returned. Line 820: `noise_um or np.inf` turns 0.0 into infinity. The step runs only on the mesh path; the CAD path never calls it.
- **Effect:** Needless warn results on the old path; dead code once delivery is CAD-only.
- **Fix:** If a rung fails with symmetry applied, retry that rung without it before going down. Use `n if n is not None else inf`. After CAD-only lands, delete step_finish, finish.py, finish_surface.py from the job path. Self-check: a fake mirror that always fails still yields polished output.
- **In #334:** . **Effort:** S

## DOCS-04 (P2, bug, CONFIRMED) Carat weights of fancy cuts on the spec sheet are far from the repo's own mm/carat chart

- **Where:** `engine/export.py:432`
- **Evidence:** stone_table ct_each: round 6.5=1.046 (ok); marquise 10x5=0.82; princess 5.5=0.885 (knowledge/expert/gems_settings/cuts_mm_carat.csv lists 1.00 ct at 5.5); emerald 7x5=0.783. carat() uses the gem-mesh volume from CUTS (export.py:60).
- **Effect:** Factory and customer are told the wrong carat totals, about 10-20% low on several shapes.
- **Fix:** carat(): use a per-shape trade estimate (L×W×depth×shape factor) calibrated row by row against cuts_mm_carat.csv; assert every chart row within ±7%. Keep mesh volume only for geometry.
- **In #334:** . **Effort:** S

## GEOM-06 (P2, bug, CONFIRMED) Any sealed cavity that is convex, flat and 0.8-12 mm wide is taken for a "stone placeholder": trapped resin passes and the void is weighed as gold

- **Where:** `engine/castability.py:346`
- **Evidence:** p1.py/p2.py/p3.py: 10x10x4 block with a sealed 3x1 disc void: print pass, n_sealed_cavities 0, volume 400.0 (true 392.95). An 8x2.5 disc void (125 mm3): not failed, volume 400.0 vs true 274.7. A 2 mm sphere void correctly FAILs. Same with and without solid=. The report lists it only under inverted_placeholders_removed; the exported STL keeps the void.
- **Effect:** castability misses a trapped-resin pocket and its own weight can be far over. The rule was made for one training file (03.stl).
- **Fix:** Apply the placeholder rule only to imported designer files (a flag); on engine meshes a negative body is a sealed cavity and FAILs. #386 catches it at delivery only.
- **In #334:** ; #386 (delivery gate only; castability itself unchanged). **Effort:** S

## GEOM-07 (P2, bug, CONFIRMED) #379 regression: a valid Manifold is assumed to be a union, but manifold3d accepts overlapping shells, so volume and thickness are wrong on them

- **Where:** `engine/castability.py:303`
- **Evidence:** p2.py: two 6x6x3 boxes overlapping by half, concatenated: job.solid_ok True, Manifold.volume 216; analyse(tris) 162.0 mm3, 1 body; analyse(solid=...) 216.0 mm3, 2 bodies and 18 instead of 4 feeder masses. Docstring: "It is the union with its cavities already cut". export.metal_report also gives 216 (3.35 g) while weight.volume_mm3 gives 162. repair() does union them, and I found no job step that hands over overlapping shells, so reach in production is not shown.
- **Effect:** If any step concatenates instead of unioning, spec-sheet grams and castability are wrong together and nothing says so.
- **Fix:** In prepare_solid and metal_report, when decompose() gives more than one positive body, batch_boolean them first (cheap; one body stays as fast as now).
- **In #334:** . **Effort:** S

## GEOM-09 (P2, bug, CONFIRMED) Carats of CZ and coloured stones are computed with the density of diamond

- **Where:** `engine/export.py:432`
- **Evidence:** p7.py: carat of a 6.5 mm round is 1.046 for diamond, cz, moissanite, ruby, sapphire and emerald alike; with density 5.7 a CZ is 1.694. carat() reads extra["density"], which only the onyx inlay row sets. CZ is the default stone; the sheet footnote mentions cut proportions, not density.
- **Effect:** The spec sheet and 3DM carat_est are wrong for every non-diamond order.
- **Fix:** Density table by material in export, or label the column "diamond-equivalent ct".
- **In #334:** . **Effort:** S

## GEOM-13 (P2, workflow, TRACED) castability is judged before the export repairs, not on the delivered STL

- **Where:** `engine/verify.py:265`
- **Evidence:** check_castability uses the job step report unless rerun_castability=True (default False). export.deliver then runs seal_pinches (rods/balls from 0.12 mm radius, or metal cut away on the bore wall), in #386 clean_for_stl, and never re-grades. The module docstring allows either source.
- **Effect:** Metal added or cut at export is never checked for walls, seats or prongs.
- **Fix:** When deliver reports pinch_rods > 0, re-run castability on the read-back STL, or move the cleaning before the castability step.
- **In #334:** . **Effort:** S

## JUDGE-19 (P2, workflow, TRACED) The weight check accepts almost any weight

- **Where:** `engine/weight.py:292`
- **Evidence:** check_band is the full leave-one-out range of 22 rings (about 0.42x to 3.42x of the prediction), then verify adds slack; pendants and bracelets rest on 4, 2 and 1 pieces (about 0.16x to 6.3x). test_check_range_holds_every_designer_ring tests the same rings that set the range.
- **Effect:** A band twice as heavy as intended passes "weight".
- **Fix:** Compare the delivered volume with the CAD intent's expected volume (tolerance about 10-15%) and keep the photo band for the quote only.
- **In #334:** . **Effort:** M

## NOTESA-06 (P2, test, TRACED) Seat shape and seat count below the pave floor are never measured on one-piece rings

- **Where:** `engine/verify.py:210`
- **Evidence:** analysis/JUDGE_RUBRIC_V2.md: seat shape cannot be judged from the point-splat previews and a seat-level geometry check should carry it; JUDGE_COMPLEX.md keeps compare_seats for laid-flat pieces only. verify.py:210-219 runs compare_seats only when vj.parts, else only the pave count floor when >= PAVE_SEAT_MIN_READ pave stones were read; judge.py:1438-1440 ignores seats on non multi-part. check_stone_seats compares holder/cast_in_place policy, not the cut's footprint in the metal.
- **Effect:** A ring read with a few side stones, or with a princess/pear centre, can deliver round or missing seats and pass design_match on the vision replay.
- **Fix:** In verify.check_stone_seats, for each row with a cut seat re-measure on v.mesh at the seat frames from the seats report (ray/section of the pocket outline): require the pocket to exist at every reported position and its aspect to be within 0.15 of the cut's L/W. Self-check: a ring with a deliberately filled side seat and one with a round seat under a princess row both FAIL.
- **In #334:** . **Effort:** M

## NOTESB-06 (P2, bug, TRACED) Engine-made hollow cavities get 0.8 mm vents although the casting knowledge base decided >= 2.0 mm x 2

- **Where:** `engine/lighten.py:101`
- **Evidence:** knowledge/expert/metals_casting/README.md:237: 'For cavities the engine creates, use vents >= 2.0 mm x 2. 0.8 was our number, not a designer measurement'; :236 sealed hollow needs >=0.7 wall and 2 x >=2 mm holes; casting_rules cast.hollow.escape (M). lighten.RULES vent_d 0.8 used by hollow_vented (l.724-726), a default strategy for link/chain pieces and the second choice for pendants/earrings (l.770-777). Same in #334/385/386. CONVENTIONS §4 says >=0.8, so the two documents conflict and the newer decision was not applied.
- **Effect:** Investment/resin may not clear the cavity: trapped investment or voids in the cast, or bureau rejection.
- **Fix:** lighten.RULES['vent_d']=2.0; in _strategy for hollow_vented, if a vent of 2.0 cannot be drilled on the concealed side (local width < vent_d+2*wall) leave that cavity solid or use open_back. Measure 91.stl/20.stl vents first as the README asks. Self-check: every hollow_vented result has params vent_d>=2.0 and castability reports no sealed cavity.
- **In #334:** . **Effort:** S

## ORCH-27 (P2, bug, TRACED) The castability check grades the job's in-memory report, not the delivered STL

- **Where:** `engine/verify.py:273`
- **Evidence:** check_castability uses step_report('castability') whenever it exists; step_export can still change the mesh afterwards (export.seal_pinches). Weight and the silhouette judge also use the pre-export mesh.
- **Effect:** Any change made at export is delivered without a castability check.
- **Fix:** Re-run castability on the read-back STL when its hash or volume differs from the graded mesh.
- **In #334:** . **Effort:** M

## ORCH-28 (P2, bug, TRACED) A recorded design judgment is replayed for a different mesh

- **Where:** `engine/verify.py:189`
- **Evidence:** judgment_key varies only with regions and fine_detail; a new seed, autofix, recipe, parts split or reprocessed photo falls back to the base key.
- **Effect:** Development and regression only: an attempt can pass or fail design_match on another model's score, so the measured gate rate is unreliable.
- **Fix:** Key recordings by a digest of the renders or mesh; an unknown digest is 'could not verify'.
- **In #334:** . **Effort:** M

## RENDER-15 (P2, bug, TRACED) verify trusts the stored verdict of matrix renders and never opens the image

- **Where:** `engine/verify.py:482`
- **Evidence:** check_render_quality takes row['verdict'] from renders/*/render_report.json for studio 'matrix'; the PNG is not read. test_render_step.py passes with flat 96 px gold cards.
- **Effect:** A damaged, replaced or truncated PNG passes the last check.
- **Fix:** Recompute resolution and look metrics from the file, or at least store and compare a SHA-256.
- **In #334:** . **Effort:** S

## GEOM-14 (P3, bug, CONFIRMED) #368/#376 fix: stable to seed noise near the area limit in my probe, but a web at the 0.112 mm floor still flips WARN/FAIL with rotation

- **Where:** `engine/castability.py:689`
- **Evidence:** p7.py: same 0.105 mm web, 5 orientations. Area 1.96-1.98 mm2 (just under the 2.0 cut): warn 5/5. Area 2.41: warn, fail, warn, fail, warn, measured 0.111-0.113 mm against the 0.1122 fail limit. Only features within about 2 % of the floor are affected.
- **Effect:** A retry or a different pose can change the gate result on a borderline web.
- **Fix:** Report the margin and treat +/-0.005 mm round the floor as WARN with a note (karat.py already uses TOL_MM 0.005).
- **In #334:** . **Effort:** S

## GEOM-15 (P3, bug, TRACED) castfix answers verdict "pass" when castability FAILs on something it cannot repair, and skips the flow/thickness repair if print fails too

- **Where:** `engine/castfix.py:160`
- **Evidence:** fix(): "if not fails <= REPAIRABLE: ... verdict=pass, not repairable by added metal". The next step (castability) still fails the job, so nothing bad ships from this line.
- **Effect:** A misleading step report, and a repairable shank left thin on a mixed failure.
- **Fix:** Return verdict "fail" there, and repair the repairable subset.
- **In #334:** . **Effort:** S

## GEOM-16 (P3, bug, CONFIRMED) The shank check is silently skipped when the finger axis is not a world axis

- **Where:** `engine/castability.py:703`
- **Evidence:** p1.py: 0.5 mm band aligned: fail "solid shank 0.515". Same band tilted 25 deg: pass, no reason. Jobs canonicalise first, so this touches direct CLI/library use only.
- **Effect:** A FAIL becomes a PASS on an uploaded, tilted ring.
- **Fix:** For kind="ring" with no frame found, add a warning, or use shank.find_finger_hole for the axis.
- **In #334:** . **Effort:** S

## GEOM-17 (P3, bug, TRACED) castability keeps its own density table

- **Where:** `engine/castability.py:31`
- **Evidence:** DENSITY has no 21k and no rose, 18k white 14.7 (YAML Pd 16.0, Ni 14.64), 14k 13.1 (YAML 13.07). export and weight read the YAML.
- **Effect:** check_weight grams in the report differ from the spec sheet.
- **Fix:** Use weight.densities().
- **In #334:** . **Effort:** S

## JUDGE-23 (P3, bug, CONFIRMED) A sealed hollow is weighed as solid gold

- **Where:** `engine/weight.py:78`
- **Evidence:** 10 mm cube with an 8 mm sealed void: true volume 488 mm3, volume_mm3 returns 1000. I did not find a pipeline step that makes a fully sealed void, so reach is unproven.
- **Effect:** Hollow piece quoted at about twice its gold.
- **Fix:** Subtract inward-facing shells instead of unioning them.
- **In #334:** . **Effort:** S

## NOTESA-07 (P3, bug, CONFIRMED) The 21k-to-EU/UK/India hallmark warning can never fire: nothing sets meta['destination']

- **Where:** `engine/export.py:175`
- **Evidence:** grep -rniE 'destination\|country' web engine/engine_defaults.yaml engine/job.py engine/retry.py: no hit; web/ENGINE_CONTRACT.md has no such order field. export.py:172-175 is the only reader. analysis/EXPORT_FORMAT.md:122 documents the warning as working.
- **Effect:** An EU/UK/India customer can order 21k (875, not a legal grade there) and the spec sheet is silent.
- **Fix:** Add destination (ISO country) to the order in web/ENGINE_CONTRACT.md and the web order form, pass it through job.run_job into meta['destination']; or, until then, print the 875 warning on every 21k sheet. Self-check: run_job(karat=21, destination='GB') spec sheet text contains 'WARNING'.
- **In #334:** . **Effort:** S

## NOTESA-10 (P3, bug, TRACED) Notes and comments still quote feeder limit 21.85 and 'dragon 19'; the limit is 16 and dragon measures 13

- **Where:** `engine/castfix.py:16`
- **Evidence:** castability_proven.json flow.hot_feeders value 13; castability.py:66 MAX_FEEDERS=16, proven_max returns max(16, 13*(1+margin)) = 16. Stale: castfix.py:16-17, complex_seats.py:584, engine/test_field_report.py:67, analysis/COMPLEX_SEATS.md, FIELD_REPORTS.md, OPEN_SHANKS.md (CB09 '24 feeders, more than dragon 19'). Verdicts in those notes (CB02 at 21 'at the edge', CB09) are now stricter than recorded.
- **Effect:** Engineers read pieces as near passing when they are far over the limit.
- **Fix:** Update the comments to 'limit castability.MAX_FEEDERS (16)'; add one dated line at the top of the three notes that feeder numbers predate the re-baseline; rerun the CB02 ladder against 16.
- **In #334:** . **Effort:** S

## NOTESA-11 (P3, upgrade, CONFIRMED) Two-bore (two-finger) rings: resize_two_bore exists but no job path calls it

- **Where:** `engine/shank.py:1551`
- **Evidence:** grep resize_two_bore/two_bore_scale outside shank.py and tests: no caller. analysis/OPEN_SHANKS.md records it as synthetic only and not routed; the reading has no two-finger type and the order takes one ring size.
- **Effect:** A two-finger design is sized as a one-bore ring: the second bore keeps the AI's scale.
- **Fix:** Either reject such readings at the photo gate with a message, or add piece.two_finger to the reading, a second ring size to the order and route step_shank to resize_two_bore.
- **In #334:** . **Effort:** M

## WEB-29 (P3, bug, CONFIRMED) UK sizes differ between web and engine

- **Where:** `engine/shank.py:41`
- **Evidence:** UK N: engine 17.20 mm (37.8 + 1.25 i), web 17.11 (37.5 + 1.25 i, the value sizing_findings/README.md picks). The web sends millimetres, so orders use 37.5; only direct uk= calls differ.
- **Effect:** 0.1 mm between tools and orders.
- **Fix:** Use one constant.
- **In #334:** . **Effort:** S
