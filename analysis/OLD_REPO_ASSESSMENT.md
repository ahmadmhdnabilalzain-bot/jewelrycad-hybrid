# Assessment of the old `jewelrycad-engine` repo (2026-10-20)

Scope: `ahmadmhdnabilalzain-bot/jewelrycad-engine` at commit `7b29703`. It was shallow-cloned and read only; it was not modified and none of its code was run.
Founder rule: nothing Codex **built** is relied on (code, workflows, conclusions, process). Only **facts from real
sources** may be kept, and only after verification.

Verification references:
- This repo's measurements: `CONVENTIONS.md`, `audit/AUDIT.md`, `pairs/GROUP_*.md`, `D_classic_rings_sizing/notes.md`.
- Physics: the GIA diamond-weight formula, and the rule of mixtures from element densities.
- Published values found by web search. Direct fetches from stuller.com and gia.edu are blocked from this container, so Stuller figures were cross-checked through the pages that quote them.

Status key:
- **AGREES**: matches within normal chart scatter.
- **CONFLICTS**: differs, with the numbers given.
- **NEW**: not covered by our measurements; source cited but not independently confirmed.
- **INVENTED**: no external source at all.

## Verdict

**Mostly not useful, with a small salvageable core.** About 95% of the repo is Codex machinery:
- receipts, ledgers, SHA locks
- "authority" flags, release gates, stage plans
- 494 empty parameter contracts
- code that never produced a ring

The useful part is a handful of tables that copy **manufacturer and GIA data with citations**. The densities, the ring-size chart and the round-diamond sizes were verified and are now in `knowledge/reference/`. The GIA setting benchmarks and the casting/burnout numbers are worth keeping as **pointers** to re-read at the source before Phase 4–6 uses them.

Several "knowledge" numbers are wrong or invented, so the old repo must not be read as a data source without this filter:
- the Stage 8 prong and bezel formulas
- the 14k densities in `stage_2/material_profiles.json`
- the Pt/Ru density in the Stuller copy

**The old repo can be archived** once this PR merges (see Recommendation).

## A. Useful factual data

| # | What | Where (old repo) | Source cited | Check | Status |
|---|---|---|---|---|---|
| 1 | Densities of 43 Stuller casting alloys (10k–24k, Pt, Pd), plus hardness and melt/cast/flask temperatures | `foundation/unified/profiles/stage_3/alloys_stuller.json` | Stuller metals spec (`SRC_STULLER_METALS`, no URL saved) | 18kY 15.39–15.64 vs ours 15.4–15.5 ✔; 14kY 12.84–13.05 vs ours 12.9–13.1 ✔; 14kW(Ni) 12.53–12.71 vs ours 12.6 (Five-Stone PDF) ✔; Pt900Ir 21.56 = rule of mixtures 21.56 ✔. **Pt950Ru 12.40 is wrong**: that is the density of pure Ru; the rule of mixtures gives 20.70 | **AGREES**, except Pt950Ru **CONFLICTS** |
| 2 | Densities of 19 metals | `foundation/unified/profiles/stage_2/material_profiles.json` | Books (Revere, Untracht, McCreight), Ganoksin, GIA QAB; no pages | 18kY 15.6 ✔, sterling 10.36 ✔ (rule of mixtures 10.36), Pt950Ru 20.7 ✔, Pd950 12.0 ✔. **14kY 13.5 vs 12.9–13.1** (ours and Stuller). **14kW(Ni) 13.1 vs 12.6**. **Pt950Co 20.8 vs Stuller 20.1** (rule of mixtures 20.0). 18kW(Pd) 14.8 vs Stuller 15.66 | Mixed; the 14k rows **CONFLICT** |
| 3 | US ring size → ID/circumference, sizes 1–14.5 | `foundation/stage8/.../data/ring_size_reference.json` | "approximate trade chart" | vs ID = 25.4 × (0.458 + 0.032·N): within ±0.08 mm for 1–10.5 and 12.5–14.5. **US 11–12 run +0.10–0.11 mm.** US 7 = 17.35 vs ours 17.30–17.34 ✔ | **AGREES**, except 11–12 **CONFLICTS** |
| 4 | Round brilliant carat → mm (0.1–5 ct) | `.../data/stone_size_reference.json` | none (labelled "provisional prior") | GIA formula D²·depth·0.0061 at 61% depth: every row within ±3% | **AGREES** |
| 5 | Princess carat → mm (0.5/1/2 ct) | same | none | L·W·D·0.0083: within ±2% | **AGREES** (not imported; 3 rows only) |
| 6 | Oval, pear, emerald, cushion carat → mm | same | none | Standard formulas: oval 0.5 ct (6×4) gives 0.36 ct (−29%); pear 0.5 ct +26%; emerald 0.5 ct +15%; **cushion +26 to +36% on every row** (6.2 mm "1 ct" weighs about 1.3 ct) | **CONFLICTS**: do not use |
| 7 | GIA prong benchmarks: angle 70–80°; bearing removes 40–50% of prong thickness; finished height 75–85% of table height; contact 33–50% of crown; V-prong height 90–100% | `src/.../knowledge_client/data/factory_production/factory_production_knowledge_v1.json`, `whole_corpus/v1_2/knowledge/official_public_sources_current_rebound_v1.json` | gia.edu bench tip "avoid stone loss with quality assurance benchmarks" and the QAB pages | No overlap with our measurements: these are about how a setter finishes metal, not CAD stock | **NEW** (pointer: re-read GIA before Phase 3 prongs) |
| 8 | GIA melee design: pavé/bead border ≥ 0.5 mm; channel wall ≥ 1.0 mm before bearing; bead contact 30–40% of crown; flush 5–10%; a 0.20 mm melee size difference can be visible | same two files | gia.edu/UK-EN/design-with-melee | Our pavé beads Ø0.43–0.65 and a 0.40 plate are designer stock, which these do not contradict. A 1.0 channel wall is thicker than anything in our fashion files | **NEW** |
| 9 | Formlabs jewelry design guide: prong 0.7, bezel 0.4, minimum wall/prong 0.5, draft ≥ 5° | `factory_production_knowledge_v1.json` | Formlabs 2017 "Jewelry 3D printing basic design parameters" PDF | Prong 0.7 matches ours (0.60 for ≤ 3 mm, 0.70 for 3–5 mm) ✔. Bezel 0.4 matches our tube wall 0.4–0.5 ✔. **Minimum wall 0.5 vs designer filigree 0.25–0.30 and pavé plate 0.40**. Founder rule: designer floor wins (CONVENTIONS §4) | Prong and bezel **AGREE**; minimum wall **CONFLICTS** (ours governs) |
| 10 | Stuller channel setting: stone gap 0.1 straight, 0.2–0.4 curved; channel 0.25–0.5 under stone spread; bearing bur 0.2 under stone; 0.25 undercut; 15° rail bevel | `factory_production_knowledge_v1.json` | stuller.com "techniques for channel setting" | Not measured by us; our pavé pitch is stone + 0.05 (a different setting) | **NEW** |
| 11 | Setting worked examples: tube OD 3.6 / wall 0.6; thin bezel 0.3; bezel sheet 0.25–0.35; tube ID = stone − 1.5 | `whole_corpus/v1_2/knowledge/book_05…08_v1.json` | Revere *Professional Stonesetting*, Codina, *Goldsmithing: Stone Setting Techniques* (page or project) | Our tube: OD = stone + 0.8–1.0, wall 0.4–0.5 → 0.25. Book walls are for fabricated sheet, not cast | **NEW** (bench practice, not CAD stock) |
| 12 | Casting: SRS injection wax shrinkage 1.0–2.1%; SRS investment expansion 1.1–1.25% at 750 °C, 38–40:100 water ratio; burnout schedules (Formlabs CW, BlueCast, PowerResins); SRS pour/flask temperatures and metal:wax ratios | `foundation/unified/profiles/stage_3/injection_waxes.json`, `investments.json`, `burnout_profiles.json`, `metal_process_profiles_srs.json` | `SRC_SRS_*` and `SRC_FORMLABS_*` ids, **never defined; the URLs are lost** | Nothing in our repo to compare. Spot problems: SRS 14k pour 900–1000 °C is low against the usual 1010–1090; 14k metal:wax 14 vs density ratio ≈ 13. The R&R Plasticast "38 percent" is really 38:100 | **NEW**, unverified, provenance lost: factory-side data, not engine data |
| 13 | Gem durability: Mohs and toughness for 22 gems | `foundation/unified/profiles/stage_2/gem_durability_profiles.json` | One gia.edu care page per gem (URLs kept) | Values match the common published Mohs scale (diamond 10, corundum 9, emerald 7.5–8, opal 5–6.5, pearl 2.5) | **AGREES** (useful later for "soft gem → bezel, not prongs") |

## B. Useful pointers to authoritative sources

- **GIA quality-assurance benchmarks and melee pages:** about 40 gia.edu URLs on prong, bezel, bead, V-prong and platinum assembly. These are the best external authority for seat and prong rules.
- **Stuller Bench Jeweler articles:**
  - earring post thickness for larger stones (cited, but no number was ever extracted)
  - clasps
  - hollow bangle assembly (hinge pin 0.035 in, strip 0.020 × 0.070 in)
  - chains (anklet 9.5–10 in)
  - the specific-gravity table
- **Formlabs:** casting white paper; Castable Wax and Castable Wax 40 technical data sheets; design-spec pages for Form 4; light-touch supports.
- **SRS** Cadcast burnout PDF; **R&R** Plasticast; **Asiga** SuperCAST; **3D Systems** Figure 4 JCAST.
- **Standards (metadata only):** ISO 8653:2016 (ring sizes), ISO/ASTM 52901 (additive-manufacturing orders), NIST TN 1297 (uncertainty), CIBJO.
- **Books cited** (no copies in git): Untracht *Jewelry Concepts & Technology*; McCreight *Complete Metalsmith*; Revere *Professional Jewelry Making* and *Professional Stonesetting*; Codina *Complete Book of Jewelry Making*. ⚠ The old corpus file points to PDF copies taken from a piracy site (`OceanofPDF`). Cite these books by title and page only, and never import those files.
- `foundation/stage1_v2/source_map/external_sources.csv`: 134 links, mostly Rhino, OCCT and file-format docs. Of some use for the 3DM export work.

## Not useful

| Area | Class | Why |
|---|---|---|
| `foundation/stage8/.../critical_component_dimension_priors.json`, `commercial_size_classes.json`, `construction_classes.json`, `material_adjustments.json` | A, **INVENTED** | No source. Several conflict with our measurements: prong Ø = 0.62 + 0.045·(stone − 4) gives 0.73 for a 6.5 stone, vs ours 0.85–1.08 for stones ≥ 5 (**CONFLICTS**). Bezel wall 0.30–0.36 vs cast tube 0.4–0.5 (**CONFLICTS**). "Delicate" shank 1.6–2.0 W × 1.4–1.7 T vs designer thin shank 1.28–1.62 × 1.00 (**CONFLICTS**). Earring post 0.70–1.05 (nominal 0.84) is plausible but unsourced |
| `src/.../knowledge_client/data/qualified/plain_comfort_fit_band_house_policy_v1.json` | A, INVENTED | Labelled "project owned". Comfort fit also contradicts our finding (flat inside on every measured ring) |
| `docs/knowledge/*.md` and most of `docs/knowledge/data/` | C | Roadmaps, extraction campaigns, coverage ledgers |
| `foundation/master/`, `engine_alpha_build_pack/`, `stage1_v2/` manuals, `stage8/` manuals and prompts | C | Plans, gates, architecture. `23_TOLERANCE_BUDGETS.md` explicitly hardcodes no tolerance |
| `knowledge_client/data/` subfolders other than `factory_production/` and `whole_corpus/.../knowledge/` | C | Acquisition, role bindings, intake, a 30 MB coverage index, locks and manifests |
| `stage_3/finishing_allowance_policy.json`, `casting_defects.json` | C / qualitative | Sensible policy (calibrate per shop, ≥ 10 samples) but no numbers to keep |
| `design-system/jewelrycad/MASTER.md` | Not A–D (UI) | Web UI colours and fonts; nothing about jewelry |
| `src/`, `apps/`, `workers/`, `packages/`, `scripts/`, `tests/`, `foundation/stage8/05_REFERENCE_IMPLEMENTATION/src` | D | Code. Excluded by the founder rule |

## Recommendation

1. **Brought in by this PR** (`knowledge/reference/`; every row has a `source` and a `status` column):
   - `metal_densities.csv`: 17 alloys with the engine default, the published range and a cross-check. 14k rows use 13.0 (yellow) and 12.6 (Ni white), **not** the old 13.5 and 13.1. Pt950Ru is 20.7, never 12.4. Pt950Co (20.0–20.8) and 18kW(Pd) (14.8–15.7) are flagged "use the supplier sheet".
   - `ring_sizes_us.csv`: US 0–16 from the 0.458 in + 0.032 in/size definition. The old chart sits alongside, with deltas.
   - `diamond_round_mm_carat.csv`: round brilliant 0.1–5 ct, each row checked against the GIA formula.
2. **Do not bring in:**
   - fancy-shape carat tables (26–36% off)
   - any Stage 8 prior
   - the comfort-fit band policy
   - the old 14k densities
3. **Later, at source** (not from the old repo's copies):
   - re-read the GIA QAB and melee pages before Phase 3 seat/prong work
   - get the Stuller earring-post article, because post Ø is still unsourced
   - read the Formlabs/SRS data sheets only if we ever give factories casting parameters
4. **Archive the old repo** (GitHub "Archive", read-only) after this PR merges. Everything worth keeping is now either in `knowledge/reference/` or listed above by path and URL. Do not delete it: its `alloys_stuller.json` and `factory_production_knowledge_v1.json` are the quickest way back to those sources if a link here goes stale.
