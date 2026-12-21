# Package B: Stones and seats

21 items: 2 P0, 9 P1, 9 P2, 1 P3

## DOCS-01 (P0, bug, CONFIRMED) Stone-in-place burnout/investment/cooling instructions are computed but never reach the factory files

- **Where:** `engine/stone_policy.py:506`
- **Evidence:** construction_rules('cz','round',6.5,18,'prong') run: cast_in_place True, factory_steps include 'burnout ≤ 630 °C', 'stone-in-place investment', 'slow cool, no hot quench'. The dict keys `casting` and `deliverables` are not read by export.py or job.py (grep for burnout/630/deliverables: no hit on main, #334, #385, #386). The PDF only shows 'Set in wax: yes' (export.py:444) and the Notes line '... cast in place' (job.py:1858-1865, export.py:770). Default stone_type is cz. knowledge/expert/stone_types/README.md §1 says the engine writes these on the spec sheet.
- **Effect:** A factory gets resin with seats for stones-in-wax and no low-temperature schedule; knowledge CIP-024 says the standard 740-750 °C burnout destroys the stones.
- **Fix:** In job.py collect every chosen option's rules['casting'] and rules['deliverables']['spec_sheet'/'factory_steps'] into meta['casting']; export.spec_sheet prints a boxed 'STONE-IN-PLACE CASTING' block (max burnout, max flask, investment, resin note, cooling, steps) and the manifest carries it. When rows mix, use the strictest (lowest) limits. Self-check: a cz job's PDF text and manifest contain '630' and 'stone-in-place'. Until done, job fails delivery if any row is cast_in_place and meta lacks the block.
- **In #334:** . **Effort:** S

## STONES-01 (P0, bug, CONFIRMED) Round centre, halo and single seats are cut only 0.13 D deep: the culet has no room and the stone cannot go down

- **Where:** `engine/job.py:1060`
- **Evidence:** probes/st_a.py: seat_only(d, frame, girdle_height(d)) cut in a solid block, gem_mesh ^ metal = 4.6 % (1.2 mm), 4.9 % (3.0), 5.0 % (4.0), 5.1 % (6.5) of the stone. At 6.5 mm the hole ends at -0.845 mm, the culet is at -2.07 mm below the seat plane. With depth = 0.45 D the overlap is 0.2 % (the cone bearing). Same call at job.py:1003 (halo ring), complex_seats.py:338 (single domes), pipeline.py:248. round_seat_cutter (seats.py:275) ends the bore at max(depth, cone depth + 0.01). Fancy cuts are fine (fancy_seat removes the whole pavilion). A hollow basket under the head hides it; a solid AI head or band does not.
- **Effect:** The setter cannot seat the stone: it stands about 0.19 D proud (1.2 mm on a 6.5 mm stone) until the setter drills it out. The gems in the 3DM/renders are drawn at the right height, inside metal.
- **Fix:** In seats.seat_only set depth = max(depth, stone_d/2*tan(radians(pavilion_deg)) - girdle_height(stone_d, pavilion_deg=pavilion_deg) + 0.10) before building the cutter (non cast-in-place branch), so all 4 callers are fixed at once. Self-check in test_seats.py: seat_only for d in 1.2, 3, 6.5 in a solid 20x20x10 block, gem_mesh ^ metal < 0.5 % of the gem and no metal within 0.4 D of the axis above the culet. Re-run step_seats' thin_area guard: a deeper seat can now thin a low head and pick the next size or raise the head.
- **In #334:** . **Effort:** S

## DOCS-02 (P1, bug, CONFIRMED) snap_stone enlarges small fancy stones 1.5x-5x to the smallest calibrated size

- **Where:** `engine/recommend.py:146`
- **Evidence:** Run of snap_stone: princess 2.0 mm → 4.0x4.0, cushion 2.0 → 6x4, emerald 1.5 → 5x3, marquise 1.2 → 4x2, heart 2.0 → 5x5, oval 1.5 → 5x3, oval 2.0 → 5x3, pear 1.8 → 5x3. calibrated_table (recommend.py:124) has no lower bound for nearest-width match. Callers: stone_size → recommend.py:622; job.py:890 _snap_lw. #334 has the same code.
- **Effect:** Accent/side fancy stones read at 1-2 mm are built as 4-6 mm stones: wrong design, wrong stone order, seats overlapping.
- **Fix:** In snap_stone, if width < 0.9 * min calibrated width of that shape (same for > 1.1 * max), do not snap: keep the read width rounded to 0.1 and the table's median L:W ratio for that shape, set a flag 'non-calibrated'. Add a test for each shape at 1.5 and 2.0 mm.
- **In #334:** . **Effort:** S

## DOCS-03 (P1, bug, CONFIRMED) Prong rules disagree: the CAD path gives an 8-9 mm stone a 1.08 mm prong, under the knowledge table's 1.2

- **Where:** `engine/seats.py:125` (also reported as KNOWDATA-02)
- **Evidence:** Run: prong_diameter(6.5), (8.1), (9.3) all 1.08 (clamp 0.85-1.08); engine/cad/heads.py prong_d uses it. bench_setting/engine_defaults.yaml: 0.20×stone ≤8 mm, ≥1.2 for about 2 ct. recommend.prong_d (recommend.py:360-372) uses 0.13×w with a 1.2 minimum only above 8.0 mm. The YAML is loaded by no code (also bead diameter: YAML 0.4×stone vs seats 0.5×stone).
- **Effect:** Thin claws on large centre stones; recommendation and built geometry differ.
- **Fix:** Make seats.prong_diameter the only rule, with max(1.2, 0.15×d) above 8 mm (or record in the YAML that designer files justify 1.08), call it from recommend.prong_d and cad/heads, load the constants from the YAML. Test 8.1 mm ≥ 1.2 on both paths.
- **In #334:** . **Effort:** S

## JUDGE-03 (P1, bug, CONFIRMED) 21k/22k orders almost double the band thickness of pave, openwork and wide rings

- **Where:** `engine/recommend.py:664`
- **Evidence:** recommend() on recorded readings: H6 and H1 pave shank 18k 1.20 mm -> 21k 2.15 -> 22k 2.35; sunflower openwork 1.40 -> 2.15 -> 2.35; scrollband 1.58 -> 2.15 -> 2.35; thin family correct (1.0 -> 1.25 -> 1.40). Every family except "thin" gets the classic 1.7 mm part, whose 21k/22k floor is 2.15/2.35. test_karat_and_metal tests a solitaire only.
- **Effect:** A 22k customer gets a visibly thicker band than the photo and pays for about twice the band gold; contradicts the module's own rule "never thicken beyond them".
- **Fix:** Scale the family's own 18k value by the karat multiplier (or add part keys for pave/openwork/wide shanks). Test every family at 21k and 22k.
- **In #334:** . **Effort:** S

## JUDGE-04 (P1, bug, CONFIRMED) Green garnet (tsavorite/demantoid) is approved for casting in place

- **Where:** `engine/stone_policy.py:354`
- **Evidence:** options_for(green 1.5 mm pave) offers garnet with cast_in_place "all"; construction_rules("garnet", ...) returns cast_in_place True and has no stone-colour argument. The repo's own rules.csv CIP-075 says tsavorite/demantoid suitable = 0, and the garnet entry's cons say "set after casting". test_stone_policy.check_founder_verdicts has no garnet row.
- **Effect:** The factory is told to cast heat-sensitive green garnets inside the flask; the stones are ruined. Spec sheet and seats both follow the wrong mode.
- **Fix:** Pass the stone colour into construction_rules/_cip_decision and refuse cast-in-place for green garnet; add the test row.
- **In #334:** . **Effort:** S

## STONES-04 (P1, bug, CONFIRMED) prong_head's prong height is a fixed 0.8 mm: from about 6 mm the claw tips end under the girdle and hold nothing

- **Where:** `engine/seats.py:465`
- **Evidence:** probes/st_b.py, tip above the girdle top: +0.52 (2 mm), +0.37 (3), +0.23 (4), +0.09 (5), -0.12 (6.5), -0.34 (8), -0.62 (10). Metal over the girdle inside the stone outline: 0.001 mm3 at 5 mm, 0 from 6.5 mm. RULES['prong_height'] is absolute; tests stop at 3.5 mm. Callers: seats.halo_head (645), petals.py:356, pipeline.py:244, inlays.py:1159, synth.py:460/504. #334 cad/heads.retainer_top scales the tip (0.35 + d/2 of the prong above the girdle top), CAD path only.
- **Effect:** A 1 ct centre in a pipeline/halo head falls out; synth training/eval pieces with large stones are wrong too.
- **Fix:** In prong_head and cluster_head: prong_height = max(prong_height, girdle_top(stone_d, pavilion_deg) + 0.35 + prong_d/2) for the seat-plane datum used there (reuse the heads.retainer_top rule). Self-check: for d in 2..10 the metal over the girdle top inside the outline is > 0 for every claw and tip height >= 0.35 mm.
- **In #334:** True. **Effort:** S

## STONES-05 (P1, upgrade, CONFIRMED) SPEED: project_all inside region_shell is 72 % of a pave field on a 1.9 M-face mesh; the boolean is not the bottleneck

- **Where:** `engine/surface_fit.py:291`
- **Evidence:** probes/st_sp.py (1 thread, one 1.2 mm field of 42-43 stones on a ring): 1.898 M faces: surface_pave 56.2 s, of which project_all 40.6 s; apply (union/subtract + decompose + trimesh) 15.3 s; SurfaceRegion 0.9 s. The same field on 249 k faces: 14.5 s, project_all 4.5 s; apply 4.2 s. probes/st_misc.py: raw manifold3d batch_boolean of 20 cutters on 2.0 M faces 2.06 s whole, 0.44 s on a local split block (split 2.05 s); simplify(0.003) takes 2.0 M to 79 k faces in 2.4 s and the boolean is then 0.09 s (smooth torus; a detailed ring keeps more).
- **Effect:** step_seats repeats this for every field and every guard round (STONES-06), which is how CB04 reached 2,737 s against a 30-minute limit.
- **Fix:** (1) At the start of job.step_seats, simplify the solid once: seats.trimesh_to_manifold(mesh).simplify(0.003), then complex_seats.budget(mesh, 600_000); keep the original only if budget() cannot hold the genus. Today budget() is called only inside finish() (complex_seats.py:509), never on the input. seat_detect face indices must be re-mapped (parts._remap or nearest-centroid). (2) In surface_pave._shell_patch, remesh the region patch to a 0.10-0.12 mm edge before project_all, so cost follows area and not AI density. Self-check: same stone count and skin p50 within 0.03 mm on CB04 and CB21, surface_pave < 15 s per field at 1.9 M input faces.
- **In #334:** . **Effort:** M

## STONES-06 (P1, upgrade, TRACED) SPEED: build() repeats whole-piece work: every guard round re-paves the field, re-cuts everything, re-finishes and re-runs castability

- **Where:** `engine/complex_seats.py:734`
- **Evidence:** complex_seats.py: sp.apply on the full mesh at 856, once per field at 860, 871, 789 (each guard round), 911; _castability_guard runs C.analyse before (745) and after finish (748) for up to 2 rounds, is called twice (875, 916); _scoop_guard adds two more (693, 704). fit_count also paves every group twice (821). probes/st_time.py: castability.analyse on a plain torus is 22.1 s at 249 k faces and 22.9 s at 998 k (cost does not depend on faces), finish 1.8 / 3.5 s. analysis/LAUNCH_GATE.md l.104 blames the same loop: CB04 3885 s, 'mostly the castability guard re-running surface_pave for the fields it closes'.
- **Effect:** Up to about 8 castability runs (3 min on a plain torus, more on a real ring) plus 3-5 full re-pavings per field at about 56 s each. This is the bulk of CB04's time.
- **Fix:** (a) surface_pave returns its per-stone cutters/cavities separately; closing a back swaps only those cavity cutters (no new front, projection or shells). (b) Split the solid once into a box round each field (bounds + 3 mm) and do guards, body counts and re-cuts on that block, union back at the end. (c) Run castability once on the input and once at the end; between rounds run only the failing sub-check on the block. (d) Test per-field severing with the block's body count. Self-check: CB04 same stones/skin report as before, step_seats < 300 s on 4 vCPU (log per-sub-step seconds in the report).
- **In #334:** . **Effort:** L

## STONES-08 (P1, bug, TRACED) Fancy and cabochon single stones get no seat at all, only a gem

- **Where:** `engine/complex_seats.py:340`
- **Evidence:** single_settings: shape == 'round' gets seat_only; every other shape goes to `gems.append(...)` with no cutter ('placed only'), its length guessed later from the width. seats.fancy_seat already cuts the full pavilion for every shape in FANCY_SHAPES and step_seats uses it for the centre. Root cause behind ORCH-01's stones without a seat.
- **Effect:** Side ovals, pears and marquises are delivered buried in the AI metal while the parts list says they are set.
- **Fix:** In single_settings: for shape in seats.FANCY_SHAPES build seats.fancy_seat(shape, L, d, frame, girdle_height(d), **kw) with L from the detected dome's length (seat_detect dome extents) and the dome's long axis as frame x; if L/W is unknown, row seat='not cut' and let stone_seats fail. Self-check: an oval dome in a synthetic block gives gem^metal < 2 %.
- **In #334:** . **Effort:** M

## STONES-09 (P1, bug, TRACED) Side, accent and eye stones found as domes are never seated by step_seats

- **Where:** `engine/job.py:1095`
- **Evidence:** step_seats passes complex_seats.build only groups with found == 'pave_fields' (`pave = [...]`, det_p.groups = pave), and its own loop `continue`s for everything but a single centre. The domes branch of build() (single_settings) is therefore unreachable from the job. Adds the cause and fix to ORCH-01.
- **Effect:** Three-stone, side-stone and eye stones have no seat in the delivered STL.
- **Fix:** Pass groups with found in ('pave_fields','domes') except the centre's own dome; build() already handles them. Do it with STONES-01 and STONES-08, else rounds are cut too shallow. Self-check: a three-stone synth piece ends with 3 seats, each gem^metal < 2 %.
- **In #334:** . **Effort:** S

## KNOWDATA-11 (P2, bug, TRACED) Setter-set casting data uses the 18k yellow flask range 600-650 C for every alloy, colour and section

- **Where:** `engine/stone_policy.py:532`
- **Evidence:** stone_policy.py:532 flask_c=(600,650) src alloy.au18y.flask for all non-CIP jobs; casting_rules.csv: au_heavy 427-538, au_fine 593-704, white gold 460-720 by section, 14k white 510-538. Related to DOCS-01 (these values do not reach factory files today), so fix before wiring DOCS-01.
- **Effect:** Once delivered to the caster: porosity on heavy or white-gold pieces.
- **Fix:** Choose by alloy colour/karat and max section: yellow thin(<0.5) 650, heavy(>1.2) 480-540; white per cast.flask.wg_*; 14k rose/white Argen rows. Self-check: table test per alloy/section against casting_rules.csv ids.
- **In #334:** . **Effort:** S

## NOTESB-05 (P2, bug, CONFIRMED) Radiant stones are snapped from the round table (7x5 becomes 5x5); wide baguettes are capped at 3 mm

- **Where:** `engine/recommend.py:162`
- **Evidence:** Probe recommend.snap_stone: radiant 5.0 -> 5x5, 7.0 -> 7x7 ('calibrated round size'); baguette 5.0 and 7.0 -> 6x3. calibrated_table has no radiant/asscher rows, so l.162 falls back to 'round' (L=W). Asscher square is fine; radiant is rectangular (cad/intent LENGTH_RATIO radiant 1.3). Separate from DOCS-02 (small-stone enlargement) and STONES-22 (depth).
- **Effect:** A rectangular radiant centre is built and listed as a square stone.
- **Fix:** snap_stone: if the shape has no table, return width=snap of width and length=width x intent.LENGTH_RATIO.get(shape,1) rounded to 0.5 (or use the emerald table for radiant); when width exceeds the table maximum by >15 % keep the measured size. Self-check: snap_stone('radiant',5)['length']>5; snap_stone('baguette',5)['width']>=4.5.
- **In #334:** . **Effort:** S

## STONES-11 (P2, bug, TRACED) meta['back'] = 'keep' is written but never read: later rounds reopen the back that severed the piece

- **Where:** `engine/complex_seats.py:866`
- **Evidence:** grep over engine/*.py: '"back"' appears only at complex_seats.py:866. The guard (776) and thin-plate rounds (901) call pave_settings without back=, so the default 'open' returns and the cavity can cut the thin neck again; no body count follows.
- **Effect:** A field closed because it broke the piece in two is opened again; the piece can end in two bodies or lose a part as a chip.
- **Fix:** In both rebuild calls pass back=st.meta.get('back','open'), and copy meta['back'] to the new setting inside pave_settings. Self-check: CB02-like tiles on a thin neck: body count unchanged after a forced guard round.
- **In #334:** . **Effort:** S

## STONES-14 (P2, bug, TRACED) Pave fields past the 12th, or under 2 d2 mm2, vanish without a word

- **Where:** `engine/complex_seats.py:299`
- **Evidence:** `for fi in group.get('fields', [])[:max_fields]` with max_fields=12, `if f.area_mm2 < 2*d*d: continue`, `except ValueError: continue`: none is reported. The row says 'cut at N detected fields' and is still a pass.
- **Effect:** Pieces with many small paved parts (snowflake, butterfly, paved links) are delivered with bare bumps where stones belong.
- **Fix:** Sort fields by area, raise the cap to 40 once STONES-05/06 are in, and return skipped=[(field, reason, area)] into the row; stone_seats fails when the skipped area is > 10 % of the group. Self-check: 14 fields gives 14 seated or an explicit skip list.
- **In #334:** . **Effort:** S

## STONES-15 (P2, bug, TRACED) A one-stone pave field can never pass measure()

- **Where:** `engine/complex_seats.py:406`
- **Evidence:** skin_between returns NaN for a stone with no neighbour; med is then NaN and `not lo <= med <= hi` is True, so 'median skin nan' is always a problem.
- **Effect:** False failures on single accent fields; hides the real verdict.
- **Fix:** Skip the skin rule when len(fin) == 0 and rely on plate_under. Self-check: one 1.5 mm stone in a 2 mm plate gives ok.
- **In #334:** . **Effort:** S

## STONES-16 (P2, bug, TRACED) Unseeded sampling makes seat building differ from run to run

- **Where:** `engine/complex_seats.py:186`
- **Evidence:** hidden_exit (186) and ring_bore (211) call mesh.sample(60000) with no seed; the bore they find decides which backs may open and where drains go. job.py:621 and escalate.py:402/436 do the same. seat_detect, repair, petals and export seed theirs.
- **Effect:** The same order can pass once and fail once; a retry rung may 'fix' a job by luck and results cannot be reproduced.
- **Fix:** mesh.sample(60000, seed=0) at all five places. Self-check: ring_bore twice on the same mesh gives identical axis/centre.
- **In #334:** . **Effort:** S

## STONES-17 (P2, upgrade, CONFIRMED) halo_head and other heads use the fine default tessellation: one halo head's tools are 802 k triangles

- **Where:** `engine/seats.py:48`
- **Evidence:** probes/st_faces.py: halo_head(6.5, 1.2) with 20 melee: 801,716 tool triangles, 2.6 s. One bead is 16,926 triangles at TESS_TOL 0.002/0.05 rad against 1,064 at bead_tess(). MELEE_TESS/bead_tess are used only by pave_field, surface_pave, pave_dome and parts; halo_head, channel_head, bar_head, cluster_head and lattice call _cached without tess.
- **Effect:** Booleans, finish and every later step carry 10-16x more faces than needed; the piece hits MAX_FACES and is decimated, which rounds beads.
- **Fix:** Pass tess=MELEE_TESS for seat cutters and tess=bead_tess(bd) for beads/prongs under 1 mm in halo_head, channel_head, bar_head, cluster_head. Self-check: halo_head(6.5,1.2) < 80 k tool triangles; bead chord error <= 0.005 mm.
- **In #334:** . **Effort:** S

## STONES-20 (P2, bug, CONFIRMED) The bore cache is keyed by id(): a new mesh can get the previous mesh's bore

- **Where:** `engine/seat_stones.py:1022`
- **Evidence:** probes/st_faces.py: 50 different point arrays created and freed in turn: 49 of 50 hit the cache entry of an earlier, already freed array. `key = id(pts)`; the cache holds no reference to pts. Whether one job process does this in practice (fill() on several candidates) is SUSPECTED; logging key hits with a content check would settle it.
- **Effect:** On variations/escalation rungs stones could be kept inside, or removed from outside, the wrong finger hole.
- **Fix:** Store (pts, bore) and compare `entry[0] is pts` (the reference also blocks id reuse). Self-check: the 50-array loop gives 0 stale hits.
- **In #334:** . **Effort:** S

## STONES-21 (P2, bug, TRACED) The photo pose is searched twice for each pave label

- **Where:** `engine/seat_detect.py:734`
- **Evidence:** pave_label takes `view` (718), then l.734 sets `view = None`, so `view = view or photo_view(...)` (738) always searches again although detect() passes view0 (795, 804). Extra time not measured.
- **Effect:** Wasted time in every photo job inside the 30-minute budget.
- **Fix:** Delete l.734 `view = None` (return view as is when photo is None). Self-check: count pose-search calls (monkeypatch) = 1 per detect().
- **In #334:** . **Effort:** S

## STONES-22 (P3, bug, TRACED) Radiant, emerald and asscher pavilion depth is wrong on main

- **Where:** `engine/seats.py:727`
- **Evidence:** PAVILION_REL differs: radiant 1.392 on main, 1.137 on #334; emerald/asscher 1.044 vs 1.090. It is the only difference in the stone modules between the trees.
- **Effect:** Main cuts radiant seats too deep and step-cut seats too shallow.
- **Fix:** Take #334's table. Self-check: seats pavilion_depth equals export.gem_mesh's culet depth within 0.02 W for each shape.
- **In #334:** True. **Effort:** S
