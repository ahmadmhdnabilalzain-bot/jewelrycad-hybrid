# Self-verification: no job is ever delivered unverified (ledger #49)

**The founder's question:** how can we guarantee the engine works on ANY design without testing thousands?

**Part of the answer:** we don't promise that every design succeeds. We promise that **no failed file is
ever delivered silently.** Every customer job:
1. checks itself before delivery, with calibrated judges;
2. retries automatically, using strategies aimed at the check that failed;
3. falls back to `needs_attention` when the retries run out. The customer gets no files, isn't charged, and sees
   a plain message;
4. is saved as a regression test if it was hard, and that test re-runs for free on every engine change.

| Part | Code |
|---|---|
| The gate | `engine/verify.py` |
| The ladder, budget, cache and fallback | `engine/retry.py`, around `engine/job.py` `run_job` (PR #46). `run_job` is called, never re-implemented |
| The learning loop | `engine/regression.py`, `.github/workflows/regression.yml`, `analysis/REGRESSION_SUITE.md` |
| The customer side | `web/` status `needs_attention` (`web/ENGINE_CONTRACT.md` §2) |
| Offline self-checks | `engine/test_verify.py`, `engine/test_retry.py` (in CI) |

## 1. The gate: `engine/verify.py`

The gate runs over the finished job folder and re-measures the delivered file. It does not trust the job's
own claims. **All seven checks must pass.**

If a check cannot run, it **fails** with the reason "could not verify". Causes include a missing file, a
missing module, no vision judge, or a crash. A failed job never passes.

| Check | Passes when | Uses |
|---|---|---|
| `design_match` | The vision rubric gives MATCH: renders vs the customer's photo, combined by `judge_design_match`. PARTIAL and DIFFERENT fail | `engine/judge.py`, rubric v2 when PR #29 merges. Provider: recorded/session judgments in development (founder #35); `AnthropicVisionProvider` at launch |
| `castability` | PASS; or WARN when every warning sub-check names its reason (thin spots with mm and floor, feeders, print notes, gaps). A WARN without a reason fails | `engine/castability.py` (the job's own report, or a re-run) |
| `ring_id` | The finger hole of the **delivered STL**, measured again, is within ±0.05 mm of the ordered ID | `shank.measure_id` |
| `weight` | The delivered grams fall in the range predicted from the photo, `[lo, hi]` ±10 % | `engine/weight.py` `estimate(spec, size)[karat][version]` (PR #41) |
| `stone_seats` | Every stone the job placed matches `stone_policy.construction_rules` for the chosen stone type: the holder, the cast-in-place decision, and seats cut only on supported cuts | `engine/stone_policy.py` |
| `watertight` | The delivered STL is closed, consistently wound, with a positive volume | trimesh |
| `render_quality` | Every render is "catalogue" | `judge.judge_render_quality` (calibrated on the designers' studio renders) |

**Output:** `<job>/verify.json` and the attempt's entry in `job_report.json`, in the shape
`{passed, failing, checks: [{name, status, reason, data}]}`.

## 2. The strategy ladder: `engine/retry.py`

**Attempt 0** is the job exactly as `engine/job.py` runs it.

**After a failed gate**, the next strategy is the first one in the ladder that meets all three conditions:
- it targets a failing check;
- it is available in this engine build;
- it fits the budget.

Each attempt gets its own folder (`attempts/NN`). It is logged with its strategy, what it changed, the Tripo
calls it paid for, its time and its full verdict. A pass copies that attempt to `delivery/`.

**Strategies only change `run_job`'s inputs:**
- the photo
- the Tripo mesh (`glb`, or a cached `generate` with other options)
- the job's own parameters

If the current `run_job` lacks a parameter a strategy needs (checked with `inspect.signature`), the strategy is
logged as `unavailable`, with the missing parameter, and costs nothing.

| # | Strategy | Targets | Tripo calls | What it does | Available today |
|---|---|---|---|---|---|
| 1 | `reprocess_photo` | design_match, watertight, weight (over) | 1 | Re-preprocess the customer's photo (wider crop, white background, then the classical matte) and run Tripo again | ✅ |
| 2 | `tripo_autofix` | design_match, watertight | 1 | The same upload with `enable_image_autofix` flipped | ✅ |
| 3 | `tripo_seed` | design_match, watertight | 1 | The same upload with another seed (`model_seed`, added to `tools/tripo_generate.py` as an optional request field) | ✅ (field name per the Tripo V3 docs; confirm on the first paid use) |
| 4 | `tripo_multiview` | design_match | 1 | Tripo image-to-multiview → multiview-to-model | ⏳ `engine/tripo_multiview.py` (agent complex-construction) |
| 5 | `rebuild_region` | castability, ring_id, stone_seats, design_match | 0 | Rebuild only the failed region procedurally (pavé field, lattice, shank) on the same mesh, through `run_job(regions=[…])` | ⏳ needs `run_job(regions=…)` |
| 6 | `conservative_walls` | castability, weight (under) | 0 | Re-lighten with thicker walls. Today a `lightest` order is rebuilt with the recommended (designer-standard) walls, and the report says so; with `run_job(lighten_walls='conservative')`, any order | ✅ partly |
| 7 | `switch_holder` | stone_seats, castability | 0 | Today: nominal seats left for the setter to cut (`cut_seats=False`); with `run_job(holder=…)`, the policy's next allowed holder for the stone type | ✅ partly |
| 8 | `rerender` | render_quality | 0 | Render again, with the exposure and framing set from the failed metrics, through `run_job(render_kwargs=…)` | ⏳ needs the Phase 3b renderer + `render_kwargs` |

**The `weight` check is split by side:**
- **Under** the range points to over-lightening, so conservative walls are tried.
- **Over** the range points to extra metal (a floor sheet or a fused background), so the photo is re-preprocessed.

**Four small parameters would turn on the rest of the ladder:** `regions`, `lighten_walls`, `holder` and
`render_kwargs` on `run_job`. Each is a few lines in `engine/job.py` (PR #46). The ladder already passes them
the moment `run_job` accepts them; `engine/test_retry.py` runs that path with a mock.

## 3. Budgets and the Tripo cache

| Budget | Default | Why |
|---|---|---|
| Tripo calls per job | **3**, attempt 0 included | ≈ 40 credits each (Phase 0). PLAN §5 budgets 2–4 image-to-3D candidates per design ($0.3–1.5) out of the $20 price |
| Attempts per job | **6** (attempt 0 + 5) | Each attempt is a full job, about 4 min on a 4-core runner. Six attempts are about 25 min worst case |
| Mesh-free strategies | 0 Tripo calls | Mesh-free strategies reuse the latest attempt's Tripo mesh |

- **Every** Tripo call in a guarded job goes through the cache, attempt 0 included. A guarded job never uses
  `run_job`'s uncached default.
- The cache key is SHA-256 of the exact upload bytes plus the generation options (autofix, seed, multiview,
  model). The same image with the same options is paid once, ever.
- Until `engine/tripo_cache.py` (agent generalization) merges, `LocalTripoCache` (`TRIPO_CACHE_DIR`) is used.
  The code picks up `tripo_cache.TripoCache` automatically when it exists.
- A Tripo strategy that does not fit the remaining budget is skipped. The ladder moves on to the free strategies.

## 4. The fallback: an internal escalation, never a customer failure (ledger #50, #57)

> **Superseded (#57):** `needs_attention` is no longer a customer outcome. The base ladder above is followed by
> an **escalation ladder**, and a job that still fails is `escalated`, an internal state. The full rule and the
> launch gate are in [`LAUNCH_GATE.md`](LAUNCH_GATE.md).

When the base ladder is spent, `engine/retry.py` runs the escalation ladder (`escalation_ladder`, building blocks in
`engine/escalate.py`), one strategy per attempt, at most 8 more attempts:

| # | Strategy | What it does | Tripo |
|---|---|---|---|
| 1 | `tripo_multiview` | `tools/tripo_generate.generate_multiview` (#95): generated hidden sides, through the cache | 1 extra call (≈ 50 credits); 0 in regression and gate runs |
| 2–5 | `region_surface_pave`, `region_lattice`, `region_shank`, `region_findings` | Rebuild one region procedurally on the same mesh: `surface_pave` (melted pavé → seats, holes, beads), `lattice` (wire work at designer gauge), the shank (`shank_mode='rebuild'`), findings. A region the DesignSpec does not have is skipped at no cost | 0 |
| 6–8 | `recipe_<name>` | Up to 3 alternative recipes of the piece type from `knowledge/expert/cad_workflow/recipes.yaml` (the stone settings change, so `stone_policy` picks other holders) | 0 |
| 9 | `split_parts` | Split the Tripo mesh into parts, repair each on its own (finer voxels per part), rejoin | 0 |

An attempt that fails fewer checks than any before it keeps its knobs (`regions`, `recipe`, `parts`), so the
regions add up. If the escalation is spent too:

```json
{"status": "escalated", "deliver": false, "charge": false, "failing": ["stone_seats"],
 "customer_status": "finalizing", "customer_message": "Your design is being finalized. …", "eta_minutes": 240,
 "follow_up": {"title": "escalation: building block pave.freeform fails stone_seats", "labels": ["follow-up", "escalation"], …},
 "regression_item": "…"}
```

**The web callback (`retry.callback_body`, `web/ENGINE_CONTRACT.md` §2):**
`{"status": "finalizing", "message": "Your design is being finalized. …", "result": {"finalizing": {"eta_minutes": 240, "attempts": n}}}`.
It carries no files.

**What the app does with it:**
- Sets the job to `finalizing` and shows "Your design is being finalized" with the expected time. No failure
  wording and no reasons are shown. Checkout returns 409, and nothing is charged until a verified `done` arrives.
- Accepts a later `done` for the same attempt, when the regression run delivers the fixed job, and moves it to
  review.
- Treats a legacy `needs_attention` without `photo: true`, and a `done` with `checks.castable: false`, as
  `finalizing`. `needs_attention` is now only the photo-quality request.

The Playwright tests in `web/tests/api.spec.ts` and `web/tests/flow.spec.ts` cover it.

## 5. Demo on the Phase 0 cached meshes

**Setup:**
- **Input:** H1 from the Phase 0b `pre-autofix` release: the paid Tripo GLB, and the photo exactly as uploaded
  (`H1.input.png`).
- **Order:** US 7, 18k, recommended weight, CZ.
- **Engine:** the guarded job, with PR #46's `job.py` and the open-PR modules overlaid as `job.yml` does.
- **Judge:** the recorded Phase 0b vision judgment for that mesh.
- **Budget:** `--max-tripo 0`. **0 Tripo calls, 0 credits.**
- **Where it ran:** this cloud session.

The `regression.yml` demo stage ran H1, H2, H3 and H6 the same way on GitHub Actions (run 39403343438). The results
are on the release `self-verification-demo` (`DEMO.md`, per-job reports and zips). The four items are on
`regression-suite`.

**GitHub Actions, four designs, 0 Tripo calls:**

| Design | Attempts (strategy → verdict) | Final | Failing checks | s |
|---|---|---|---|---|
| H1 | initial → failed | needs_attention | weight, watertight, render_quality | 145 |
| H2 | initial → failed; rebuild_region unavailable; switch_holder → failed | needs_attention | weight, stone_seats (seated mesh not watertight), watertight, render_quality | 674 |
| H3 | initial → failed; rebuild_region unavailable; switch_holder → failed | needs_attention | castability (thickness FAIL), weight, render_quality | 291 |
| H6 | initial → failed; rebuild_region unavailable; switch_holder → failed | needs_attention | castability (thickness, print FAIL), weight, render_quality | 221 |

Every design passed `design_match` (recorded rubric 3.2–3.7/4) and `ring_id` (|error| ≤ 0.003 mm). None was
delivered, because the gate found real defects in every one. That is the guarantee working.

The H3/H6 runs also exposed a ladder bug, now fixed. `conservative_walls` was skipped when castability failed
together with a weight over the range: the weight side was checked for the whole strategy, not only for its
`weight` target. `test_retry.py` covers it now.

**H1 in this cloud session** (one design, the same setup):

Attempt 0 took 250 s, then the job became `needs_attention`:

| Check | Status | Reason |
|---|---|---|
| design_match | pass | vision rubric MATCH (weighted 3.70/4) |
| castability | warn | WARN with reasons: wire 0.066 / 0.070 / 0.072 mm (floor 0.18), +3 more thin spots |
| ring_id | pass | ID 17.318 mm (target 17.320, error −0.002) |
| weight | **fail** | 13.39 g is over the predicted 0.2–0.4 g |
| stone_seats | pass | 3 stone rows valid for cz |
| watertight | pass | 863.9 mm³, 1 body |
| render_quality | **fail** | 6/6 renders below catalogue quality (object_luma 0.357, outside [0.71, 0.82]) |

**What happened next:**
1. No strategy was affordable (Tripo budget 0) or available for `weight (over)` and `render_quality`.
2. The job became `needs_attention`. Nothing was delivered.
3. The job was saved as regression item `93c04d8280a5-35eabf`.

**The learning loop, run on that item** (`engine/regression.py run`, cached mesh, 0 Tripo calls):
1. Attempt 0 failed: weight, watertight, render_quality. Castability came out FAIL this time.
2. `rebuild_region` was logged unavailable (no `regions` parameter yet).
3. `switch_holder` ran (setter-cut seats) and failed the same checks.
4. `rerender` was logged unavailable.
5. Result: `still_failing`, and one `follow-up` issue body was generated.

### What the gate caught (these are engine findings, not gate bugs)

1. **The weight model in PR #41 is not calibrated yet.**
   - `weight.RING_MODEL["coef"]` is still the placeholder `[0, 1, 0, …]`, so the predicted volume is just the
     ID in mm (17.3 mm³ → 0.3 g for a halo ring that weighs 13.4 g).
   - Until `analysis/weight_variants/calibrate_estimate.py` writes real coefficients, **every ring fails
     `weight`**. That is the right outcome: the quote shown to the customer is the same number.
2. **Renders are a stub until Phase 3b.**
   - The `judge.render_mesh` point-splat previews are dark (object luma 0.36 vs the studio 0.71–0.82).
   - They never pass the render-quality judge. No job can be delivered before the Blender renderer lands, and
     the gate makes that visible.
3. **The engine is not deterministic on the same cached mesh.**
   - Two runs of H1 on identical inputs gave 434,324 vs 434,224 faces after lightening (volume 863.89 vs
     863.98 mm³).
   - Castability flipped from WARN to FAIL.
   - The delivered STL was watertight in one run and not in the other, once re-loaded from disk. The job's
     in-memory mesh claimed watertight both times, and `verify` checks the file.
   - H1 sits on a castability knife-edge, and determinism of the geometry steps (repair → lighten) needs a
     follow-up. This is exactly what the regression suite is for.
4. **Castability WARN accepts 0.066 mm wires.** The castability calibration grades these thin-wire patches WARN
   (designer files have them too). The gate follows the founder's rule (WARN with a reason). The reasons
   reach the factory and the job report.
5. **PR #46 `job.tripo_generate` calls Tripo without `enable_image_autofix`,** although `pre-autofix` is the
   Phase 0b default. Guarded jobs are not affected: they always pass their own cached `generate`, which
   defaults to autofix on.
6. **H2: the seats step leaves the seated mesh non-watertight.** The job's own `seats` step reports fail. The
   gate turns that into a `stone_seats` failure instead of letting it pass on to export.
7. **H3/H6: real castability failures** (thickness, print) on designs the vision judge rates MATCH. A good-looking
   model is not a castable one, which is why the gate has both checks.
8. **The design-match recordings judged the raw Phase 0b Tripo mesh,** not this job's delivered renders. A
   session or API judgment of the delivered renders replaces them per job (`--judgments` / `--anthropic`).

## 6. How this answers "works on ANY design"

- **Building-block coverage** and free synthetic tests (agent generalization) make most designs work.
- **This gate** makes sure the ones that don't work are never shipped. They come back as `needs_attention`, at
  no charge.
- **The suite** turns each of those into a free, permanent test, so the engine is measured on exactly the
  designs customers actually bring. Its pass rate is the honest number to watch.
