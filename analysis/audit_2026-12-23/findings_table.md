# Audit findings against the newest heads (2026-12-23)

Tip read: claude/audit-12-tools-docs 05982063. `fails without the fix`: the test run on the code with and without its fix
(verify/run.py, verify/results.jsonl); `yes` includes a missing name, page or option where that is the repair, each read.

| severity | fixed | partly | open | waits for the founder | waits for the switch | all |
|---|---|---|---|---|---|---|
| P0 | 10 | 1 | 0 | 0 | 0 | 11 |
| P1 | 49 | 12 | 1 | 1 | 0 | 63 |
| P2 | 68 | 1 | 2 | 1 | 2 | 74 |
| P3 | 12 | 1 | 4 | 0 | 0 | 17 |
| all | 139 | 15 | 7 | 2 | 2 | 165 |

| id | severity | status | commit | test | fails without the fix | owner branch | note |
|---|---|---|---|---|---|---|---|
| AG-01 | P0 | partly | b7ea7b79 | test_jeweller.py | yes | claude/audit-01-agent | Re-test: a whole part removed is refused; relief removed or lowered inside the outline passes the outline check (only the element presence check remains). Needs a depth comparison proven on true lighter builds. Owner: findings |
| CC-01 | P0 | fixed | 6af47999 | cad/test_quality.py, cad/test_shank_designs.py, cad/test_band_field.py | yes | claude/audit-05-cad-core |  |
| CS-01 | P0 | fixed | 28087dc9 | bench/test_sign_off_complete.py test_a_hung_piece_with_no_ordered_size_is_not_signed_off | yes | claude/audit-04-castable |  |
| CS-02 | P0 | fixed | 8e89bc2e | test_final_check.py test_a_hollow_with_no_way_out_for_a_2mm_probe | yes | claude/audit-04-castable |  |
| CS-03 | P0 | fixed | 69cdbdb3 | test_bench_stone_plan.py | yes | claude/audit-04-castable |  |
| FF-01 | P0 | fixed | 63dff5b7 | cad/test_freeform_piece.py::test_only_what_was_measured_is_claimed_as_built; cad/test_pendant_build.py::test_a_figure_that_is_not_the_sketchs_shape_is_refused | yes | claude/audit-06-cad-freeform |  |
| FF-02 | P0 | fixed | e7fe2060 | cad/test_freeform_piece.py::test_a_non_ring_general_body_is_compared_with_its_placed_sketch; cad/test_pendant_build.py::test_a_figure_that_lost_a_part_of_the_sketch_is_refused | yes | claude/audit-06-cad-freeform | Broke on re-test (pendant.figure with a part lost passed), mended for the figure; the general ring body is still graded one way. |
| SP-01 | P0 | fixed | a70a7a88 | test_inlays_claws.py | yes | claude/audit-08-seats-pave |  |
| SP-02 | P0 | fixed | 9fa35d94 | test_pave_groups.py::test_field_says_it_is_set_after_casting | yes | claude/audit-08-seats-pave |  |
| TD-01 | P0 | fixed | d5a88bd8 | tools/test_bench_exam.py | yes | claude/audit-12-tools-docs |  |
| WN-01 | P0 | fixed | f895263e | bench/test_sign_off_complete.py test_separate_castings_that_nothing_joins_are_refused_for_every_kind | yes | claude/audit-07-cad-worn |  |
| AG-02 | P1 | fixed | bc3b11a9 | test_jeweller.py, test_handed_over.py, test_jeweller_handover.py | yes | claude/audit-01-agent |  |
| AG-03 | P1 | fixed | 8d04743e | test_jeweller.py, test_jeweller_handover.py | yes | claude/audit-01-agent |  |
| AG-04 | P1 | fixed | 8408bcc6 | bench/test_brooch_signoff.py | yes | claude/audit-01-agent |  |
| AG-05 | P1 | fixed | 7af3c064 | test_jeweller.py | yes | claude/audit-01-agent |  |
| BF-01 | P1 | fixed | ca5754b6 | bench/test_fit_photo.py; heads.fit now runs it itself (outline= required), ca5754b6 | yes | claude/audit-02-bench-form |  |
| BF-03 | P1 | fixed | c825e12e | bench/test_warp.py | yes | claude/audit-02-bench-form |  |
| BF-04 | P1 | fixed | e4223835 | bench/test_fit_photo.py; later 31da49d, b49be93, e422383 | yes | claude/audit-02-bench-form |  |
| CC-02 | P1 | fixed | e1043372 | cad/test_quality.py, cad/test_heads.py | yes | claude/audit-05-cad-core |  |
| CC-03 | P1 | fixed | a1b64c85 | cad/test_quality.py, cad/test_row_head.py, cad/test_heads.py, cad/test_shank_designs.py | yes | claude/audit-05-cad-core |  |
| CC-04 | P1 | fixed | 6158204b | cad/test_heads.py, cad/test_pave_field.py | yes | claude/audit-05-cad-core |  |
| CC-05 | P1 | fixed | a3e902d7 | cad/test_row_head.py | yes | claude/audit-05-cad-core |  |
| CC-06 | P1 | fixed | 69cdbdb3 | bench/test_in_solid.py, test_jeweller.py | yes | claude/audit-05-cad-core |  |
| CS-04 | P1 | fixed | 4e81bfc7 | bench/test_sign_off_complete.py test_a_sign_off_with_no_photo_count_is_refused_even_with_no_stones_listed | yes | claude/audit-04-castable |  |
| CS-05 | P1 | fixed | 3a65d077 | bench/test_sign_off_written.py test_a_wall_under_what_a_casting_service_takes_is_noted (a note; the 0.18 fail floor is kept) | yes | claude/audit-04-castable |  |
| CS-06 | P1 | fixed | 23fbe16a | bench/test_sign_off_written.py test_a_slit_inside_one_casting_that_metal_would_fill_is_noted (a note, not a refusal) | yes | claude/audit-04-castable |  |
| CS-07 | P1 | partly | e1043372 | cad/test_heads.py | yes | claude/audit-04-castable | Re-test: 14 of 95 claw heads failed the turn bar. A faceted head is now built finer (passing heads unchanged); 3 still fail: trillion 4, 5 and 6 mm (5.6 deg on the lower rail, not moved by finer tessellation). The bar is not loosened. Owner: findings |
| CS-08 | P1 | fixed | 234a118d | bench/test_sign_off_complete.py test_the_alloy_filed_is_the_alloy_weighed | yes | claude/audit-04-castable |  |
| FF-03 | P1 | fixed | ba7e0c14 | bench/test_general.py::test_the_body_comes_out_posed_and_sized | yes | claude/audit-06-cad-freeform |  |
| FF-04 | P1 | partly | 085dca02 | cad/test_freeform_function.py::test_the_fill_keeps_a_split_shank_open and 3 more | yes | claude/audit-06-cad-freeform | a split shank is kept open; the CB03 shoulder is still refused. Owner: freeform |
| FF-05 | P1 | partly | 168eb827 | cad/test_freeform.py::test_a_wire_lattice_keeps_its_openings; cad/test_freeform_function.py::test_a_round_wire_shank_that_meets_the_floor_is_not_squared | yes | claude/audit-06-cad-freeform | lattice and round wire kept; rg193 and rg154 are still refused. Owner: freeform |
| FF-06 | P1 | partly | f7bc8793 | cad/test_freeform.py | yes | claude/audit-06-cad-freeform | draft mode only; a delivered build still takes minutes. Owner: freeform |
| FF-07 | P1 | fixed | 2de2ee81 | bench/test_general.py::test_the_body_comes_out_posed_and_sized, ::test_a_pendant_gets_its_bail, ::test_a_closed_opening_is_named_and_a_kept_one_is_not | yes | claude/audit-06-cad-freeform |  |
| JB-01 | P1 | fixed | 969e8e72 | test_handed_over::test_the_agents_build_goes_on_after_a_lost_run_and_pays_nothing_twice | yes | claude/audit-09-job |  |
| JB-02 | P1 | fixed | 8e44891c | test_handed_over::test_a_handed_over_folder_is_a_delivery_the_app_sells | yes | claude/audit-09-job |  |
| JB-03 | P1 | partly | 8124df01 | test_handed_over::test_the_order_goes_in_as_the_customer_left_it | yes | claude/audit-09-job | Re-test: the app offers 21k and 22k in white and rose; the agent order has no such alloy, so such a job is never delivered. Refuse at intake or deliver yellow with a note: the founder decides. Owner: founder |
| JB-04 | P1 | fixed | d026f5eb | test_jeweller: a change round starts from the accepted piece; test_handed_over: what moved is measured against the accepted STL | yes | claude/audit-09-job | no real model run yet |
| JB-05 | P1 | fixed | f451df5e | test_handed_over.py, test_jeweller.py | yes | claude/night-findings | late pictures stop and keep the STL; no timed live run (needs a key) |
| JB-06 | P1 | fixed | f1d06baf | test_handed_over::test_a_job_that_did_not_deliver_is_never_a_refusal_to_the_customer | yes | claude/audit-09-job |  |
| JB-07 | P1 | partly | 6b5ec8c | test_preflight.py, test_contract.py | yes | claude/night-findings | the runner tries the sandbox before money is spent; no workflow was run (no leave): proven at the switch |
| PC-01 | P1 | fixed | ae756441 | tools/test_sign_record.py | yes | claude/audit-14-pieces |  |
| PC-02 | P1 | fixed | 514b3a8b | tools/test_sign_record.py, tools/test_bench_exam.py; pieces must be signed and read again | yes | claude/audit-14-pieces |  |
| PC-03 | P1 | fixed | 2b1c3cfe | test_bench_finished.py | yes | claude/audit-14-pieces |  |
| PC-04 | P1 | open | f24d4f80 | tools/test_bench_exam.py | yes | claude/audit-14-pieces | CB build scripts are brand data and never go into git: needs a private store. Owner: founder |
| PC-05 | P1 | partly | 6b5ec8c | bench/test_own_photo.py | yes | claude/night-findings | new builds and 11 hand builds refuse another photo; rehearsal_r1, r4 and sunflower cannot be bound, and hand pieces keep their clicked constants (rewriting them changes signed shapes). Owner: findings |
| PS-01 | P1 | fixed | f7eab5e4 | bench/test_pave.py::test_a_clicked_stone_moved_past_what_it_gives_is_a_problem | yes | claude/audit-03-photo-stones |  |
| PS-02 | P1 | fixed | f7eab5e4 | bench/test_pave.py::test_a_clicked_stone_left_out_is_a_problem | yes | claude/audit-03-photo-stones |  |
| PS-03 | P1 | fixed | ffd6d4e9 | bench/test_flat_camera.py, test_link_cameras.py (also 96b504d2, 55283e15, b1e47941, ffd6d4e9) | yes | claude/audit-03-photo-stones |  |
| RJ-01 | P1 | waits for the founder | ee4e3910 | test_handed_over.py, test_render.py, test_render_schedule.py, test_render_inlays.py | yes | claude/audit-10-read-judge-render | needs a GPU host or a smaller approved picture set. Owner: founder |
| RJ-02 | P1 | fixed | eda616c2 | test_render_inlays.py, test_handed_over.py, test_job.py | yes | claude/night-findings | pictures are drawn from the delivered STL |
| RJ-03 | P1 | partly | aeda194c | test_card_design_match.py | yes | claude/audit-10-read-judge-render | one judge (the card) on both paths, back views included; the underside is not among the delivered pictures, and no live reading was measured (needs a key). Owner: merge-b |
| RJ-04 | P1 | partly | 1730e877 | bench/test_judge_cases.py, bench/test_judging.py | yes | claude/audit-10-read-judge-render | coarse faults only; no fine faults, real photos or proportion check. Owner: merge-b |
| RJ-05 | P1 | fixed | bb006135 | test_reader_wire.py | yes | claude/audit-10-read-judge-render |  |
| RJ-06 | P1 | fixed | 2bb5d5fc | test_model_answer.py | yes | claude/audit-10-read-judge-render |  |
| SF-01 | P1 | fixed | 4383e73f | test_bench_words.py; test_bench_signet.py (order and sign-off refuse a wrong letter) | yes | claude/audit-11-surface |  |
| SF-02 | P1 | partly | 98494387 | bench/test_detail.py | yes | claude/audit-11-surface | flat cut work only; reads nothing on relief or pierced metal. Owner: merge-d |
| SF-03 | P1 | fixed | 82a10b99 | test_fine_detail.py test_a_word_with_no_strokes_keeps_the_input | yes | claude/audit-11-surface |  |
| SP-03 | P1 | fixed | 523f5ba1 | test_surface_pave.py::girdles_clear_on_a_dome | yes | claude/audit-08-seats-pave |  |
| SP-04 | P1 | fixed | 743a2e3a | test_pave_groups.py::test_count_refit_never_moves_a_stone_against_the_count | yes | claude/audit-08-seats-pave |  |
| SP-05 | P1 | fixed | 072b2b39 | test_seat_fit.py, test_single_seats.py, test_job.py | yes | claude/audit-08-seats-pave |  |
| TD-02 | P1 | fixed | 8c17eb0d | tools/test_bench_exam.py | yes | claude/audit-12-tools-docs |  |
| TD-03 | P1 | fixed | 9362f757 | tools/test_proof_score.py | yes | claude/audit-12-tools-docs |  |
| TD-04 | P1 | fixed | b7e9cce8 | tools/test_bench_exam.py | yes | claude/audit-12-tools-docs |  |
| TD-06 | P1 | fixed | 089ec674 | test_jeweller_play.py, tools/test_proof_jobs.py | yes | claude/audit-12-tools-docs |  |
| TD-08 | P1 | partly | — | tools/test_gate_rules.py, tools/test_ci_shards.py | no code change | claude/audit-12-tools-docs | both green now; CI stays red on the known reds. Owner: reds |
| WB-01 | P1 | fixed | 5fa1d1cf | web/tests/agent.spec.ts, test_agent_shapes.py | web test, not run | claude/audit-13-web |  |
| WB-02 | P1 | fixed | 41ba737a | web/tests/contract.spec.ts, pages.spec.ts | web test, not run | claude/audit-13-web |  |
| WB-03 | P1 | fixed | 81a4d715 | web/tests/contract.spec.ts, phone.spec.ts | web test, not run | claude/audit-13-web |  |
| WB-04 | P1 | partly | 52267643 | — | no python test | claude/audit-13-web | anklet done; brooch, cufflinks, tie bar wait for engine/pieces.py rows. Owner: reds |
| WN-02 | P1 | fixed | 74eacac0 | cad/test_bracelet_chain.py a_chain_bracelet_is_signed_off | yes | claude/audit-07-cad-worn |  |
| WN-03 | P1 | fixed | 4c982eea | cad/test_bracelet_line.py | yes | claude/audit-07-cad-worn |  |
| WN-04 | P1 | fixed | 8408bcc6 | bench/test_brooch_signoff.py; later: the app has no brooch category, pieces.py row or width field (web/, parked) | yes | claude/audit-07-cad-worn |  |
| WN-05 | P1 | fixed | 4594185c | cad/test_locket.py | yes | claude/audit-07-cad-worn |  |
| WN-06 | P1 | fixed | a9d91178 | cad/test_earrings.py | yes | claude/audit-07-cad-worn |  |
| AG-06 | P2 | fixed | a6a901f7 | test_jeweller.py | yes | claude/audit-01-agent |  |
| AG-07 | P2 | fixed | 14f1fdc6 | test_jeweller.py | yes | claude/night-findings | broke on re-test (bench.standard crashed inside the walls), mended |
| AG-08 | P2 | fixed | 3204093b | test_jeweller.py | yes | claude/audit-01-agent |  |
| AG-09 | P2 | fixed | 66cfa292 | test_jeweller.py | yes | claude/audit-01-agent |  |
| AG-10 | P2 | fixed | 15d25c4d | test_jeweller.py | yes | claude/audit-01-agent |  |
| AG-12 | P2 | fixed | — | bench/test_looks.py | no code change | claude/audit-01-agent | the mended file is the test |
| AG-13 | P2 | fixed | 5267dece | test_jeweller_models.py | no python test | claude/audit-01-agent |  |
| AG-14 | P2 | fixed | 0b224605 | test_jeweller.py | yes | claude/audit-01-agent |  |
| BF-02 | P2 | fixed | 301793f2 | bench/test_heads.py | yes | claude/audit-02-bench-form |  |
| BF-05 | P2 | fixed | 0b2b8941 | test_bench_form.py | yes | claude/audit-02-bench-form |  |
| BF-06 | P2 | fixed | 52980bee | test_bench_heightmap.py | yes | claude/audit-02-bench-form |  |
| BF-07 | P2 | fixed | 42bbd37a | bench/test_break_through.py | yes | claude/audit-02-bench-form |  |
| BF-08 | P2 | fixed | 606c164b | test_bench_cluster.py | yes | claude/audit-02-bench-form |  |
| CC-07 | P2 | fixed | 580b0d19 | cad/test_row_head.py, cad/test_heads.py | yes | claude/audit-05-cad-core |  |
| CC-08 | P2 | fixed | 6ecc2dfc | cad/test_heads.py, cad/test_pave_field.py | yes | claude/audit-05-cad-core |  |
| CC-09 | P2 | fixed | 580b0d19 | cad/test_heads.py, cad/test_row_head.py, cad/test_pave_field.py | yes | claude/audit-05-cad-core |  |
| CC-10 | P2 | fixed | e1043372 | cad/test_heads.py | no code change | claude/audit-05-cad-core | its tests pass on the tip |
| CC-11 | P2 | fixed | 58c12e43 | cad/test_reading_heads.py | yes | claude/audit-05-cad-core |  |
| CS-09 | P2 | fixed | 73b5cc8d | bench/test_sign_off_written.py test_the_weight_the_files_state_is_checked_against_the_stl | yes | claude/audit-04-castable |  |
| CS-10 | P2 | fixed | 959ba1bf | bench/test_sign_off_written.py test_a_gold_nobody_makes_is_refused_when_the_order_is_taken | yes | claude/audit-04-castable |  |
| CS-11 | P2 | fixed | 3a65d077 | bench/test_sign_off_complete.py test_soft_gold_is_told_to_the_factory | yes | claude/audit-04-castable |  |
| CS-12 | P2 | fixed | 4a158164 | bench/test_sign_off_complete.py test_castability_is_judged_on_the_written_file_not_the_built_mesh | yes | claude/audit-04-castable |  |
| CS-13 | P2 | fixed | 99f515de | bench/test_sign_off_written.py test_a_flat_thin_sheet_is_not_called_lumpy | yes | claude/audit-04-castable |  |
| CS-14 | P2 | fixed | 36734efa | test_lighten.py test_engine_vents_are_2mm_or_the_back_is_open (sculpt.py changed too, its own tests green) | yes | claude/audit-04-castable |  |
| FF-08 | P2 | fixed | e28423d9 | cad/test_freeform_piece.py::test_the_order_reaches_the_general_body | yes | claude/audit-06-cad-freeform |  |
| FF-09 | P2 | open | — | — | no code change | claude/audit-06-cad-freeform | not worth it: star, open swirl and wire are one-photo builders; a curve read from the outline is bench.start. Owner: freeform |
| FF-10 | P2 | fixed | b5efbd98 | tools/test_freeform_bench.py | yes | claude/night-findings | broke on re-test (a castability fail read "solid"), mended |
| JB-08 | P2 | fixed | 055c625a | test_contract.py, 'Checking the piece' once the agent has handed over | yes | claude/audit-09-job |  |
| JB-09 | P2 | fixed | 6cd6e67c | test_handed_over.py, field_report on what the app keeps of a delivery | yes | claude/audit-09-job |  |
| JB-10 | P2 | fixed | 969e8e72 | test_handed_over.py, run_stage to done with a scripted model and the real delivery | yes | claude/audit-09-job |  |
| JB-11 | P2 | waits for the switch | — | — | no code change | claude/audit-09-job | waits for the switch: no deletion without the founder's yes |
| PC-06 | P2 | fixed | 6b5ec8c | bench/test_solids.py | yes | claude/night-findings | one crumb limit and spline in bench.solids; signed pieces keep their own lofts |
| PC-07 | P2 | fixed | cda2c27f | bench/test_solids.py; rehearsal_r2's cut pearl stays, named in its notes (cda2c27) | yes | claude/audit-14-pieces |  |
| PC-08 | P2 | fixed | bb737fb0 | test_wires_example.py | yes | claude/audit-14-pieces |  |
| PC-09 | P2 | fixed | f24d4f80 | tools/test_bench_exam.py; the old verdict is marked and is no yes; a new reading taken on pictures() cannot be detected | yes | claude/audit-14-pieces |  |
| PC-10 | P2 | fixed | ef801ce3 | test_detail_metrics.py; a coarse-curve crease reads faceting not proven; chamfers pass | yes | claude/audit-14-pieces |  |
| PC-11 | P2 | fixed | 32de4126 | bench/test_check_cache.py; the lighten step is not kept; a large piece keeps about 108 MB | yes | claude/audit-14-pieces |  |
| PS-04 | P2 | fixed | 96b504d2 | bench/test_flat_camera.py | yes | claude/audit-03-photo-stones |  |
| PS-05 | P2 | fixed | fee240f6 | bench/test_stones_on_photo.py::test_rows_with_bare_gold_round_them | yes | claude/audit-03-photo-stones |  |
| PS-06 | P2 | fixed | 951f1cc2 | bench/test_pave.py::test_a_seen_size_far_outside_the_fields_sizes_is_refused | yes | claude/audit-03-photo-stones |  |
| PS-07 | P2 | fixed | 5a60ebc5 | bench/test_pave.py::test_every_stone_the_photo_does_not_show_is_named | yes | claude/audit-03-photo-stones |  |
| PS-08 | P2 | fixed | eb0c2b64 | bench/test_start.py, bench/test_stones_on_photo.py, bench/test_sign_off_complete.py | yes | claude/audit-03-photo-stones |  |
| PS-09 | P2 | fixed | e24accbb | bench/test_camera.py::test_a_camera_that_does_not_fit_the_outline_is_refused | yes | claude/audit-03-photo-stones |  |
| PS-10 | P2 | fixed | 40df6ee8 | bench/test_pave.py (the fill=False test now runs) | no code change | claude/audit-03-photo-stones |  |
| PS-11 | P2 | open | f9de1300 | — | no python test | claude/audit-03-photo-stones | not worth it: find_stones feeds lay='centres', which keeps graded rows. Owner: merge-d |
| RJ-07 | P2 | fixed | 4d4efd79 | bench/test_judging.py | yes | claude/audit-10-read-judge-render |  |
| RJ-08 | P2 | fixed | a383e6ea | test_render_check.py | yes | claude/audit-10-read-judge-render |  |
| RJ-09 | P2 | fixed | 35f063e4 | test_upright.py | yes | claude/audit-10-read-judge-render |  |
| RJ-10 | P2 | fixed | fd5843e0 | test_render_judge.py | yes | claude/audit-10-read-judge-render |  |
| SF-04 | P2 | fixed | 8882769f | test_fine_detail.py test_a_refused_layer_keeps_the_input; test_texture_geometry.py | yes | claude/audit-11-surface |  |
| SF-05 | P2 | fixed | c8a12662 | test_texture.py | yes | claude/audit-11-surface |  |
| SF-06 | P2 | fixed | ad198fed | test_bench_relief.py test_a_sunk_level_deeper_than_the_metal_is_not_grown_out_of_the_back | yes | claude/audit-11-surface |  |
| SF-07 | P2 | fixed | 0e405cfa | test_bench_relief.py test_building_a_relief_says_what_may_not_cast | yes | claude/audit-11-surface |  |
| SF-08 | P2 | fixed | dd669b1c | test_bench_chase.py test_a_groove_is_found_in_every_metal_colour | yes | claude/audit-11-surface |  |
| SF-09 | P2 | fixed | 6be50017 | test_fine_detail.py test_what_the_reading_does_not_list_stays | yes | claude/audit-11-surface |  |
| SP-06 | P2 | fixed | 12c539e2 | test_inlays_claws.py::cuts_are_never_swapped_silently | yes | claude/audit-08-seats-pave |  |
| SP-07 | P2 | fixed | 08460fe6 | test_wedge_cut.py, test_lattice.py (wedge checked by narrowing its seat 40 %) | no code change | claude/audit-08-seats-pave |  |
| SP-08 | P2 | fixed | 139b9d92 | test_surface_pave.py::girdles_clear_on_a_dome | yes | claude/audit-08-seats-pave |  |
| SP-09 | P2 | partly | 911a3b6d | test_pave_groups.py | yes | claude/audit-08-seats-pave | the agent gate is applied; the job pave does not pass the hold rule in every case. Owner: merge-b |
| SP-10 | P2 | waits for the switch | 6b1e9a94 | no test: the module and its test are removed | NO | claude/audit-08-seats-pave | waits for the switch: the removal was reverted, engine/petals.py stays until then |
| SP-11 | P2 | fixed | 000b054e | test_pave_args.py::test_a_failed_bore_search_is_not_swallowed | yes | claude/audit-08-seats-pave |  |
| TD-05 | P2 | fixed | 207f70bd | tools/test_bench_exam.py | yes | claude/audit-12-tools-docs |  |
| TD-07 | P2 | fixed | a6677c53 | tools/test_photo_bank.py, tools/test_proof_score.py | yes | claude/audit-12-tools-docs |  |
| TD-09 | P2 | fixed | — | tools/test_docs_current.py | yes | claude/audit-12-tools-docs | test added |
| TD-10 | P2 | fixed | ab10d6dc | tools/test_docs_current.py | yes | claude/audit-12-tools-docs | test added |
| TD-12 | P2 | fixed | 064bc4f2 | tools/test_knowledge_agrees.py | yes | claude/audit-12-tools-docs |  |
| TD-14 | P2 | fixed | 8a710e13 | tools/test_knowledge_agrees.py, test_synth.py | yes | claude/audit-12-tools-docs |  |
| WB-05 | P2 | fixed | 1f8b3e37 | web/tests/pages.spec.ts | web test, not run | claude/audit-13-web |  |
| WB-06 | P2 | fixed | 62a9b208 | web/tests/pages.spec.ts | web test, not run | claude/audit-13-web |  |
| WB-07 | P2 | fixed | 5fa1d1cf | web/tests/agent.spec.ts; the engine records each change since eea6d46 (slice 01) | web test, not run | claude/audit-13-web |  |
| WB-08 | P2 | fixed | 868c80a9 | web/tests/phone.spec.ts, pages.spec.ts, web/tests/mobile.spec.ts | web test, not run | claude/audit-13-web |  |
| WB-09 | P2 | waits for the founder |  |  |  |  | the founder decides |
| WN-07 | P2 | fixed | 1ce5d27d | test_bench_brief.py | yes | claude/audit-07-cad-worn |  |
| WN-08 | P2 | fixed | 1ce5d27d | test_bench_brief.py | yes | claude/audit-07-cad-worn |  |
| AG-11 | P3 | fixed | 5267dece | test_jeweller.py |  | claude/night-findings | --hide on the command line |
| AG-15 | P3 | fixed | 5267dece | test_jeweller.py | yes | claude/audit-01-agent |  |
| CS-15 | P3 | fixed | 3f887627 | tools/test_knowledge_all.py check_printers (validate.py refuses another machine's row unless the note names it, and an xy_um outside its row); d3324b98 had removed the two citations | yes | claude/audit-04-castable |  |
| CS-16 | P3 | partly | a7967a99 | test_export.py | yes | claude/audit-04-castable | quality reads the castability result and machines its field, so they cannot simply run beside it; sign-off time does not threaten the hour (the finding says so). Owner: findings, left |
| FF-11 | P3 | fixed | 9777a7ca | cad/test_no_silent.py::test_a_cuff_opens_at_the_head_by_what_was_asked | yes | claude/audit-06-cad-freeform |  |
| FF-12 | P3 | fixed | 31220119 | cad/test_no_silent.py::test_an_open_milgrain_run_is_one_piece | yes | claude/audit-06-cad-freeform |  |
| PC-12 | P3 | fixed | 6cabf4ba | tools/test_sign_record.py | yes | claude/night-findings | broke on re-test (a card with no round was written), mended |
| PC-13 | P3 | open | d3970948 | — | no code change | claude/audit-14-pieces | no longer applies: HANDOVER has no typed row of piece counts |
| RJ-11 | P3 | fixed | 80646b5d | tools/test_render_setup.py | yes | claude/audit-10-read-judge-render |  |
| SF-10 | P3 | open | f85452a1 | test_finish.py, test_detail_reading.py | no code change | claude/audit-11-surface | not worth it: a limit of the retired mesh polish the agent does not reach |
| TD-11 | P3 | fixed | dbc60e95 | tools/test_docs_current.py | yes | claude/audit-12-tools-docs | test added |
| TD-13 | P3 | fixed | c1099725 | tools/test_knowledge_agrees.py | yes | claude/audit-12-tools-docs |  |
| TD-15 | P3 | fixed | d67078ac | tools/test_knowledge_agrees.py | yes | claude/audit-12-tools-docs |  |
| TD-16 | P3 | open | — | — | no code change | claude/audit-12-tools-docs | waits for the switch: retired tools are deleted with it |
| WB-10 | P3 | fixed | 744e341b | web/tests/phone.spec.ts, web/tests/flow.spec.ts | web test, not run | claude/audit-13-web |  |
| WB-11 | P3 | fixed | 6a2dfa8a | web/tests/flow.spec.ts | web test, not run | claude/audit-13-web |  |
| WN-09 | P3 | open | d12498fb | — | no code change | claude/audit-07-cad-worn | not worth it: the old mesh path, lead agreed to leave it. Owner: merge-a |
