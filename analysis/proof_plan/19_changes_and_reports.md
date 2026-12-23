# Brief 19: Customer changes, casting reports, and the leftovers of the job flow

**Why:** a customer who asks for a "thinner band" or a "bigger flower" is told that the change was not made: honest, but
not the product. A customer's casting report ends in an error, and its workflow would publish the customer's file.

**Do, in this order:**
1. **Casting reports are safe first.** `.github/workflows/field-report.yml` uploads `fr/` as an artifact and publishes
   the suite item. With a customer's STL in it, that is public. Remove both. Do not run the workflow.
2. Then make a report work: `engine/field_report.py` reads the order through `GET $ENGINE_APP_URL/api/engine/reports/<id>`
   with the secret (`web/lib/reports.ts`), not a public release. `size_wrong` must hold for every kind of piece, not only
   `ring_id`; without a measurement the answer is "not measured", never "in tolerance".
3. **Design changes.** New `engine/changes.py`: a strict parser from the customer's words to an edit of the reading or of
   the design intent; what it cannot read is answered "not made". `run_job` takes `changes`
   (`contract.run_job_takes('changes')` switches the contract over by itself). A change counts as made only when a
   measurement of the built piece against the unedited one shows it. Start with band width and thickness, element size,
   stone size and count, metal height. A thinner band often has no effect today: `recommend.shank_params` takes the width
   from the archetype.
4. A judge that is unreachable inside `cad_geometry` is asked again; it is not a failed design. Test `stage_build` with a
   fake live client that fails first.
5. `engine/escalate.py`: a part that cannot be repaired is dropped and the result is reported as a pass
   (`repair_by_parts`, ~756): it must fail. `wants_lattice` matches "flower" as a substring (~316). `replaces_ring` lacks
   `channel_band` (~590), `main_path_regions` lacks `pave_dome` (~621). Sampling at ~402 and ~436 has no seed.
6. The remaining findings ORCH-26, NOTESA-03, STONES-10, STONES-23, SURFACE-22, SURFACE-23: details in
   `analysis/audit_2026-12-21/packages/G.md`. For each one: still true on the joined code? Then fix it with a test.
7. Credit cap: `tools/complex_multiview.py`, `tools/inlays_hidden.py`, `tools/multipart_bench.py` count `.started.json`.

Owns: new `engine/changes.py`, `engine/field_report.py`, `.github/workflows/field-report.yml`, `engine/escalate.py`.
Not yours: bangle size (brief 03), kill time of the launch gate (brief 13), back openings of heavy shapes (brief 02).

**Ends when** ten written wishes (made, partly made, impossible, nonsense, two at once) each give the right piece and the
right answer offline, a casting report runs end to end against a fake shop without publishing anything, and every point
of 5 to 7 has a test that fails on the old code.
