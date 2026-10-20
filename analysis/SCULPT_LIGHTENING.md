# Sculpt lightening: designer-style lightening and feeding of solid figures (#77)

**Answer in one paragraph.**
- `engine/sculpt.py` lightens sculpted figures (panthers, tigers, dragons, signets, figurative pendants and
  earrings) the way designers do: an open-back scoop from the finger or body side, vented reverse hollowing of the
  cores the scoop cannot reach, and a solid sizing segment with a ramp into the walls.
- Every version is checked by `engine/castability.py`, feed paths included. A version may not add a castability
  FAIL, a flow FAIL or a sealed cavity. The recommended version may not have more porosity-risk masses than the
  solid figure.
- **Where 25 % can be removed safely, the lightest version removes it:** CB05 tiger 39.7 %, CB13 signet 27.3 %,
  CB16 pendant 61.7 %, CB17 earrings 25.8 %, training dragon 41.7 %.
- Elsewhere the lightest version takes what is there, up to the measured bound: the CB21 cuff 21.7 % of 21.9 %, the
  CB08 signet head 18.7 % of 23.9 %. The thin pieces (CB01, CB02, CB03) and the designer pieces that are already
  open-backed (panther, mermaid) are left essentially as built: less than 7 % of their metal is deeper than the
  lightest skin.
- Every recommended version has flow WARN, never FAIL, and never more porosity-risk masses than the solid. Nothing
  is visible from the photo side.

| What | Where |
|---|---|
| Module | `engine/sculpt.py` (`figure_versions`, `figure_frame`, `sculpt_mask`, `removable_bound`) |
| Self-check | `engine/test_sculpt.py` (synthetic figure ring, open bypass ring, pendant lump) |
| Hook | `engine/lighten.py` `versions(..., figurative=None)`: a figurative DesignSpec (piece `ring.figurative` / `ring.signet`, head `head.figurative`, style `style.figurative_*`, animal motifs) goes to `sculpt.figure_versions`. `engine/job.py` step 10 already calls `versions` with the spec |
| Calibration | `analysis/sculpt_lightening/calibrate.py`, `report.py`, `images.py`; raw rows in `sculpt_lightening/results_18k.jsonl`, `results_22k.jsonl` |
| Inputs | training `panther` (03.stl), `dragon`, `mermaid` from release `training-data-v1`, repaired by `weight_variants/prepare_data.py` (the dragon with the post-#109 `engine/repair.py`); bench figures from release `bench-complex-v1` (`bench_repaired_stl.zip`, the cached Tripo meshes, repaired). No new Tripo credits; the blind holdout was not touched |

## 1. What designers do, and the rules taken from them

| Designer evidence | Rule in `sculpt.py` |
|---|---|
| Panther (`pairs/panther.md`): open U-channel under the figure, 1.5–2.0 deep (5.1 under the haunch), rails 1.0–1.6 on the finger, bottom ≈ 110° solid, no sealed void | **open-back scoop** with a line of sight to the finger (rings) or the body (pendants, earrings); rails behind the side faces; a solid bottom **sizing segment of 100°** |
| Mermaid (`pairs/mermaid.md`): solid sizing segment ≈ 100° + rails, open back under the head | the same 100° segment; the cavity tapers out of it over a **2 mm ramp** (up to +1 mm of wall), so the section steps down gradually instead of abruptly |
| Dragon (`pairs/dragon.md`): shipped solid, ≈ 22 g in 18k; "production should add an open-back scoop, 1.0–1.2 roof" | **recommended wall 1.2 / rails 1.4** (then 1.5 / 1.6) |
| #77: plain sculpt 0.8–1.0 in 18k; panther walls ray p10 0.73 | **lightest wall 0.8** (then 1.0), **rails 1.0** |
| GROUP_figurative §4.5 "never a sealed hollow"; pavedome boxes vented; CONVENTIONS §4 resin vents ≥ 0.8 | **reverse hollowing with vents**: cores the scoop cannot see are hollowed under the same wall. A core that touches the scoop opens through it. A sealed core gets **2 vents Ø 1.0**, far apart, through the finger or back side or the underside, or is not cut at all. `print.sealed_cavities` = 0 on every version |
| 21k / 22k are softer (`engine/karat.py`) | walls and rails × the structural-wall multiplier: 22k lightest wall 1.1, recommended 1.65 |

### How the concealed side is found (`figure_frame`, `figure_field`)

**Bore.** Tripo figures rarely have a clean bore, so the bore is found in projection, along the world axes, the PCA
axes and `judge.find_bore`'s axis:
1. Features thinner than 1.2 mm are opened away, such as a tiger's tail crossing the bore.
2. Gaps are closed with growing disks: a bypass ring or a cuff opening. The convex hull is used last, for V-shaped
   openings.
3. The largest round enclosed hole with metal around ≥ 55 % of it wins.

On the bench this finds 7 bores, with these radii:

| Piece | Bore radius (mm) | Note |
|---|---|---|
| CB01 | 7.83 | open bypass |
| CB02 | 7.70 | |
| CB03 | 7.22 | |
| CB05 | 4.87 | tail across the bore; nominal-size mesh |
| CB13 | 7.55 | tilted 19° |
| CB21 | 25.45 | open cuff |
| panther | 9.44 | designer ID 18.97 |
| mermaid | 8.26 | designer ID 16.56 |

**No bore.** Without a bore, the concealed side is the side with the least sculpted detail: dihedral angle × edge
length per mm².
- CB16 pendant: the plain back.
- CB08 signet head (no shank): the concave finger seat.

**Concealed faces.** A face is concealed if it faces the finger or back side **and** sees it: marching from it
toward the axis or back never enters metal. The 0.3 mm bore band in `lighten.py` reads a bumpy Tripo bore as
visible, so nothing could be scooped.

**Texture.** Bumps on the concealed side are absorbed: faces within 0.4 mm of it, and side-facing patches smaller
than 1 mm² (bumps, not rail edges). Without this, the CB21 cuff's channel broke into specks.

**Underside.** Underside faces turn to the finger but metal hides them (the belly of a head over the shank).
They may carry vents and nothing else.

### Feed paths (`_ladder`, `flow_report`)

Each candidate goes through the full `castability.analyse`:
- thickness
- flow: feed paths, isolated masses, hot-spot feeders, thick-to-thin transitions
- print: sealed cavities
- clearance

The ladder:
1. Every wall setting is tried as cut, thinnest first.
2. If none passes, the cavity is pulled back around the starved masses' necks: **feeder bridges** of 1.5 / 3.0 mm
   of solid metal. Then the candidate is re-checked.
3. If still nothing passes, the recommended version is the metal as built. The lightest version is never heavier
   than the recommended one.

On CB16, a 0.8 mm skin needed 26 hot-spot feeders, more than the proven limit (21.85), so flow FAILED. The ladder
moved to a 1.0 mm skin, which casts with flow WARN.

## 2. Results, 18k (nominal bench size; the bench meshes are scaled to the category's nominal size, so grams are indicative)

**Safe bound** is the share of the metal deeper than the lightest skin (0.8 under visible faces, 1.0 behind side
faces), outside the sizing segment, whether reachable or not. No designer method can take more without thinning
the visible skin. It is counted in voxels, so the smooth level-set cut can remove slightly more than the bound
(CB05, dragon).

| piece | what | solid 18k g | safe bound | recommended g (saved) | lightest g (saved) | castability solid → rec → lightest | flow (verdict · porosity masses · hot feeders): solid / rec / lightest | lightest method |
|---|---|---|---|---|---|---|---|---|
| panther | training panther (open back channel 1.5–2.0, rails 1.0–1.6) | 15.26 | 4.5 % | 15.26 (0.0 %) | 14.65 (3.9 %) | warn → warn → warn | warn · 10 masses · 11 feeders / warn · 10 masses · 11 feeders / warn · 7 masses · 7 feeders | wall 0.8, rail 1.0: scoop 23.8 mm³, hollow 20.0 mm³ (open through the scoop) |
| dragon | training dragon signet (designer shipped it solid, ≈ 22 g 18k) | 25.04 | 39.6 % | 17.59 (29.7 %) | 14.61 (41.7 %) | warn → warn → warn | warn · 16 masses · 18 feeders / warn · 10 masses · 9 feeders / warn · 3 masses · 4 feeders | wall 0.8, rail 1.0: scoop 688.7 mm³, hollow 37.0 mm³ (open through the scoop) |
| mermaid | training mermaid (sizing segment ≈ 100° + rails, open back) | 10.77 | 0.1 % | 10.77 (0.0 %) | 10.77 (0.0 %) | warn → warn → warn | warn · 11 masses · 15 feeders / warn · 11 masses · 15 feeders / warn · 11 masses · 15 feeders | none |
| CB01 | Panthère ring, bypass | 13.8 | 6.9 % | 13.8 (0.0 %) | 13.39 (3.0 %) | warn → warn → warn | warn · 4 masses · 5 feeders / warn · 4 masses · 5 feeders / warn · 4 masses · 5 feeders | wall 0.8, rail 1.0: scoop 33.3 mm³ |
| CB02 | Serpenti Viper, 2 coils | 9.77 | 0.7 % | 9.77 (0.0 %) | 9.75 (0.2 %) | warn → warn → warn | warn · 21 masses · 21 feeders / warn · 21 masses · 21 feeders / warn · 19 masses · 18 feeders | wall 0.8, rail 1.0: scoop 1.5 mm³ |
| CB03 | hedgehog | 8.89 | 1.9 % | 8.89 (0.0 %) | 8.89 (0.0 %) | warn → warn → warn | warn · 1 masses · 2 feeders / warn · 1 masses · 2 feeders / warn · 1 masses · 2 feeders | none |
| CB05 | tiger, body as shank | 17.06 | 34.9 % | 12.6 (26.2 %) | 10.29 (39.7 %) | warn → warn → warn | warn · 4 masses · 5 feeders / warn · 4 masses · 5 feeders / warn · 4 masses · 7 feeders | wall 0.8, rail 1.0: scoop 156.4 mm³, hollow 284.1 mm³ (open through the scoop) |
| CB08 | mermaid signet (head only: shank never shown) | 13.88 | 23.9 % | 13.23 (4.6 %) | 11.28 (18.7 %) | warn → warn → warn | warn · 9 masses · 9 feeders / warn · 5 masses · 6 feeders / warn · 5 masses · 7 feeders | wall 0.8, rail 1.0: scoop 198.1 mm³, hollow 12.8 mm³ (open through the scoop) |
| CB13 | intaglio signet | 13.85 | 27.2 % | 12.42 (10.3 %) | 10.07 (27.3 %) | warn → warn → warn | warn · 4 masses · 6 feeders / warn · 2 masses · 3 feeders / warn · 4 masses · 5 feeders | wall 0.8, rail 1.0: scoop 245.8 mm³, hollow 29.8 mm³ (open through the scoop) |
| CB16 | Panthère pendant | 62.33 | 62.3 % | 26.99 (56.7 %) | 23.89 (61.7 %) | warn → warn → warn | warn · 13 masses · 13 feeders / warn · 10 masses · 11 feeders / warn · 16 masses · 18 feeders | wall 1.0, rail 1.0: scoop 2090.7 mm³, hollow 449.6 mm³ (open through the scoop) |
| CB17 | Panthère tassel earrings (pair) | 18.64 | 23.1 % | 18.64 (0.0 %) | 13.83 (25.8 %) | warn → warn → warn | warn · 17 masses · 10 feeders / warn · 17 masses · 10 feeders / warn · 25 masses · 14 feeders | wall 0.8, rail 1.0: scoop 0.0 mm³, hollow 306.7 mm³ (4 vents Ø1.0) |
| CB21 | panther-head open cuff | 57.81 | 21.9 % | 52.99 (8.3 %) | 45.28 (21.7 %) | warn → warn → warn | warn · 6 masses · 7 feeders / warn · 5 masses · 8 feeders / warn · 14 masses · 16 feeders | wall 0.8, rail 1.0: scoop 234.0 mm³, hollow 592.6 mm³ (2 vents Ø1.0) |

### The exit (from the #77 task)

| Exit condition | Result |
|---|---|
| Lightest saves ≥ 25 % where safe | ✅ Met on every figurative piece whose safe bound allows 25 %: CB05 (39.7 %), CB13 (27.3 %), CB16 (61.7 %), dragon (41.7 %); also CB17 (25.8 %, bound 23.1 %). Where the bound is below 25 %, 25 % is not safe at the issue's own 0.8 floor. The lightest version reaches the bound on CB21 (21.7 of 21.9 %) and takes 18.7 of 23.9 % on CB08, where the rest is behind the shoulders and out of sight of the seat |
| Lightest passes castability | ✅ Every lightest version (and every recommended one) is castability WARN, with no FAIL on any check, in 18k and 22k. The training dragon is repaired with `engine/repair.py` after #109. The earlier repair left pockets in it, so its input failed thickness |
| Recommended has no porosity-risk FAIL | ✅ Flow is WARN on all 12 recommended versions, never FAIL. By rule, none has more porosity-risk masses than its solid figure; CB08, CB13, CB16, CB21 and the dragon have fewer |
| Not visible from the photo side | ✅ Front, sides and top unchanged (sheets in §3). The cuts open only into the finger seat, a pendant's back or an underside. The lighten.py geometric check passes on every version: min wall ≥ the floor measured off the cavity, visible faces untouched, no new body, no sealed void |

### The #77 issue's own acceptance, for the record

- **"Lightest ≤ 55 % of solid for CB01, CB05, CB13, CB16 and CB21": only CB16 reaches it (38 %).** At the issue's
  0.8 skin the safe bound is 6.9 % (CB01), 34.9 % (CB05), 27.2 % (CB13) and 21.9 % (CB21). Removing 45 % would mean
  walls under the visible sculpt thinner than 0.8, below what the issue itself allows. On these meshes:
  - CB01's head is already a hollow shell from Tripo, and its band is a 2 mm round wire.
  - CB21 is a 3 × 3 mm wire cuff.
- **Porosity:** the recommended versions never add risk masses, and some remove them (dragon 16 → 10, CB13 4 → 2,
  CB08 9 → 5, CB16 13 → 10). The lightest versions trade masses for weight on the open shells: CB16 13 → 16,
  CB17 17 → 25, CB21 6 → 14. Each mass gets its own feeder, which is why flow is WARN, and flow stays under the
  hot-feeder limit (≤ 18 of 21.85). The dragon's lightest version goes 16 → 3.
- Hot-feeder counts drop where a solid head becomes an even shell (dragon 18 → 4).

### The designer pieces as a calibration

- **Designer already lightened:** the panther (open back channel) and the mermaid (sizing segment + rails, open
  back) get 3.9 % and 0 %. The engine finds the designer's own build already at its lightest, as
  `WEIGHT_VARIANTS.md` reports for these files.
- **Designer shipped solid:** the dragon. The engine adds what its pair note asks for: a 1.2 roof saves 29.7 %
  (recommended), a 0.8 skin 41.7 %. The 18k weight goes 25.04 → 17.59 / 14.61 g. In 22k: 28.75 → 23.65 / 19.53 g.

## 3. Before / after (top row solid, bottom row lightest; views +z, +x, −z, −x, top, bottom; last column a section)

![CB05 tiger](sculpt_lightening/img/CB05.png)
![CB16 pendant](sculpt_lightening/img/CB16.png)
![CB13 signet](sculpt_lightening/img/CB13.png)
![dragon](sculpt_lightening/img/dragon.png)

The faces, relief and silhouettes are unchanged; the sections show an even skin with the sizing segment solid.
CB16's back and CB13's finger seat show the scoop.

## 4. 22k (soft gold: walls × 1.36)

22k is soft, so `engine/karat.py` scales the figure walls: lightest skin 1.1, rails 1.4; recommended 1.65 / 1.95. The
safe bound shrinks with it. The 22k bound is measured at the 22k skin.

| piece | what | solid 22k g | safe bound | recommended g (saved) | lightest g (saved) | castability solid → rec → lightest | flow (verdict · porosity masses · hot feeders): solid / rec / lightest | lightest method |
|---|---|---|---|---|---|---|---|---|
| dragon | training dragon signet (designer shipped it solid, ≈ 22 g 18k) | 28.75 | 29.3 % | 23.65 (17.7 %) | 19.53 (32.1 %) | warn → warn → warn | warn · 16 masses · 18 feeders / warn · 10 masses · 10 feeders / warn · 3 masses · 5 feeders | wall 1.1, rail 1.4: scoop 509.5 mm³, hollow 51.9 mm³ (open through the scoop) |
| CB05 | tiger, body as shank | 19.6 | 23.2 % | 16.6 (15.3 %) | 13.88 (29.2 %) | warn → warn → warn | warn · 4 masses · 5 feeders / warn · 1 masses · 2 feeders / warn · 3 masses · 4 feeders | wall 1.1, rail 1.4: scoop 66.2 mm³, hollow 256.1 mm³ (open through the scoop) |
| CB08 | mermaid signet (head only: shank never shown) | 15.94 | 9.2 % | 15.85 (0.6 %) | 15.1 (5.2 %) | warn → warn → warn | warn · 9 masses · 9 feeders / warn · 7 masses · 7 feeders / warn · 4 masses · 5 feeders | wall 1.1, rail 1.4: scoop 50.2 mm³, hollow 6.7 mm³ (open through the scoop) |
| CB13 | intaglio signet | 15.91 | 13.4 % | 15.91 (0.0 %) | 14.09 (11.4 %) | warn → warn → warn | warn · 4 masses · 6 feeders / warn · 4 masses · 6 feeders / warn · 1 masses · 2 feeders | wall 1.1, rail 1.4: scoop 111.7 mm³, hollow 10.1 mm³ (open through the scoop) |
| CB16 | Panthère pendant | 71.58 | 53.5 % | 37.84 (47.1 %) | 29.46 (58.8 %) | warn → warn → warn | warn · 13 masses · 13 feeders / warn · 8 masses · 10 feeders / warn · 15 masses · 16 feeders | wall 1.1, rail 1.4: scoop 1794.3 mm³, hollow 626.4 mm³ (open through the scoop) |
| CB17 | Panthère tassel earrings (pair) | 21.41 | 13.6 % | 20.33 (5.0 %) | 17.42 (18.6 %) | warn → warn → warn | warn · 17 masses · 10 feeders / warn · 17 masses · 10 feeders / warn · 23 masses · 14 feeders | wall 1.1, rail 1.4: scoop 0.0 mm³, hollow 219.5 mm³ (4 vents Ø1.0) |
| CB21 | panther-head open cuff | 66.39 | 7.6 % | 64.78 (2.4 %) | 59.2 (10.8 %) | warn → warn → warn | warn · 6 masses · 7 feeders / warn · 5 masses · 8 feeders / warn · 6 masses · 9 feeders | wall 1.1, rail 1.4: scoop 112.5 mm³, hollow 302.5 mm³ (open through the scoop) |

- **Where the 22k bound allows 25 %, the lightest version reaches it:** dragon 32.1 % (bound 29.3 %), CB16 58.8 %
  (bound 53.5 %), CB05 29.2 % (bound 23.2 %).
- On the other pieces the thicker 22k skin leaves less than 25 % to take.
- Every version is castability WARN with flow WARN.

## 5. Limits and follow-ups

- **Scale:** the bench meshes sit at nominal size (a 24 mm ring envelope), so CB05's bore is 9.7 mm and its grams are
  indicative. In a job the mesh is resized to the ordered size before lightening, and the walls stay in mm.
- **Dragon repair:** the training dragon was repaired with the post-#109 `engine/repair.py`. Before #109 the
  repair pockets made its input, and so every version, FAIL thickness. This was the only castability FAIL in the
  calibration, and it was not caused by lightening.
- **Recommended stays solid on thin or pre-hollowed pieces:** CB01, CB02, CB03, the panther and the mermaid. That is
  the right call there.
- **CB17 recommended stays solid:** every 1.2 / 1.5 candidate added porosity masses on the thin tassels, and the
  lightest saves 25.8 %.
- **Runtime:** 1–8 min per piece and karat, mostly the castability analyses. The ladder stops at the first passing
  wall.

Run it again: `uv run python analysis/sculpt_lightening/calibrate.py <train_dir> <bench_dir> <out_dir>` (set
`KARATS=18k,22k`), then `report.py <out_dir>/results.jsonl [karat]`.
