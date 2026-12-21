# Package F: Renderer and render check

19 items: 2 P0, 10 P1, 6 P2, 1 P3

## RENDER-01 (P0, bug, CONFIRMED) Pendant/earring low_hero view is an EMPTY frame (camera under the sweep), and for white gold the gate calls it catalogue and ships it

- **Where:** `engine/render.py:281`
- **Evidence:** low_hero is (20,-12): elevation below 0 puts the camera under the seamless sweep, whose floor is at z=0 (cyc_matrix, line 890). Blender 5.1.2, white-gold pendant, preset preview at 256 px: low_hero.png is blank paper, verdict 'catalogue', failures []. render_job at 128 px/4 samples, metal=white, kind=pendant: gate catalogue 7/7, blank low_hero returned as render_06.png. The same blank frame is visible in analysis/render_step/seat_match_348/five7_with_stones.jpg (three_quarter_left_low, elevation -10, yellow: rejected). scripts and outputs in a reader probe, b3.py.
- **Effect:** White-gold pendants and earrings: an empty image is offered on the approval page. Yellow/rose: that view can never pass, so 1 of 7 (and 1 of 3 re-shoots) is always wasted and only 6 good views remain against a minimum of 6.
- **Fix:** Hide the sweep floor from camera rays below the table or use elevation >= 2 for matrix; add to matrix_verdict a check that the piece is really in the image (render's own object/metal mask pass vs the projected silhouette, IoU >= 0.95).
- **In #334:** . **Effort:** S

## RENDER-02 (P0, bug, CONFIRMED) The default render gate passes black, wrong-colour, flat and noisy renders: only fill_side, bg_level and a saturation floor block

- **Where:** `engine/render_judge.py:517`
- **Evidence:** look_metrics + matrix_check on the real 4000 px H1 metal-only render (resized to 1600 px, colour-based mask): 85 % of the piece painted pure black -> PASS (saturation is read from the pixels that are left, sat > 0.18, so black pixels drop out); hue turned to red 2.6 deg, green 110 deg, blue 216 deg for a yellow order -> PASS; yellow render for a white order -> PASS with no hue advisory; yellow for a rose order -> PASS; flat single colour -> PASS; Gaussian noise sd 0.15 -> PASS; for white gold a fully black piece and a missing piece -> PASS. Only blank/fully black for yellow fails. fill_side and piece_px come from the mesh projection, not the image. scripts and outputs in a reader probe
- **Effect:** render_quality PASS does not mean the image is good; a wrong-metal or black-faced render reaches the customer.
- **Fix:** Count dark_share over the whole piece mask (not only saturated pixels); make hue, dark_share, noise and contrast blocking; for white require metal saturation < 0.12; keep these corruptions as tests of the gate.
- **In #334:** . **Effort:** M

## JUDGE-09 (P1, workflow, TRACED) Customer jobs and gate parts A/B never run the calibrated render vision judge

- **Where:** `engine/render.py:1062`
- **Evidence:** JOB_RENDER_VISION is set in no workflow (only part C, tools/launch_gate_judge.py, calls the API render judge); launch-gate --vision anthropic only switches design_match; verify.check_render_quality uses metrics only. The recorded calibration rows show what the metrics alone let through: 3/4 black-face renders and 3/4 floating-gem renders (floating gems are also caught when masks exist).
- **Effect:** Renders with black faces can reach the customer and count as gate passes.
- **Fix:** Set JOB_RENDER_VISION=anthropic in engine.yml and launch-gate.yml for live runs, and make verify fail when the render report has no vision verdict.
- **In #334:** . **Effort:** S

## RENDER-03 (P1, bug, CONFIRMED) Floating stones pass: the containment check fills the finger hole and only looks at the projection

- **Where:** `engine/render_judge.py:91`
- **Evidence:** gem_containment uses binary_fill_holes(metal), so the bore counts as metal. A 1.5 mm stone placed in mid-air in the centre of the ring: 1.0 in all 8 views; in a Blender run a stone visibly hanging in the bore (out/t512/sheet.jpg, front) got 'catalogue'. A main stone sunk 3 mm into the metal: 1.0 in all 8. One of 32 stones floating 1.0 mm off its seat: 2 of 8 views fail (0.979, 0.976), 6 pass, and the design gate needs 6. scripts and outputs in a reader probe
- **Effect:** Lost, buried or floating stones can be shown as approved.
- **Fix:** Do this check in 3D per stone (girdle-to-metal distance and pavilion overlap; #385 has verify.stone_seats), and fail the design if any one stone fails; do not use image share.
- **In #334:** . **Effort:** M

## RENDER-04 (P1, upgrade, TRACED) Cycles is fixed to CPU; 16 finals cost 4.6 h, against a limit of one hour per design

- **Where:** `render/scene.py:361`
- **Evidence:** c.device='CPU'. analysis/launch_gate/local/dry3/README.md: 16 views 16,705 s, 907-1,391 s each on 4 cores. The branch origin/claude/replicate-render has setup_device (OPTIX -> CUDA -> CPU) and render_still (fallback to CPU denoise, then CPU); its run 40676165086 (L40S) did 6 preview views + one 4000 px hero in 170.9 s. No HIP/oneAPI there. #334, #385, #386 have none of it. GitHub ubuntu-latest has no GPU.
- **Effect:** Catalogue renders cannot be inside the hour on CPU.
- **Fix:** Port setup_device/render_still, record the device used in render_report, set denoising_use_gpu explicitly, add HIP/ONEAPI only if such a host is chosen; keep use_persistent_data (already on). Needs a paid GPU host the founder approves.
- **In #334:** ; origin/claude/replicate-render. **Effort:** M

## RENDER-06 (P1, upgrade, CONFIRMED) 16 views at 4000 px: the time is all in the main Cycles pass (size and samples); metal_only doubles it

- **Where:** `engine/render.py:253`
- **Evidence:** Same scene, 2 cores, loaded machine: 256->512 px took 4.2->13.3 s; at 400 px 'final' 56.0 s vs 48 samples/threshold 0.02 33.3 s, mean difference 0.49/255 (p99.9 = 23, inside the stone); at 256 px final 26.0, preview 18.1, 24 samples 10.8 s. metal_only costs as much as with_stones (11.7/12.8 vs 13.3/11.9 s). Refuted as causes: gem mask pass 0.2-0.4 s of 6-8 s; scene build 0.25-0.46 s at 34k-321k faces; silhouette masks 1.6-1.8 s at 4000 px for 584k faces. scripts and outputs in a reader probe, b4.py, b5.py, b6.py, sil.py.
- **Effect:** Hours per design; metal_only doubles the bill.
- **Fix:** Finals: hero 4000 px, the other views 2048 px, metal_only 2-3 views, 48-64 samples at threshold 0.02 after an A/B on real pieces. Estimate on CPU (not measured): by pixel ratio a 2048 px view is about 4-6 min.
- **In #334:** . **Effort:** S

## RENDER-07 (P1, bug, TRACED) No view of any piece shows the underside, and nothing checks that

- **Where:** `engine/render.py:271`
- **Evidence:** VIEWS/ALT_VIEWS (lines 270-293): every ring view has elevation >= 5 deg, every bracelet view >= 22 deg; pendants have only the broken -12 deg view and a back view. metal_only uses the same cameras. _seat_shadow (scene.py:93) also replaces metal seen through a stone by a neutral grey mirror.
- **Effect:** Defects under the head, in the bore, at the bottom of the band or in open culets are never seen by the customer or by the design judge.
- **Fix:** Add one metal-only inspection view from below (sweep hidden, transparent film) and one into the bore; use them for the check and the operator, not for the catalogue.
- **In #334:** . **Effort:** S

## RENDER-08 (P1, bug, CONFIRMED) Turntable crashes in the default matrix studio

- **Where:** `engine/render.py:975`
- **Evidence:** render(RenderJob(..., turntable=2)) with the default studio: KeyError 'cyc_matrix' at render/scene.py:676 after the still view had rendered. Turntable cameras never get cyc_matrix. render.yml passes --turntable (line 141, rg188 with 36 frames; line 315). scripts and outputs in a reader probe
- **Effect:** Any turntable request fails after its stills are rendered, and the stills are lost.
- **Fix:** Give the turntable cameras cyc_matrix(c, size) in the matrix studio; add an offline test that every camera has the keys scene.py reads.
- **In #334:** . **Effort:** S

## RENDER-09 (P1, bug, CONFIRMED) Unknown stones are drawn as diamond without any warning

- **Where:** `render/library.py:170`
- **Evidence:** library.gem('pearl'\|'onyx'\|'turquoise'\|'opal'\|'topaz'\|'garnet'\|'tanzanite') all return key 'diamond'. engine/inlays.py:114 itself maps orange to garnet and black to onyx. scripts and outputs in a reader probe
- **Effect:** A coloured or opaque stone is shown to the customer as a white diamond, and the gate does not notice.
- **Fix:** Raise on an unknown key; add garnet, topaz, tanzanite, spinel and opaque materials (onyx, turquoise, coral, malachite, pearl, enamel).
- **In #334:** . **Effort:** S

## RENDER-10 (P1, bug, CONFIRMED) Round brilliant geometry is wrong: bezel facets are folded and merge with the upper girdle facets

- **Where:** `engine/render.py:386`
- **Evidence:** Computed facet normals: the two halves of each bezel kite differ by 13.65 deg, and each half is coplanar (0.00 deg) with its upper girdle facet. The crown has 8 star + 16 equal panels instead of 8 star + 8 bezel + 16 girdle. The pavilion is also folded (39.0/43.0 deg where the main should be one plane). test_render.py checks face count and watertightness only. scripts and outputs in a reader probe, geo2.py.
- **Effect:** Every round stone shows a pattern no real diamond has; this is a main reason the stones look fake.
- **Fix:** Build the stone by cutting with planes: table, 8 bezels at 34.5 deg, 8 stars, 16 upper halves; 8 mains at 40.75 deg aligned with the bezels, 16 lower halves. Assert 57/58 distinct planes in the test.
- **In #334:** . **Effort:** M

## RENDER-11 (P1, bug, TRACED) Oval, pear, marquise and cushion stones render as 32-sided step cuts

- **Where:** `engine/render.py:425`
- **Evidence:** stone_render_mesh sends every shape except round to fancy_mesh (rings of 32 quads). #334 adds brilliant_fancy_mesh for the shapes in BRILLIANT_FANCY (princess only). The step rings are visible on the large stones in analysis/render_step/seat_match_348/five7_with_stones.jpg.
- **Effect:** Fancy stones look like ribbed glass.
- **Fix:** Extend #334's builder to oval, pear, marquise, cushion, radiant and heart; keep step cuts for emerald, asscher and baguette.
- **In #334:** . **Effort:** M

## RENDER-12 (P1, bug, CONFIRMED) Gold is too dark and too orange at grazing angles: the F82 tint is passed as an absolute reflectance

- **Where:** `render/library.py:116`
- **Evidence:** A flat mirror at 82 deg in a white world, Cycles 5.1.2, 18k yellow: the repo intends 0.865/0.712/0.580 and Cycles returns 0.798/0.576/0.383 (green -19 %, blue -34 %). With white tint 0.922/0.808/0.655 = Schlick, so the tint is a multiplier. scripts and outputs in a reader probe
- **Effect:** Dark orange rims on every curved edge, visible in the H1, mermaid and pavedome images.
- **Fix:** Edge Tint = wanted R(82)/Schlick(82): 0.939/0.881/0.886 for 18k yellow; add this mirror test.
- **In #334:** . **Effort:** S

## RENDER-13 (P2, bug, TRACED) A failed seat check still renders everything, and so does a failed first option

- **Where:** `engine/render.py:2003`
- **Evidence:** seat_rep is known from SS.fill before the loop, but RJ.seat_check runs after render(job, d). The second option also renders in full when the first one was rejected.
- **Effect:** Up to 4.6 h of CPU for a result known at the start.
- **Fix:** Run seat_check before the first render and stop; stop after a rejected first option.
- **In #334:** . **Effort:** S

## RENDER-16 (P2, bug, TRACED) The vision judge is ignored in the default studio

- **Where:** `engine/render.py:1887`
- **Evidence:** render() calls matrix_verdict(cfg, c, png, ...) for matrix and passes no vision argument; JOB_RENDER_VISION=anthropic has effect only in the 'catalogue' and 'legacy' branches.
- **Effect:** Setting the launch option changes nothing, so nobody looks at the images.
- **Fix:** Use the vision rubric on the hero and one other view, blocking on REJECT.
- **In #334:** . **Effort:** S

## RENDER-19 (P2, bug, CONFIRMED) A crashed synthetic case blocks its shard for the full 900 s

- **Where:** `engine/synth.py:1267`
- **Evidence:** With CASE_TIMEOUT_S set to 12 and a child that exits at once, _isolated returned after 12.0 s; it waits on q.get only and does not watch the process. scripts and outputs in a reader probe
- **Effect:** 15 min lost per crash or out-of-memory case.
- **Fix:** Poll p.is_alive() together with the queue.
- **In #334:** . **Effort:** S

## RENDER-20 (P2, test, TRACED) Planted defects count as caught when any other check fails

- **Where:** `engine/synth.py:1029`
- **Evidence:** ok = got_fail == expect_fail; the failing check is not compared with the defect that was planted.
- **Effect:** The defect catch rate can be overstated.
- **Fix:** Map each defect to the check that must fail; report missing cases against the plan.
- **In #334:** . **Effort:** S

## RENDER-21 (P2, test, TRACED) Synthetic tests never use the Blender renderer

- **Where:** `engine/synth.py:1039`
- **Evidence:** The code looks for render.render_views, which does not exist in engine/render.py, so it always uses the preview renderer.
- **Effect:** Synth results say nothing about engine/render.py.
- **Fix:** Call render.render at a tiny preset, or delete the branch.
- **In #334:** . **Effort:** S

## RENDER-22 (P2, upgrade, TRACED) Metal has no edge rounding and no surface variation

- **Where:** `render/scene.py:55`
- **Evidence:** metal_material: Metallic BSDF, constant roughness 0.025, no Bevel node, no anisotropy, no micro-scratch or normal variation. Meshes use set_sharp_from_angle(32 deg); #334 adds weighted normals. In H1, pavedome and rg154 the edges are razor sharp, large faces are flat tan or olive areas, and mesh facets and seams show on the shanks.
- **Effect:** The pieces read as CAD previews, not photographs.
- **Fix:** Bevel node 0.03-0.08 mm into the normal, very light normal noise, a real studio HDRI mixed in (HDRI_WEIGHT is 0 by default), smoother CAD tessellation.
- **In #334:** . **Effort:** M

## RENDER-23 (P3, upgrade, TRACED) Dispersion is approximated and switched off for small stones

- **Where:** `engine/render.py:881`
- **Evidence:** One clear lobe plus 3 RGB lobes at 6-42 % weight; stones under MELEE_MM = 2.5 have none. In rev6_melee.png and rev6_mermaid_100.jpg the melee is grey with coloured speckle in crevices.
- **Effect:** Pave looks grey and glassy.
- **Fix:** First fix the facets (RENDER-10), then compare against a spectral or 6-8 lobe reference for the hero stone.
- **In #334:** . **Effort:** M
