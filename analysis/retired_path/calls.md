<!-- written by tools/call_table.py: run it again, do not edit -->
# Who calls what

What the trace cannot see is said at the head of `tools/call_table.py`.

| module | lines | app | agent | other workflows | uncalled lines |
|---|---|---|---|---|---|
| engine/ab_judge.py | 167 | yes |  | yes | 19 |
| engine/baked_stones.py | 148 | yes |  | yes |  |
| engine/bar_ring.py | 294 | yes |  | yes |  |
| engine/bench/__init__.py | 30 | yes | yes | yes |  |
| engine/bench/bail.py | 74 | yes | yes | yes |  |
| engine/bench/blender.py | 305 |  | yes |  |  |
| engine/bench/break_through.py | 249 | yes | yes | yes |  |
| engine/bench/brief.py | 302 | yes | yes |  |  |
| engine/bench/brief_page.py | 164 | yes | yes |  |  |
| engine/bench/camera.py | 504 | yes | yes | yes |  |
| engine/bench/chase.py | 122 |  | yes |  |  |
| engine/bench/checklist.py | 191 | yes | yes | yes |  |
| engine/bench/claws.py | 188 | yes | yes | yes |  |
| engine/bench/clay.py | 1099 | yes | yes | yes |  |
| engine/bench/cluster.py | 74 |  | yes |  |  |
| engine/bench/coarse_look.py | 93 | yes | yes |  |  |
| engine/bench/coil.py | 100 | yes | yes | yes |  |
| engine/bench/crevices.py | 161 |  | yes |  |  |
| engine/bench/cutout.py | 222 | yes | yes | yes |  |
| engine/bench/cuts.py | 294 | yes | yes | yes |  |
| engine/bench/detail_report.py | 180 |  | yes |  |  |
| engine/bench/edges.py | 222 | yes | yes | yes |  |
| engine/bench/even_skin.py | 56 | yes | yes | yes |  |
| engine/bench/face.py | 184 |  | yes |  |  |
| engine/bench/facets.py | 63 |  | yes |  |  |
| engine/bench/feathering.py | 317 |  | yes |  |  |
| engine/bench/figure.py | 302 | yes | yes | yes |  |
| engine/bench/finish.py | 146 | yes | yes | yes |  |
| engine/bench/finished.py | 627 | yes | yes |  |  |
| engine/bench/fit_photo.py | 229 | yes | yes | yes |  |
| engine/bench/flat_camera.py | 170 | yes | yes | yes |  |
| engine/bench/flat_plate.py | 57 |  | yes |  |  |
| engine/bench/foliage.py | 232 |  | yes |  |  |
| engine/bench/form.py | 234 |  | yes |  |  |
| engine/bench/forms.py | 331 | yes | yes | yes |  |
| engine/bench/hanging.py | 389 |  | yes |  |  |
| engine/bench/heads/__init__.py | 27 | yes | yes |  |  |
| engine/bench/heads/dragon.py | 111 |  | yes |  |  |
| engine/bench/heads/lion.py | 223 |  | yes |  |  |
| engine/bench/heads/panther.py | 112 |  | yes |  |  |
| engine/bench/heads/ram.py | 184 |  | yes |  |  |
| engine/bench/heads/rig.py | 203 | yes | yes |  |  |
| engine/bench/heads/skin.py | 55 | yes | yes |  |  |
| engine/bench/heads/snake.py | 115 |  | yes |  |  |
| engine/bench/heightmap.py | 223 |  | yes |  |  |
| engine/bench/heights.py | 285 | yes | yes | yes |  |
| engine/bench/hollow.py | 103 |  | yes |  |  |
| engine/bench/hoop_closure.py | 259 |  | yes |  |  |
| engine/bench/judging.py | 184 | yes | yes | yes |  |
| engine/bench/know.py | 306 | yes | yes |  |  |
| engine/bench/lens.py | 203 | yes | yes | yes |  |
| engine/bench/lessons.py | 200 | yes | yes |  |  |
| engine/bench/links.py | 85 |  | yes |  |  |
| engine/bench/live.py | 578 | yes | yes | yes |  |
| engine/bench/look.py | 222 | yes | yes | yes |  |
| engine/bench/machines.py | 367 | yes | yes | yes |  |
| engine/bench/measure.py | 263 | yes | yes | yes |  |
| engine/bench/must.py | 77 | yes | yes |  |  |
| engine/bench/openings.py | 60 | yes | yes | yes |  |
| engine/bench/part_library/__init__.py | 8 | yes | yes |  |  |
| engine/bench/part_library/chart.py | 35 |  | yes |  |  |
| engine/bench/part_library/filigree.py | 77 |  | yes |  |  |
| engine/bench/part_library/granules.py | 130 |  | yes |  |  |
| engine/bench/part_library/rope.py | 91 |  | yes |  |  |
| engine/bench/part_library/show.py | 15 |  | yes |  |  |
| engine/bench/patterns.py | 324 |  | yes |  |  |
| engine/bench/pave.py | 1188 |  | yes |  |  |
| engine/bench/pearls.py | 138 |  | yes |  |  |
| engine/bench/petal_field.py | 129 |  | yes |  |  |
| engine/bench/photo_cells.py | 241 |  | yes |  |  |
| engine/bench/piece.py | 102 | yes | yes | yes |  |
| engine/bench/pierced.py | 125 |  | yes |  |  |
| engine/bench/pin_catch.py | 508 |  | yes |  |  |
| engine/bench/plates.py | 99 | yes | yes | yes |  |
| engine/bench/prism.py | 66 | yes | yes | yes |  |
| engine/bench/quick_check.py | 235 |  | yes |  |  |
| engine/bench/reading.py | 203 | yes | yes |  |  |
| engine/bench/rectify.py | 360 | yes | yes | yes |  |
| engine/bench/refs.py | 100 | yes | yes |  |  |
| engine/bench/relief.py | 1001 | yes | yes | yes |  |
| engine/bench/repeats.py | 183 |  | yes |  |  |
| engine/bench/ring_opening.py | 77 | yes | yes | yes |  |
| engine/bench/rods.py | 120 | yes | yes | yes |  |
| engine/bench/safe_yaml.py | 60 | yes | yes |  |  |
| engine/bench/scales.py | 308 |  | yes |  |  |
| engine/bench/side_by_side.py | 114 | yes | yes | yes |  |
| engine/bench/snap.py | 326 |  | yes |  |  |
| engine/bench/start.py | 300 |  | yes |  |  |
| engine/bench/stone_gap.py | 81 | yes | yes | yes |  |
| engine/bench/stone_plan.py | 174 | yes | yes | yes |  |
| engine/bench/stones_compare.py | 292 |  | yes |  |  |
| engine/bench/stones_ground.py | 137 |  | yes |  |  |
| engine/bench/stones_on_photo.py | 447 |  | yes |  |  |
| engine/bench/stones_seen.py | 129 |  | yes |  |  |
| engine/bench/strands.py | 129 |  | yes |  |  |
| engine/bench/straps.py | 157 | yes | yes | yes |  |
| engine/bench/studded.py | 144 |  | yes |  |  |
| engine/bench/swivel.py | 105 | yes | yes | yes |  |
| engine/bench/tidy.py | 57 |  | yes |  |  |
| engine/bench/trace.py | 145 | yes | yes | yes |  |
| engine/bench/trays.py | 207 |  | yes |  |  |
| engine/bench/units.py | 561 |  | yes |  |  |
| engine/bench/versions.py | 165 | yes | yes | yes |  |
| engine/bench/views.py | 87 |  | yes |  |  |
| engine/bench/vocabulary.py | 69 | yes | yes |  |  |
| engine/bench/warp.py | 275 |  | yes |  |  |
| engine/bench/wires.py | 342 | yes | yes | yes |  |
| engine/bench/words.py | 93 |  | yes |  |  |
| engine/bench/wrapped_leaf.py | 93 |  | yes |  |  |
| engine/bracelet.py | 527 | yes | yes | yes | 170 |
| engine/bypass.py | 351 | yes |  | yes |  |
| engine/cad/__init__.py | 1 | yes | yes | yes |  |
| engine/cad/band_field.py | 53 | yes | yes | yes |  |
| engine/cad/blend.py | 91 | yes | yes | yes |  |
| engine/cad/bracelets/__init__.py | 34 | yes | yes | yes |  |
| engine/cad/bracelets/bangle.py | 196 | yes | yes | yes |  |
| engine/cad/bracelets/bangle_curves.py | 146 | yes | yes | yes |  |
| engine/cad/bracelets/bangle_hinge.py | 165 | yes | yes | yes |  |
| engine/cad/bracelets/bangle_stones.py | 315 | yes | yes | yes |  |
| engine/cad/bracelets/bangle_surfaces.py | 192 | yes | yes | yes |  |
| engine/cad/bracelets/chain.py | 273 | yes | yes | yes |  |
| engine/cad/bracelets/check.py | 159 | yes | yes | yes |  |
| engine/cad/bracelets/ends.py | 68 | yes | yes | yes |  |
| engine/cad/bracelets/line.py | 275 | yes | yes | yes |  |
| engine/cad/bracelets/model.py | 88 | yes | yes | yes |  |
| engine/cad/bracelets/planner.py | 127 | yes | yes | yes |  |
| engine/cad/bracelets/reading.py | 128 | yes | yes | yes |  |
| engine/cad/bracelets/seat.py | 164 | yes | yes | yes |  |
| engine/cad/bracelets/sizing.py | 61 | yes | yes | yes |  |
| engine/cad/bracelets/station.py | 635 | yes | yes | yes |  |
| engine/cad/categories.py | 64 | yes | yes | yes |  |
| engine/cad/chains.py | 743 | yes | yes | yes |  |
| engine/cad/clusters.py | 169 | yes | yes | yes |  |
| engine/cad/compare.py | 455 | yes | yes | yes |  |
| engine/cad/content.py | 305 | yes | yes | yes |  |
| engine/cad/contour.py | 176 | yes | yes | yes |  |
| engine/cad/coverage.py | 110 | yes | yes | yes |  |
| engine/cad/dome.py | 612 | yes | yes | yes |  |
| engine/cad/earring_bodies.py | 173 | yes | yes | yes |  |
| engine/cad/earring_build.py | 75 | yes | yes | yes |  |
| engine/cad/earring_fit.py | 89 | yes | yes | yes |  |
| engine/cad/earring_hoop.py | 218 | yes | yes | yes |  |
| engine/cad/earring_intent.py | 194 | yes | yes | yes |  |
| engine/cad/earring_item.py | 76 | yes | yes | yes | 3 |
| engine/cad/earring_post.py | 198 | yes | yes | yes |  |
| engine/cad/end_heads.py | 267 | yes | yes | yes |  |
| engine/cad/eye_halo.py | 136 | yes | yes | yes |  |
| engine/cad/eye_head.py | 208 | yes | yes | yes |  |
| engine/cad/fit.py | 1490 | yes |  | yes |  |
| engine/cad/freeform.py | 176 | yes | yes | yes | 5 |
| engine/cad/freeform_blemish.py | 137 | yes | yes | yes |  |
| engine/cad/freeform_function.py | 712 | yes | yes | yes |  |
| engine/cad/freeform_piece.py | 303 | yes |  | yes |  |
| engine/cad/freeform_snap.py | 1343 | yes | yes | yes |  |
| engine/cad/freeform_surface.py | 295 | yes | yes | yes |  |
| engine/cad/freeform_types.py | 125 | yes | yes | yes |  |
| engine/cad/freeform_walls.py | 622 | yes | yes | yes |  |
| engine/cad/heads.py | 925 | yes | yes | yes |  |
| engine/cad/intent.py | 2411 | yes | yes | yes |  |
| engine/cad/isolate.py | 84 | yes |  | yes |  |
| engine/cad/motif_heads.py | 378 | yes | yes | yes |  |
| engine/cad/necklaces.py | 1190 | yes | yes | yes |  |
| engine/cad/ornaments.py | 1345 | yes | yes | yes |  |
| engine/cad/pendant_build.py | 298 | yes | yes | yes |  |
| engine/cad/pendant_forms.py | 570 | yes | yes | yes |  |
| engine/cad/pendant_hang.py | 562 | yes | yes | yes |  |
| engine/cad/pendant_intent.py | 439 | yes | yes | yes |  |
| engine/cad/pendant_size.py | 86 | yes | yes | yes |  |
| engine/cad/pendants.py | 716 | yes | yes | yes |  |
| engine/cad/plan.py | 1946 | yes | yes | yes |  |
| engine/cad/quality.py | 759 | yes | yes | yes |  |
| engine/cad/reading_heads.py | 60 | yes | yes | yes |  |
| engine/cad/relief.py | 764 | yes | yes | yes | 99 |
| engine/cad/rosette.py | 211 | yes | yes | yes |  |
| engine/cad/row_head.py | 250 | yes | yes | yes |  |
| engine/cad/rows.py | 181 | yes | yes | yes |  |
| engine/cad/sculpt.py | 1627 | yes | yes | yes |  |
| engine/cad/shank_crossover.py | 77 | yes | yes | yes |  |
| engine/cad/shank_designs.py | 59 | yes | yes | yes |  |
| engine/cad/shank_loop.py | 208 | yes | yes | yes |  |
| engine/cad/shank_star.py | 196 | yes | yes | yes |  |
| engine/cad/shank_types.py | 164 | yes | yes | yes |  |
| engine/cad/shank_types_bands.py | 272 | yes | yes | yes |  |
| engine/cad/shank_wire.py | 246 | yes | yes | yes |  |
| engine/cad/shanks.py | 749 | yes | yes | yes | 387 |
| engine/cad/side_stones.py | 49 | yes | yes | yes |  |
| engine/cad/types.py | 186 | yes | yes | yes | 10 |
| engine/castability.py | 1791 | yes | yes | yes |  |
| engine/castfix.py | 212 | yes |  | yes |  |
| engine/changes.py | 397 | yes | yes | yes |  |
| engine/channel_band.py | 334 | yes |  | yes |  |
| engine/complex_seats.py | 1480 | yes |  | yes |  |
| engine/contract.py | 1096 | yes |  | yes |  |
| engine/deadline.py | 226 | yes | yes | yes |  |
| engine/design_spec.py | 537 | yes | yes | yes |  |
| engine/detail_metrics.py | 437 | yes | yes | yes |  |
| engine/detail_reading.py | 67 | yes |  | yes |  |
| engine/earring.py | 259 | yes | yes | yes |  |
| engine/envelope.py | 280 | yes |  | yes |  |
| engine/escalate.py | 826 | yes |  | yes |  |
| engine/export.py | 1123 | yes | yes | yes |  |
| engine/factory_notes.py | 70 | yes | yes | yes |  |
| engine/field_report.py | 588 | yes |  | yes |  |
| engine/final_check.py | 902 | yes | yes | yes |  |
| engine/findings.py | 510 | yes | yes | yes |  |
| engine/fine_detail.py | 340 | yes |  | yes |  |
| engine/finish.py | 1077 | yes | yes | yes |  |
| engine/finish_metrics.py | 335 | yes | yes | yes |  |
| engine/finish_surface.py | 443 | yes | yes | yes |  |
| engine/gem_weight.py | 63 | yes | yes | yes |  |
| engine/handed_over.py | 200 | yes |  |  | 26 |
| engine/hidden_sides.py | 527 | yes |  | yes |  |
| engine/inlays.py | 1891 | yes | yes | yes |  |
| engine/jeweller/__init__.py | 11 | yes | yes |  |  |
| engine/jeweller/__main__.py | 46 |  | yes |  |  |
| engine/jeweller/factory.py | 90 | yes | yes |  |  |
| engine/jeweller/form.py | 80 | yes | yes |  |  |
| engine/jeweller/handbook.py | 75 | yes | yes |  |  |
| engine/jeweller/handover.py | 326 | yes | yes |  |  |
| engine/jeweller/judge.py | 56 | yes | yes |  |  |
| engine/jeweller/likeness.py | 70 | yes | yes |  |  |
| engine/jeweller/loop.py | 245 | yes | yes |  |  |
| engine/jeweller/machine.py | 87 |  | yes |  |  |
| engine/jeweller/model.py | 89 | yes | yes |  |  |
| engine/jeweller/workshop.py | 387 | yes | yes |  |  |
| engine/job.py | 2521 | yes | yes | yes |  |
| engine/joints/__init__.py | 16 | yes | yes | yes |  |
| engine/joints/bangle.py | 169 | yes | yes | yes |  |
| engine/joints/base.py | 196 | yes | yes | yes |  |
| engine/joints/box_clasp.py | 419 | yes | yes | yes |  |
| engine/joints/check.py | 163 | yes | yes | yes |  |
| engine/joints/earwire.py | 197 | yes | yes | yes |  |
| engine/joints/fold_clasp.py | 158 | yes | yes | yes |  |
| engine/joints/hinge.py | 66 | yes | yes | yes |  |
| engine/joints/rings.py | 168 | yes | yes | yes |  |
| engine/joints/tennis.py | 124 | yes | yes | yes |  |
| engine/judge.py | 1557 | yes | yes | yes |  |
| engine/karat.py | 192 | yes | yes | yes |  |
| engine/lattice.py | 1010 | yes | yes | yes |  |
| engine/lettering.py | 642 | yes | yes | yes | 58 |
| engine/lighten.py | 943 | yes | yes | yes |  |
| engine/mesh_rays.py | 167 | yes | yes | yes |  |
| engine/needles.py | 47 | yes | yes | yes |  |
| engine/nonring.py | 561 | yes | yes | yes |  |
| engine/parts.py | 1590 | yes | yes | yes |  |
| engine/pave_dome.py | 632 | yes | yes | yes |  |
| engine/pave_extent.py | 85 | yes |  | yes |  |
| engine/pendant.py | 165 | yes | yes | yes | 22 |
| engine/petals.py | 549 |  |  |  | 390 |
| engine/photo_gate.py | 355 | yes |  | yes |  |
| engine/photo_map.py | 324 | yes |  | yes |  |
| engine/pieces.py | 50 | yes |  | yes |  |
| engine/pipeline.py | 457 | yes |  | yes | 189 |
| engine/preprocess.py | 387 | yes | yes | yes |  |
| engine/printers.py | 151 | yes | yes | yes |  |
| engine/rays.py | 97 | yes | yes | yes |  |
| engine/recommend.py | 704 | yes | yes | yes |  |
| engine/regression.py | 244 | yes |  | yes |  |
| engine/render.py | 2121 | yes | yes | yes |  |
| engine/render_gems.py | 331 | yes | yes | yes |  |
| engine/render_judge.py | 604 | yes | yes | yes | 17 |
| engine/render_normals.py | 103 | yes | yes | yes |  |
| engine/render_schedule.py | 299 | yes |  | yes | 29 |
| engine/repair.py | 570 | yes | yes | yes |  |
| engine/retry.py | 1252 | yes |  | yes | 47 |
| engine/saved_work.py | 104 | yes |  | yes |  |
| engine/sculpt.py | 644 | yes | yes | yes |  |
| engine/seat_detect.py | 836 | yes |  | yes | 5 |
| engine/seat_rules.py | 186 | yes | yes | yes |  |
| engine/seat_stones.py | 1145 | yes |  | yes |  |
| engine/seats.py | 1622 | yes | yes | yes |  |
| engine/shank.py | 1861 | yes | yes | yes |  |
| engine/stone_count.py | 193 | yes | yes | yes | 4 |
| engine/stone_policy.py | 679 | yes | yes | yes |  |
| engine/surface_detail.py | 2029 | yes | yes | yes |  |
| engine/surface_fit.py | 312 | yes | yes | yes | 2 |
| engine/surface_kernels.py | 118 | yes | yes | yes |  |
| engine/surface_pave.py | 1433 | yes | yes | yes | 14 |
| engine/symmetry.py | 363 | yes | yes | yes |  |
| engine/synth.py | 1618 |  |  |  | 1376 |
| engine/text_shape.py | 281 | yes | yes | yes |  |
| engine/texture.py | 1486 | yes | yes | yes |  |
| engine/tripo_cache.py | 390 | yes | yes | yes | 14 |
| engine/tripo_settings.py | 25 | yes | yes | yes |  |
| engine/understand.py | 346 | yes |  | yes |  |
| engine/units.py | 66 | yes | yes | yes |  |
| engine/variations.py | 1465 | yes |  |  | 54 |
| engine/verify.py | 851 | yes |  | yes | 22 |
| engine/weight.py | 316 | yes | yes | yes |  |
| tools/before_after.py | 40 |  |  |  | 9 |
| tools/bench_complex.py | 521 |  |  |  | 398 |
| tools/bench_exam.py | 470 | yes | yes | yes |  |
| tools/cad_compare.py | 93 |  |  |  | 63 |
| tools/cad_samples.py | 104 |  |  |  | 70 |
| tools/call_table.py | 291 |  |  |  | 239 |
| tools/ci_shards.py | 104 |  |  |  | 58 |
| tools/cluster_pack_proof.py | 70 |  |  |  | 45 |
| tools/complex_multiview.py | 228 |  |  |  | 140 |
| tools/contact_sheet.py | 20 |  |  |  |  |
| tools/contract_loopback.py | 151 |  |  |  | 124 |
| tools/design_grammar_learn.py | 157 |  |  |  | 99 |
| tools/design_intent_report.py | 58 |  |  |  | 39 |
| tools/design_intent_run.py | 82 |  |  |  | 46 |
| tools/evaluate_inlays_hidden.py | 305 |  |  |  | 246 |
| tools/freeform_bench.py | 192 |  |  |  | 136 |
| tools/gate_generate.py | 348 |  |  | yes |  |
| tools/gate_rules.py | 342 | yes | yes | yes |  |
| tools/gate_workflow.py | 116 | yes |  | yes |  |
| tools/head_to_head.py | 386 |  |  |  | 268 |
| tools/holdout.py | 62 |  |  |  | 31 |
| tools/inlays_hidden.py | 216 |  |  |  | 139 |
| tools/intent_sheet.py | 141 |  |  |  | 106 |
| tools/judge_sheets.py | 286 |  |  | yes |  |
| tools/known_inputs.py | 85 | yes |  | yes |  |
| tools/launch_gate.py | 689 | yes | yes | yes |  |
| tools/launch_gate_c.py | 883 | yes |  | yes | 8 |
| tools/launch_gate_judge.py | 151 | yes |  | yes |  |
| tools/launch_gate_local.py | 652 | yes | yes | yes |  |
| tools/lessons.py | 182 |  | yes |  |  |
| tools/measure_stl.py | 189 |  |  |  | 156 |
| tools/multipart_bench.py | 661 |  |  |  | 555 |
| tools/ornaments_bar.py | 270 |  |  |  | 178 |
| tools/ornaments_catalogue.py | 127 |  |  |  | 59 |
| tools/phase1_exit.py | 190 |  |  |  | 134 |
| tools/photo_bank.py | 534 |  |  |  | 404 |
| tools/photo_bank_sources.py | 187 |  |  |  | 135 |
| tools/proof_mem.py | 72 | yes |  | yes |  |
| tools/proof_run.py | 741 | yes | yes | yes |  |
| tools/proof_score.py | 409 |  |  |  | 299 |
| tools/proof_score_build.py | 46 |  |  |  | 21 |
| tools/proof_score_check.py | 235 |  |  |  | 164 |
| tools/proof_score_piece.py | 94 |  |  |  | 58 |
| tools/proof_sheet.py | 77 |  |  |  | 52 |
| tools/proof_sheets.py | 252 |  |  |  | 194 |
| tools/quality_gate_samples.py | 61 |  |  |  | 36 |
| tools/regression_release.py | 107 |  |  | yes |  |
| tools/repair_phase0.py | 78 |  |  |  | 27 |
| tools/score_multiview.py | 236 |  |  |  | 163 |
| tools/score_phase0.py | 113 | yes |  | yes | 51 |
| tools/scoreboard.py | 589 |  |  |  | 444 |
| tools/seat_width_calibration.py | 203 |  |  |  | 142 |
| tools/shank_bar.py | 120 |  |  |  | 62 |
| tools/sign_record.py | 154 |  | yes |  |  |
| tools/symmetry_calibration.py | 243 |  |  |  | 172 |
| tools/texture_bench.py | 145 |  |  |  | 106 |
| tools/track_b_bar.py | 494 |  |  |  | 371 |
| tools/track_f_bar.py | 709 |  |  |  | 572 |
| tools/track_j_bar.py | 352 |  |  |  | 272 |
| tools/track_j_proofs.py | 101 |  |  |  | 59 |
| tools/tripo_generate.py | 524 | yes | yes | yes |  |
| tools/units_audit.py | 72 |  |  |  | 48 |
