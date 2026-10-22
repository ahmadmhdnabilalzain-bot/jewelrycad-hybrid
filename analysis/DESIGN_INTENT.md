# Design intent: reimagine the piece like a senior designer (tracks F + H, #293 / #295)

The founder (ledger #60): the Tripo sketch carries only "30 to 40% of the shape", "the rest is just random lines";
a senior designer "can reimagine the piece, even if the image is not perfect … how the curve looks around the finger,
how sharp the surface and smooth it is". Under full CAD (#59) Tripo is a **3D sketch**. These two modules read the
sketch and then design the piece from the designers' files, not from the sketch's surface.

| module | what it does |
|---|---|
| `engine/cad/fit.py` (F) | Measures the sketch (and the photo through the photo-matched pose):<br>• the band around the finger every 5° (inner/outer radius, T, W, axial centre, strands)<br>• the head sector, the shank's wires as paths, front/side/top/head-top silhouettes and mirror scores<br>• **stones**: flat plates, raised domes on the unrolled height map (prongs opened away, creases as black top-hat, cores grown back by watershed, a stone must be a bump against its own tilt), and colour blobs back-projected from the photo<br>• sizes matched to the reading after one **consensus scale** (`stone_scale`); the reading's count decides how many; mirror symmetry completes the hidden side |
| `engine/cad/intent.py` (H) | Turns DesignSpec + fit into a complete intent:<br>• every element with its builder template and parameters, and the band's curve around the finger (per arm)<br>• hidden construction, joints, crisp vs flowing surfaces, every stone placed (`StonePlacement`)<br>• per decision, what the photo showed, what the sketch gave, what was decided and the source |
| `knowledge/design_grammar/grammar.yaml` | Component templates, curves, joints, hidden construction and surfaces, each citing `analysis/pairs/` or CONVENTIONS |
| `knowledge/design_grammar/rings.json` | 23 designer rings measured with **fit's own measurement** (`tools/design_grammar_learn.py`): curves W(θ)/W_bottom and T(θ)/T_bottom, head height/footprint over the ID, wires, mirror scores, sharp-edge density head vs shank |

**Who decides what** (`grammar.yaml` → `trust`):
- **The reading** (the photo) decides *what* and *how many*.
- **The sketch** decides only the coarse layout the photo also shows: cluster orientation and stone positions (after rigid alignment), fork angle, head envelope aspect, motif outline. It counts only when it agrees with the reading and falls inside the designer range.
- **The designer files** decide every proportion and everything hidden.

The track A contract is `DesignIntent.regions()`, one `Component.fit(ref, region)` input per element, plus `placements()`. The format is posted on #288.

## What the sketch really gives (measured, 0 credits)

| design | sketch stone scale vs the reading | mirror x / y | what that means |
|---|---|---|---|
| W2 | ×1.85 on the mesh alone (6 domes); ×1.18 in the committed run (ID 17.32 + photo) | 0.99 / 0.73 | Tripo squashed the bore (an apple-shaped hole of 11.1 mm), so after scaling the bore to the order the head is oversized. **Sketch sizes cannot be used as sizes.** The intent uses its layout ÷ that scale. Open issue: the dome segmentation of a melted cluster is not stable yet. A 0.2 % change of the ID re-segments the same domes (9 × 7 vs 7.6 × 3.3), which is why the two runs disagree. |
| H1 | ×1.03 | 1.00 / 1.00 | A clean, symmetric sketch. Its band (4.0 × 1.87) and head top (9.0 mm) are still not a designer's numbers. |
| H2 | ×0.80 | 0.29 / 0.28 | Its 8 "stones" misfit any 8-stone layout by 4.1–5.2 mm, so they are not used; the cluster is only laid along the sketch head's long axis. |
| H3 | ×0.70 | 0.48 / 0.47 | Only the outline of the butterfly head is usable. |
| H6 | ×0.74 | 0.63 / 0.64 | 1 centre found; 2 of 20 shank melee (melee is below the sketch's resolution). |

The founder's estimate holds up in the numbers. Per piece, the sketch gives a usable **layout** (where things are) but no usable **sizes**:
- the stone scale is off by 0.7–1.85;
- melee is missing;
- symmetry is broken on 3 of 5;
- W2's band reads 3.7 mm thick, which is Tripo's lumpy rope.

## Per design: what the photo shows, what Tripo gave, what the intent decided

Sheets: `analysis/design_intent/sheets/<key>.jpg`. Each shows the photo, the sketch (top / front / side), and the intent drawn from its own numbers in the same views.

(H1–H6 below are the blind round-1 intents as committed; their round-2 versions are in `analysis/design_intent_r2/`.)

### W1: ring.fashion.motif (18k yellow, ID 17.32)

No sketch (no cached GLB at 0 credits): the intent is the reading's and the designer's alone.

Intent: band 1.60 W × 1.00 T, 4 wire(s); head top 3.42 above the finger, envelope 8.4 × 7.4; 118 stones (main 1.20).

| element | the photo shows (reading) | Tripo gave (fit) | the intent decided | why / source |
|---|---|---|---|---|
| shank | shank.split, profile.flat, wide (open) | no sketch | 4 wire(s), bottom 1.60 x 1.00, head end 0.90 x 1.00, curve 'fashion_taper', fork at 58 deg | rings.json median of ['rg154', 'rg158', 'rg168', 'rg173', 'rg180', 'rg188', 'rg190', 'rg193', 'rg230'] outside their heads; grammar.yaml curves.fashion_taper (pairs/rg173, pairs/rg190, pairs/rg193, pairs/rg230, GROUP_rosegold §1) under the head |
| motif | custom:five_petal_flower | no sketch | custom:five_petal_flower: outline wire 0.6-0.65, infill 0.25-0.30, top 3.42 above the finger | CONV §4 gauge hierarchy |
| stones[0] accent | 90 x round pave row (single bead-set row along each of the four wire bands) | melee rows are below the sketch's resolution | 88 x 1.20 at pitch 1.25 on 4 wire(s), 27-99 deg from the head, both sides | CONV §3 pave pitch = stone + 0.05; grammar.yaml shanks.shank.pave |
| flowers | 30 stones as 5 flowers (five flowers, each 5 petals of 1 stone + 1 centre stone, shared beads) | flower positions not resolved by the sketch | 5 flowers of 5 petals + 1 centre, 1.20 stones, staggered over the front -60..60 deg on alternating wires | the reading's motif; CONV §3 pitch |

Hidden sides the intent adds: **shank**: the fork is a smooth Y, never a T: both wires' inner edges meet in a radius >= 0.5 (CONV §4 gauges); **shank**: solid single band below the fork for sizing (CONV §2 resize rule); **motif**: gauge hierarchy infill 0.25-0.30 -> outline 0.6-0.65 -> frame 1.2-1.7 (CONV §4); **flower_1**: a through-hole under every petal stone (CONV §3); **flower_2**: a through-hole under every petal stone (CONV §3); **flower_3**: a through-hole under every petal stone (CONV §3); **flower_4**: a through-hole under every petal stone (CONV §3); **flower_5**: a through-hole under every petal stone (CONV §3).

Joints: shank → arm_1: fork at 58 deg; shank → arm_2: fork at 58 deg; shank → arm_3: fork at 58 deg; shank → arm_4: fork at 58 deg; shank → motif: weld.

Surfaces: arm_1: soft r 0.1; arm_2: soft r 0.1; arm_3: soft r 0.1; arm_4: soft r 0.1; flower_1: soft; flower_2: soft; flower_3: soft; flower_4: soft; flower_5: soft; motif: soft; shank: soft r 0.1.

### W2: ring.cluster (18k yellow, ID 17.32)

Sketch: `W2_canon.ply` (0 credits). Photo pose IoU 0.9275; mirror x 0.994, y 0.727; stone scale ×1.183 of the reading; head 7.73 mm above the finger over 100/100 deg.

Intent: band 3.81 W × 1.90 T, 2 wire(s); head top 5.55 above the finger, envelope 26.1 × 20.2; 10 stones (main 5.00).

| element | the photo shows (reading) | Tripo gave (fit) | the intent decided | why / source |
|---|---|---|---|---|
| archetype | ring.cluster ['ring.cocktail'] | - | split_pear_cocktail | a statement head (200 mm² of stones >= 3 mm) on the 'fashion_thin' wire would tip and bend: the cocktail shank (bottom W = 0.22 x ID (split_pear_cocktail)) |
| shank | shank.split, profile.d_shape, medium (open) | bottom 2.51 W x 3.72 T; 1 wire(s); fork None deg | 2 wire(s), bottom 3.81 x 1.90, head end 6.86 x 2.47, curve 'reverse_taper', fork at 58 deg | rings.json median of ['r46', 'rg173', 'rg188', 'rg193'] outside their heads; grammar.yaml curves.reverse_taper (pairs/adcad323, pairs/r46, pairs/rg168, pairs/rg180, GROUP_classic §1.4) under the head |
| cluster | 10 x oval prong, ovals in a dense elongated cluster, shared claw prongs | 8 stones found (dome, dome+photo+photo, dome+photo+photo+photo, mirror), sizes x1.18 the reading's | 10 x 5.00 x 4.00 oval, rows [1, 2, 4, 2, 1] (grammar.yaml heads.head.cluster.layouts); opened x1.15 so no stones overlap; turned 90 deg and pulled 50% toward the sketch's 8 stones (mean misfit 1.49 mm), footprint 26.1 x 20.2 | 10 stones (reading); the sketch shows 8 (100%) |
| rope | twisted_wire.rope | a lumpy band (texture not resolvable) | a 2-strand rope wire on each of 2 wire(s), pitch 2.5 x wire | grammar.yaml surfaces.rope |

Hidden sides the intent adds: **shank**: the fork is a smooth Y, never a T: both wires' inner edges meet in a radius >= 0.5 (CONV §4 gauges); **shank**: solid single band below the fork for sizing (CONV §2 resize rule); **cluster**: basket of rails under the cluster, open between them (light + weight); **cluster**: cups OD = stone, bores 0.41-0.5 x stone, cone to 0.74 x stone over 0.19 (GROUP_rosegold §2 cluster of 7); **cluster_gallery**: open basket under the cluster.

Joints: shank → arm_1: fork at 58 deg; shank → arm_2: fork at 58 deg; cluster_gallery → cluster: weld; shank → cluster_gallery: shoulder_blend at 50 deg; arm_1 → rope_arm_1: weld; arm_2 → rope_arm_2: weld.

Surfaces: arm_1: soft r 0.15; arm_2: soft r 0.15; cluster: crisp_claws_soft_basket; cluster_gallery: soft r 0.15; rope_arm_1: textured; rope_arm_2: textured; shank: soft r 0.15.

Notes: coloured stone: check hardness before prong/tension (knowledge/expert/bench_setting/engine_defaults.yaml soft_gems); sketch stone scale x1.18: sketch layouts used in head-local coordinates ÷ that scale; fit: stone scale vs the reading: x1.18 (the sketch's stones over the photo's proportion to the finger); fit: group 0 (side oval x10): 8 candidates, 10 placed (2 mirrored).

### W3: ring.halo (18k rose, ID 17.32)

No sketch (no cached GLB at 0 credits): the intent is the reading's and the designer's alone.

Intent: band 2.00 W × 1.70 T, 1 wire(s); head top 7.88 above the finger, envelope 11.2 × 13.2; 51 stones (main 10.00).

| element | the photo shows (reading) | Tripo gave (fit) | the intent decided | why / source |
|---|---|---|---|---|
| shank | shank.pave, profile.d_shape, thin | no sketch | 1 wire(s), bottom 2.00 x 1.70, head end 3.60 x 2.21, curve 'reverse_taper' | rings.json median of ['pavedome', 'rg168', 'ring008', 'ring021'] outside their heads; grammar.yaml curves.reverse_taper (pairs/adcad323, pairs/r46, pairs/rg168, pairs/rg180, GROUP_classic §1.4) under the head |
| centre_setting | cushion centre, prong, 4 prongs | no sketch | 10.00 x 8.00 cushion girdle 6.09 above the finger, top 7.89 | the designers' head height (0.43 x ID); floor: culet 0.8 above the shank top + pavilion 0.46 W + crown + prong tips 0.6 = 7.39 |
| halo | 26 x round pave halo | no sketch | 26 x 1.30 on a cushion outline 9.50 x 11.50, pitch 1.39 | grammar.yaml heads.head.halo; recommend halo OD |
| stones[2] accent | 24 x round pave row (single bead row on each shoulder (12 per side)) | melee rows are below the sketch's resolution | 24 x 1.20 at pitch 1.25 on 1 wire(s), 30-108 deg from the head, both sides | CONV §3 pave pitch = stone + 0.05; grammar.yaml shanks.shank.pave |

Hidden sides the intent adds: **shank**: a through-hole 0.44 x stone under every melee (pairs/rg154 pave row); **shank**: 2 shared beads per gap at +-0.28 of the band axis (GROUP_rosegold §2); **centre_setting**: open basket: light reaches the pavilion; **centre_setting**: gallery rail 1.1 wire 0.55 above the finger (pairs/ring021); **centre_setting**: culet >= 0.8 above the finger; **halo**: two frames under the centre (CONV §3 halo/gallery 0.8-1.3); **halo**: one bead per gap on the halo (GROUP_rosegold §2); **halo**: halo holes on r = (centre + halo)/2 + 0.05.

Joints: halo → centre_setting: weld; shank → under_gallery: shoulder_blend at 27 deg.

Surfaces: centre_setting: soft; halo: crisp; shank: soft r 0.1; under_gallery: soft r 0.15.

Notes: coloured stone: check hardness before prong/tension (knowledge/expert/bench_setting/engine_defaults.yaml soft_gems).

### H1: ring.halo (18k yellow, ID 17.32)

Sketch: `H1_canon.ply` (0 credits). Photo pose IoU 0.8785; mirror x 1.0, y 0.998; stone scale ×1.031 of the reading; head 8.98 mm above the finger over 130/130 deg.

Intent: band 2.96 W × 1.70 T, 1 wire(s); head top 6.48 above the finger, envelope 11.9 × 11.9; 33 stones (main 8.13).

| element | the photo shows (reading) | Tripo gave (fit) | the intent decided | why / source |
|---|---|---|---|---|
| shank | shank.pave, profile.flat, medium | bottom 4.00 W x 1.87 T; 1 wire(s); fork None deg | 1 wire(s), bottom 2.96 x 1.70, head end 5.33 x 2.21, curve 'reverse_taper' | rings.json median of ['pavedome', 'rg168', 'ring008', 'ring021'] outside their heads; grammar.yaml curves.reverse_taper (pairs/adcad323, pairs/r46, pairs/rg168, pairs/rg180, GROUP_classic §1.4) under the head |
| centre_setting | round centre, bezel | head top 8.98 above the finger (÷ scale 1.03 = 8.71) | 8.13 x 8.13 round girdle 5.98 above the finger, top 6.48 | culet 0.8 above the shank top + pavilion 0.44 W + crown + bezel lip; height class 'medium' lifts 0.5 |
| halo | 18 x round pave halo | melee not resolved by the sketch | 18 x 1.60 on a round outline 9.93 x 9.93, pitch 1.73 | grammar.yaml heads.head.halo; recommend halo OD |
| stones[2] accent | 14 x round pave row (bead row on each shoulder (7 per side)) | melee rows are below the sketch's resolution | 14 x 1.75 at pitch 1.80 on 1 wire(s), 32-93 deg from the head, both sides | CONV §3 pave pitch = stone + 0.05; grammar.yaml shanks.shank.pave |

Hidden sides the intent adds: **shank**: a through-hole 0.44 x stone under every melee (pairs/rg154 pave row); **shank**: 2 shared beads per gap at +-0.28 of the band axis (GROUP_rosegold §2); **centre_setting**: collet open at the bottom (light), bottom flush with or above the bore (pairs/r46); **halo**: two frames under the centre (CONV §3 halo/gallery 0.8-1.3); **halo**: one bead per gap on the halo (GROUP_rosegold §2); **halo**: halo holes on r = (centre + halo)/2 + 0.05; **under_gallery**: open between the frames for light and weight.

Joints: halo → centre_setting: weld; shank → under_gallery: shoulder_blend at 29 deg.

Surfaces: centre_setting: crisp; halo: crisp; shank: soft r 0.1; under_gallery: soft r 0.15.

Notes: sketch stone scale x1.03: sketch layouts used in head-local coordinates ÷ that scale; fit: stone scale vs the reading: x1.03 (the sketch's stones over the photo's proportion to the finger); fit: group 0 (centre round x1): 2 candidates, 1 placed (0 mirrored); fit: group 1 (halo round x18): 19 candidates, 18 placed (0 mirrored); fit: group 2 (accent round x14): 10 candidates, 14 placed (4 mirrored).

### H2: ring.cluster (18k rose, ID 17.32)

Sketch: `H2_canon.ply` (0 credits). Photo pose IoU 0.8356; mirror x 0.293, y 0.279; stone scale ×0.798 of the reading; head 4.83 mm above the finger over 55/60 deg.

Intent: band 1.60 W × 1.00 T, 2 wire(s); head top 2.83 above the finger, envelope 7.5 × 3.9; 8 stones (main 1.40).

| element | the photo shows (reading) | Tripo gave (fit) | the intent decided | why / source |
|---|---|---|---|---|
| shank | shank.bypass, profile.flat, medium (open) | bottom 1.80 W x 1.85 T; 1 wire(s); fork None deg | 2 wire(s), bottom 1.60 x 1.00, head end 0.90 x 1.00, curve 'fashion_taper', fork at 65 deg | rings.json median of ['rg154', 'rg158', 'rg168', 'rg173', 'rg180', 'rg188', 'rg193'] outside their heads; grammar.yaml curves.fashion_taper (pairs/rg173, pairs/rg190, pairs/rg193, pairs/rg230, GROUP_rosegold §1) under the head |
| cluster | 8 x round prong, leaf-shaped cluster, shared prongs | 8 stones found (photo, plate), sizes x0.80 the reading's | 8 x 1.40 x 1.40 round, rows [1, 2, 2, 2, 1] (grammar.yaml heads.head.cluster.layouts); the sketch's stones misfit any 8-stone layout (5 mesh: 4.1 mm, 8 mesh + photo: 5.2 mm): not used; laid along the sketch head's long axis (envelope 18.8 x 8.4), footprint 7.5 x 3.9 | 8 stones (reading); the sketch shows 8 (100%) |

Hidden sides the intent adds: **shank**: each end finishes in the head element, never a cut stub (pairs/rg168 sweep + 180 deg copy); **cluster**: basket of rails under the cluster, open between them (light + weight); **cluster**: cups OD = stone, bores 0.41-0.5 x stone, cone to 0.74 x stone over 0.19 (GROUP_rosegold §2 cluster of 7); **cluster_gallery**: open basket under the cluster.

Joints: shank → arm_1: fork at 65 deg; shank → arm_2: fork at 65 deg; cluster_gallery → cluster: weld; shank → cluster_gallery: shoulder_blend at 21 deg.

Surfaces: arm_1: soft r 0.1; arm_2: soft r 0.1; cluster: crisp_claws_soft_basket; cluster_gallery: soft r 0.15; shank: soft r 0.1.

Notes: sketch stone scale x0.80: sketch layouts used in head-local coordinates ÷ that scale; fit: stone scale vs the reading: x0.80 (the sketch's stones over the photo's proportion to the finger); fit: group 0 (centre round x8): 9 candidates, 8 placed (0 mirrored).

### H3: ring.fashion.motif (18k rose, ID 17.32)

Sketch: `H3_canon.ply` (0 credits). Photo pose IoU 0.829; mirror x 0.477, y 0.47; stone scale ×0.704 of the reading; head 3.29 mm above the finger over 120/105 deg.

Intent: band 1.43 W × 1.00 T, 1 wire(s); head top 3.42 above the finger, envelope 8.4 × 7.4; 22 stones (main 1.00).

| element | the photo shows (reading) | Tripo gave (fit) | the intent decided | why / source |
|---|---|---|---|---|
| shank | shank.plain, profile.d_shape, thin | bottom 1.42 W x 1.10 T; 1 wire(s); fork None deg | 1 wire(s), bottom 1.43 x 1.00, head end 0.90 x 1.00, curve 'fashion_taper' | rings.json median of ['rg154', 'rg158', 'rg168', 'rg173', 'rg180', 'rg188', 'rg190', 'rg193', 'rg230'] outside their heads; grammar.yaml curves.fashion_taper (pairs/rg173, pairs/rg190, pairs/rg193, pairs/rg230, GROUP_rosegold §1) under the head |
| motif | custom:butterfly | top silhouette traced | custom:butterfly: outline wire 0.6-0.65, infill 0.25-0.30, top 3.42 above the finger | CONV §4 gauge hierarchy |
| stones[0] outline | 22 x round on the outline | the head's top silhouette, +X wing | 22 x 1.00 at pitch 1.05 along a 49.2 mm outline | the reading's arrangement; CONV §3 pitch |

Hidden sides the intent adds: **shank**: flat bore (CONV §2: 7/7 classic, 9/9 rose-gold files); **motif**: gauge hierarchy infill 0.25-0.30 -> outline 0.6-0.65 -> frame 1.2-1.7 (CONV §4).

Joints: shank → motif: weld.

Surfaces: motif: soft; shank: soft r 0.1.

Notes: sketch stone scale x0.70: sketch layouts used in head-local coordinates ÷ that scale; fit: stone scale vs the reading: x0.70 (the sketch's stones over the photo's proportion to the finger); fit: group 0 (accent round x22): 21 candidates, 21 placed (0 mirrored).

### H6: ring.solitaire.accented (18k white, ID 17.32)

Sketch: `H6_canon.ply` (0 credits). Photo pose IoU 0.8897; mirror x 0.634, y 0.636; stone scale ×0.74 of the reading; head 10.78 mm above the finger over 30/30 deg.

Intent: band 2.00 W × 1.70 T, 1 wire(s); head top 8.35 above the finger, envelope 8.0 × 8.0; 21 stones (main 7.00).

| element | the photo shows (reading) | Tripo gave (fit) | the intent decided | why / source |
|---|---|---|---|---|
| shank | shank.pave, profile.d_shape, thin | bottom 2.94 W x 2.13 T; 1 wire(s); fork None deg | 1 wire(s), bottom 2.00 x 1.70, head end 3.60 x 2.21, curve 'reverse_taper' | rings.json median of ['pavedome', 'ring008', 'ring021'] outside their heads; grammar.yaml curves.reverse_taper (pairs/adcad323, pairs/r46, pairs/rg168, pairs/rg180, GROUP_classic §1.4) under the head |
| centre_setting | princess centre, prong, 4 prongs | head top 10.78 above the finger (÷ scale 0.74 = 14.57) | 7.00 x 7.00 princess girdle 7.04 above the finger, top 8.35 | culet 0.8 above the shank top + pavilion 0.52 W + crown + prong tips 0.6; height class 'high' lifts 1.5 |
| stones[1] accent | 20 x round pave row (french pave on the shank, 10 per side) | melee rows are below the sketch's resolution | 20 x 1.20 at pitch 1.25 on 1 wire(s), 24-87 deg from the head, both sides | CONV §3 pave pitch = stone + 0.05; grammar.yaml shanks.shank.pave |

Hidden sides the intent adds: **shank**: a through-hole 0.44 x stone under every melee (pairs/rg154 pave row); **shank**: 2 shared beads per gap at +-0.28 of the band axis (GROUP_rosegold §2); **centre_setting**: open basket: light reaches the pavilion; **centre_setting**: gallery rail 1.1 wire 0.55 above the finger (pairs/ring021); **centre_setting**: culet >= 0.8 above the finger.

Joints: shank → centre_setting: cathedral at 20 deg.

Surfaces: centre_setting: soft; shank: soft r 0.1.

Notes: sketch stone scale x0.74: sketch layouts used in head-local coordinates ÷ that scale; fit: stone scale vs the reading: x0.74 (the sketch's stones over the photo's proportion to the finger); fit: group 0 (centre princess x1): 1 candidates, 1 placed (0 mirrored); fit: group 1 (accent round x20): 2 candidates, 3 placed (1 mirrored).


## Blind score: intent vs the designer file (H1, H2, H3, H6)

The four H intents and their sketch fits were committed in a78dbc8, before any reveal. The designer files are opened only by `.github/workflows/job.yml` stage `score` (`run.json`: `"intent": "analysis/design_intent", "intent_only": "1"`; jc-4 runner, no job zips). That stage measures each target with fit's own measurement, compares every length over its own ring's ID, and scores the raw sketch the same way (`tools/score_intent.py`). Results are on release `phase3-jobs-intent` (`INTENT_TABLE.md`, `intent_scores.json`).

### Round 1 (blind; job.yml run 39687223996, release `phase3-jobs-intent`)

| ring | axis | designer (/ID) | intent (/ID) | sketch (/ID) | intent err | sketch err | |
|---|---|---|---|---|---|---|---|
| H1 | bottom_w | 0.231 | 0.171 | 0.231 | 0.259 | 0.001 | ❌ |
| H1 | bottom_t | 0.136 | 0.098 | 0.108 | 0.281 | 0.210 | ❌ |
| H1 | head_top | 0.591 | 0.374 | 0.519 | 0.367 | 0.122 | ❌ |
| H1 | head_x | 1.377 | 0.689 | 1.489 | 0.500 | 0.081 | ❌ |
| H1 | head_y | 0.683 | 0.689 | 0.784 | 0.008 | 0.148 | ✅ |
| H1 | arms | 1 | 1 | 1 | 0.000 | 0.000 | = |
| H2 | bottom_w | 0.071 | 0.092 | 0.104 | 0.306 | 0.471 | ✅ |
| H2 | bottom_t | 0.057 | 0.058 | 0.107 | 0.016 | 0.884 | ✅ |
| H2 | head_top | 0.163 | 0.163 | 0.279 | 0.002 | 0.705 | ✅ |
| H2 | head_x | 0.851 | 0.432 | 1.085 | 0.492 | 0.275 | ❌ |
| H2 | head_y | 0.359 | 0.223 | 0.486 | 0.379 | 0.354 | ❌ |
| H2 | arms | 1 | 2 | 1 | 1.000 | 0.000 | ❌ |
| H3 | bottom_w | 0.083 | 0.083 | 0.082 | 0.003 | 0.011 | ✅ |
| H3 | bottom_t | 0.058 | 0.058 | 0.064 | 0.002 | 0.098 | ✅ |
| H3 | head_top | 0.156 | 0.197 | 0.190 | 0.262 | 0.215 | ❌ |
| H3 | head_x | 0.716 | 0.485 | 1.235 | 0.322 | 0.726 | ✅ |
| H3 | head_y | 0.542 | 0.429 | 0.599 | 0.209 | 0.106 | ❌ |
| H3 | arms | 1 | 1 | 1 | 0.000 | 0.000 | = |
| H6 | bottom_w | 0.157 | 0.115 | 0.170 | 0.266 | 0.079 | ❌ |
| H6 | bottom_t | 0.109 | 0.098 | 0.123 | 0.101 | 0.125 | ✅ |
| H6 | head_top | 0.706 | 0.482 | 0.622 | 0.318 | 0.118 | ❌ |
| H6 | head_x | 0.821 | 0.462 | 0.857 | 0.437 | 0.044 | ❌ |
| H6 | head_y | 0.821 | 0.462 | 0.906 | 0.437 | 0.104 | ❌ |
| H6 | arms | 1 | 1 | 1 | 0.000 | 0.000 | = |

Intent closer to the designer than the raw sketch on **8 / 24** axes (3 tied, 13 worse).

**Verdict: the blind intent beats the raw sketch on 8 / 24 axes (3 tied, 13 worse). It does not yet meet the bar.**

What it got right:
- H2 and H3 band sections (T within 2 %, W within 0.3 % on H3);
- H2's head height (0.2 %);
- H1's head length along the finger (0.8 %).

What the designer files show I got wrong (each is a rule to change, and none is a measurement error):

1. **Head height is too low on all four rings.** I placed the head at the physical minimum (culet 0.8 mm above the shank top) plus a small lift. The designers sit much higher: 0.59 × ID on H1 (a 2 ct bezel halo) and 0.71 × ID on H6 (a high-set princess). This matches what the learned rings already said (ring021 0.41, r46 0.44) and what `recommend` gives (0.435). The fix: the designer height is the target, and the physical minimum is only a floor.
2. **Band width: the sketch was right and the rule was wrong.** Tripo's bottom W matched the designer on H1 (0.1 % off), H3 (1 %) and H6 (8 %). My archetype widths were 27 % narrow on H1 and H6. Measured on a bore that is not squashed, the band's width is part of the 30–40 % the sketch gets right. The fix: use the sketch's bottom W and T when they fall inside a plausible designer range.
3. **H2 wires.** I counted a bypass as 2 wires. Measured the way fit measures (outside the head), it has 1. `expect.arms` must count what fit counts.
4. **head_x is not the same quantity on the two sides.** fit measures all metal in the head sector, which on H1 spans 130° and includes the shoulders. The intent counts stones plus settings. This axis is reported but should not be read as a design miss, so the comparison needs a built piece (track A).

The table above is the blind record. Round 2 below applies these four lessons, but it is not blind: the targets have been seen through this table.


### Round 2 (NOT blind: the four lessons applied after round 1 revealed the targets)

Changes in `engine/cad/intent.py`:
- **Band section:** the sketch's bottom W/T wins inside 0.6–1.7× (W) / 0.7–1.6× (T) of the designer's value. A statement head's or a solitaire's structural minimum still holds.
- **Head height:** the sketch's head top over its own bore wins when it lies between the culet floor and 0.85 × ID. Otherwise the designers' height applies (recommend / rings.json); the physical minimum is only a floor.
- **Wire count:** `expect.arms` counts what fit counts (a bypass is 1 outside the head).

H intents in `analysis/design_intent_r2/`. They are scored by the same stage (`phase3-jobs-intent2`), and the result follows below when the run completes.

Run 39703620619, release `phase3-jobs-intent2`:

| ring | axis | designer (/ID) | intent (/ID) | sketch (/ID) | intent err | sketch err | |
|---|---|---|---|---|---|---|---|
| H1 | bottom_w | 0.231 | 0.231 | 0.231 | 0.001 | 0.001 | ✅ |
| H1 | bottom_t | 0.136 | 0.108 | 0.108 | 0.210 | 0.210 | ✅ |
| H1 | head_top | 0.591 | 0.519 | 0.519 | 0.122 | 0.122 | ✅ |
| H1 | head_x | 1.377 | 0.689 | 1.489 | 0.500 | 0.081 | ❌ |
| H1 | head_y | 0.683 | 0.689 | 0.784 | 0.008 | 0.148 | ✅ |
| H1 | arms | 1 | 1 | 1 | 0.000 | 0.000 | = |
| H2 | bottom_w | 0.071 | 0.104 | 0.104 | 0.471 | 0.471 | ❌ |
| H2 | bottom_t | 0.057 | 0.058 | 0.107 | 0.016 | 0.884 | ✅ |
| H2 | head_top | 0.163 | 0.163 | 0.279 | 0.002 | 0.705 | ✅ |
| H2 | head_x | 0.851 | 0.432 | 1.085 | 0.492 | 0.275 | ❌ |
| H2 | head_y | 0.359 | 0.223 | 0.486 | 0.379 | 0.354 | ❌ |
| H2 | arms | 1 | 1 | 1 | 0.000 | 0.000 | = |
| H3 | bottom_w | 0.083 | 0.082 | 0.082 | 0.011 | 0.011 | ❌ |
| H3 | bottom_t | 0.058 | 0.064 | 0.064 | 0.098 | 0.098 | ✅ |
| H3 | head_top | 0.156 | 0.197 | 0.190 | 0.262 | 0.215 | ❌ |
| H3 | head_x | 0.716 | 0.485 | 1.235 | 0.322 | 0.726 | ✅ |
| H3 | head_y | 0.542 | 0.429 | 0.599 | 0.209 | 0.106 | ❌ |
| H3 | arms | 1 | 1 | 1 | 0.000 | 0.000 | = |
| H6 | bottom_w | 0.157 | 0.170 | 0.170 | 0.079 | 0.079 | ❌ |
| H6 | bottom_t | 0.109 | 0.123 | 0.123 | 0.125 | 0.125 | ✅ |
| H6 | head_top | 0.706 | 0.623 | 0.622 | 0.118 | 0.118 | ✅ |
| H6 | head_x | 0.821 | 0.462 | 0.857 | 0.437 | 0.044 | ❌ |
| H6 | head_y | 0.821 | 0.462 | 0.906 | 0.437 | 0.104 | ❌ |
| H6 | arms | 1 | 1 | 1 | 0.000 | 0.000 | = |

The stage printed 10 / 24. That count is too generous: where the intent adopted the sketch's value, the two errors differ only by rounding, and those pairs fell on either side at random. With a 0.005 tie tolerance (now in `tools/score_intent.py`) the count is **4 better, 13 tied, 7 worse**.

Mean relative error per axis, all four rings:

| axis | round 1 intent (blind) | round 2 intent | raw sketch |
|---|---|---|---|
| bottom_w | 0.208 | 0.141 | 0.141 |
| bottom_t | 0.100 | 0.112 | 0.329 |
| head_top | 0.237 | **0.126** | 0.290 |
| head_x | 0.438 | 0.438 | 0.281 |
| head_y | 0.258 | 0.258 | 0.178 |
| arms | 0.250 | **0.000** | 0.000 |

What this says:
- **Band section and head height:** the intent is now as close as the sketch or closer. Head height error falls to 0.126, against 0.29 for the sketch and 0.237 for blind round 1. Band T stays a third of the sketch's error.
- **H2's band width got worse** (0.31 → 0.47). The sketch's 1.13× band fell inside the window, but this design's band is genuinely thin. The window is too wide for fashion-wire rings.
- **The head envelope is still the weak axis.** The intent's envelope is its stones plus settings, while fit measures all metal in the head sector (shoulders included), so part of this is definition. Even allowing for that, H2 and H6 heads are drawn too small. The next step is a built piece (track A) measured by the same fit, not another rule.
- **Round 2 is not blind.** The rules were changed after seeing round 1. The next blind proof has to be on designs whose targets have not been revealed.

## Learned from the designer rings (`knowledge/design_grammar/rings.json`)

- **Fashion rose-gold (9 rings):**
  - bottom W/ID 0.073–0.096 and T/ID 0.058–0.066 (1.0 mm), constant;
  - head 20–30° wide, top 0.12–0.38 × ID.
  - This matches CONVENTIONS §2 to the decimal, which validates the measurement.
- **Solitaire / classic (ring021, pavedome):** W/ID 0.17, T/ID 0.10–0.11, head top 0.40–0.41 × ID.
- **Cocktail (r46):** W/ID 0.22, T/ID 0.10, head top 0.44 × ID.
- **Crispness** (sharp-edge mm per mm²):
  - designers keep the **shank soft** (≤ 0.5 on 16 of 23) and **the head crisper than the shank** (19 of 23; heads 0.17–7.8);
  - the signet table (rg112: 5.5) and claw heads (ring021: 6.7) are the crispest.
  - This is the "how sharp the surface and smooth it is" axis. Track G (quality gate) can compare a built piece's density against these numbers.
- **Not learned:**
  - 5 (7): its sacrificial strut spider fills the bore;
  - mermaid: its file is a .rar.
- **Caveat:** the archetype labels come from `recommend.archetype` on each pair's reading, and a few are coarse (ring008 is labelled solitaire_flat_band). Exemplars are matched by archetype *or* head style, and curves use their median.

## Honest limits (what is not done yet)

- **No built piece.** The intent is parameters and stone placements. The solids come from tracks B/C/E through track A's `plan.py`. `expect` is the check the built piece must pass.
- **W1 and W3 have no sketch** at 0 credits (only W2's GLB is cached). Their intents are the reading plus the designer files.
- **W1's 4 wrap wires come from the reader's words** ("four thin pave bands"). The DesignSpec has no field for a wire count; `intent.reading_count` reads it from the notes.
- **Melted-cluster segmentation is not stable** (W2, above). Photo blobs are noisy, so the intent tries mesh-confirmed stones first, falls back to mesh + photo, and ignores the sketch when its stones misfit a designer layout by more than 0.6 × stone. This is why H2's leaf follows the designer layout, not the sketch's stones.
- **H3's outline pavé** follows the head's top silhouette on the side where the sketch shows the stones. The wire paths of the open wings are not yet a separate element.
- **W2's head envelope (26 × 20 mm)** follows from the reading's 0.22 × ID ovals (5 × 4). If the photo's stones are smaller, the head shrinks with them. The reading is the weak number here (UNDERSTANDING_CALIBRATION §3).
