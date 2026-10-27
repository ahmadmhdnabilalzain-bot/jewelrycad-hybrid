# Track B pass bar (#289): the measured table

Built by `engine/cad/heads.py`, measured by `uv run python tools/track_b_bar.py --jobs 4 --json out.json` (114 variants: head family x cut x 3 sizes; B1-B6 on the built solid; B5 on the cut table). Full run in-session, then the 54 claw / halo rows re-run on the final heads (claw sphere tessellation, tab tips). Raw numbers: `track_b_bar.json`.

## B7: catalogue sheets

Every head family × cut of the bar at the medium size (38 variants), each mounted on a plain US 7 band, 18k yellow,
rendered in-session by the job's Blender scene (preview preset, hero view), in both render options:

| option | whole ring | the heads at detail scale |
|---|---|---|
| with stones | `catalogue_bar.jpg` | `catalogue_bar_heads.jpg` |
| metal only (empty seats) | `catalogue_bar_metal.jpg` | `catalogue_bar_metal_heads.jpg` |

`uv run python analysis/cad_heads/catalogue.py OUT --bar [--metal-only]`. All 76 renders: one watertight body each, no
error (`report_bar.json`, `report_bar_metal.json`). The princess renders as a brilliant (chevron pavilion mains,
`render.brilliant_fancy_mesh`), not a step cut.

## B8: packed clusters (W2, H2; the coordinator's addition)

`engine/cad/intent.py cluster_slots` packs a cluster's stones edge to edge (0.06 mm) in a marquise outline. Rows
run across the long axis; each row is a run of touching stones; a row one stone wider or narrower nests half a
stone over, and equal rows nest or stack. Row widths rise then fall a stone at a time, or end in a tip stone set on
a 3-row. The outline is mirror-symmetric about the finger's mid-plane when the reading is, and lies the way the
reading's words say, else the way the sketch's stones fit, else along the sketch envelope. The stones are never
pulled toward the sketch. `plan.build_cluster_open` gives the claws `heads.retainer_top` and domed tips, keeps the
ordered stone material, and stands the cluster on posts from its outermost basket wires over the band.

| sample | layout | no overlap / every stone touching | seated (B1) | in metal (B2) | claw tops (B3) | bodies | compare head_outline (photo / CAD) |
|---|---|---|---|---|---|---|---|
| W2 (10 ovals 5 x 4) | rows 1-2-3-3-1, 13.1 x 24.9 mm along the finger | yes / yes (0.06) | 10/10, 0 floating | 0.0 % | 0.73-0.75 over the girdle | 1 | marquise / marquise (was cross) |
| H2 (8 rounds 1.4) | rows 1-2-2-2-1 along the band | yes / yes (0.06) | 8/8, 0 floating | 0.72 % | 0.80 over the seat | 1 | marquise / marquise (was oval) |

Open (not track B): H2's cluster should turn with the bypass eye's diagonal (the head frame knows only along / across
the band); W2's band shows a torn groove (track C's rope arms); W2's pink CZ reads more saturated than the photo.

## Quality gate (track G) on the plan builds

`uv run python tools/quality_gate_samples.py --inputs DIR --keys W3,H1 --override head_height=low` (the job's
step_cad_intent, step_cad_build, castability, step_quality): `quality_gate_W3_H1.json`.

| sample | stones | verdict | stones | gauges | surface | detail | edges | provenance |
|---|---|---|---|---|---|---|---|---|
| W3 | 52 | **pass** | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| H1 | 34 | escalate | ✅ | ✅ | ✅ | ❌ turn p95 6.1 > 5 | ✅ | ✅ |

Every halo, pave and centre stone is retained on both. H1's detail fail is its pave shank's swept surface (5.3-6.2 deg
p95 at a 5 / 4 / 3 deg tessellation alike), the band sweep's, not a head's.

**Summary:** {'B1': '114/114', 'B2': '114/114', 'B3': '114/114', 'B4': '51/51', 'B6': '114/114', 'B5': '9/9', 'errors': 0}

| head | cut | size | W×L | stones | B1 seated / floating | B2 max in metal | B3 prong / bead / top | B4 vs designer | B6 body / cast / finish |
|---|---|---|---|---|---|---|---|---|---|
| claw | round | S | 3.0×3.0 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 0.6 / None / 0.611–0.611 | n/a | ✅ 1 / warn / pass |
| claw | round | M | 6.0×6.0 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 1.02 / None / 0.794–0.794 | n/a | ✅ 1 / warn / pass |
| claw | round | L | 9.0×9.0 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 1.08 / None / 0.82–0.82 | n/a | ✅ 1 / warn / pass |
| claw | oval | S | 3.0×4.2 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 0.6 / None / 0.611–0.611 | n/a | ✅ 1 / warn / pass |
| claw | oval | M | 6.0×8.4 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 1.02 / None / 0.794–0.794 | n/a | ✅ 1 / warn / pass |
| claw | oval | L | 9.0×12.6 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 1.08 / None / 0.82–0.82 | n/a | ✅ 1 / warn / pass |
| claw | pear | S | 3.0×4.65 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 0.6 / None / 0.611–0.611 | n/a | ✅ 1 / warn / pass |
| claw | pear | M | 6.0×9.3 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 1.02 / None / 0.794–0.794 | n/a | ✅ 1 / warn / pass |
| claw | pear | L | 9.0×13.95 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 1.08 / None / 0.82–0.82 | n/a | ✅ 1 / warn / pass |
| claw | marquise | S | 3.0×6.0 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 0.6 / None / 0.611–0.611 | n/a | ✅ 1 / warn / pass |
| claw | marquise | M | 6.0×12.0 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 1.02 / None / 0.794–0.794 | n/a | ✅ 1 / warn / pass |
| claw | marquise | L | 9.0×18.0 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 1.08 / None / 0.82–0.82 | n/a | ✅ 1 / warn / pass |
| claw | cushion | S | 3.0×3.3 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 0.6 / None / 0.611–0.611 | n/a | ✅ 1 / pass / pass |
| claw | cushion | M | 6.0×6.6 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 1.02 / None / 0.794–0.794 | n/a | ✅ 1 / warn / pass |
| claw | cushion | L | 9.0×9.9 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 1.08 / None / 0.82–0.82 | n/a | ✅ 1 / warn / pass |
| claw | princess | S | 3.0×3.0 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 0.6 / None / 0.611–0.611 | n/a | ✅ 1 / warn / pass |
| claw | princess | M | 6.0×6.0 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 1.02 / None / 0.794–0.794 | n/a | ✅ 1 / warn / pass |
| claw | princess | L | 9.0×9.0 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 1.08 / None / 0.82–0.82 | n/a | ✅ 1 / warn / pass |
| claw | emerald | S | 3.0×4.2 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 0.6 / None / 0.611–0.611 | n/a | ✅ 1 / warn / pass |
| claw | emerald | M | 6.0×8.4 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 1.02 / None / 0.794–0.794 | n/a | ✅ 1 / warn / pass |
| claw | emerald | L | 9.0×12.6 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 1.08 / None / 0.82–0.82 | n/a | ✅ 1 / warn / pass |
| claw | radiant | S | 3.0×3.75 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 0.6 / None / 0.611–0.611 | n/a | ✅ 1 / warn / pass |
| claw | radiant | M | 6.0×7.5 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 1.02 / None / 0.794–0.794 | n/a | ✅ 1 / warn / pass |
| claw | radiant | L | 9.0×11.25 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 1.08 / None / 0.82–0.82 | n/a | ✅ 1 / warn / pass |
| claw | asscher | S | 3.0×3.0 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 0.6 / None / 0.611–0.611 | n/a | ✅ 1 / pass / pass |
| claw | asscher | M | 6.0×6.0 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 1.02 / None / 0.794–0.794 | n/a | ✅ 1 / warn / pass |
| claw | asscher | L | 9.0×9.0 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 1.08 / None / 0.82–0.82 | n/a | ✅ 1 / warn / pass |
| bezel | round | S | 3.0×3.0 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ None / None / 0.25–0.25 | n/a | ✅ 1 / pass / pass |
| bezel | round | M | 6.0×6.0 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ None / None / 0.25–0.25 | n/a | ✅ 1 / warn / pass |
| bezel | round | L | 9.0×9.0 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ None / None / 0.25–0.25 | n/a | ✅ 1 / warn / pass |
| bezel | oval | S | 3.0×4.2 | 1 | ✅ 100.0 % / 0 | ✅ 0.04 % | ✅ None / None / 0.25–0.25 | n/a | ✅ 1 / pass / pass |
| bezel | oval | M | 6.0×8.4 | 1 | ✅ 100.0 % / 0 | ✅ 0.04 % | ✅ None / None / 0.25–0.25 | n/a | ✅ 1 / warn / pass |
| bezel | oval | L | 9.0×12.6 | 1 | ✅ 100.0 % / 0 | ✅ 0.04 % | ✅ None / None / 0.25–0.25 | n/a | ✅ 1 / warn / pass |
| bezel | pear | S | 3.0×4.65 | 1 | ✅ 100.0 % / 0 | ✅ 0.01 % | ✅ None / None / 0.25–0.25 | n/a | ✅ 1 / pass / pass |
| bezel | pear | M | 6.0×9.3 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ None / None / 0.25–0.25 | n/a | ✅ 1 / warn / pass |
| bezel | pear | L | 9.0×13.95 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ None / None / 0.25–0.25 | n/a | ✅ 1 / warn / pass |
| bezel | marquise | S | 3.0×6.0 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ None / None / 0.25–0.25 | n/a | ✅ 1 / pass / pass |
| bezel | marquise | M | 6.0×12.0 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ None / None / 0.25–0.25 | n/a | ✅ 1 / warn / pass |
| bezel | marquise | L | 9.0×18.0 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ None / None / 0.25–0.25 | n/a | ✅ 1 / warn / pass |
| bezel | cushion | S | 3.0×3.3 | 1 | ✅ 100.0 % / 0 | ✅ 0.01 % | ✅ None / None / 0.25–0.25 | n/a | ✅ 1 / pass / pass |
| bezel | cushion | M | 6.0×6.6 | 1 | ✅ 100.0 % / 0 | ✅ 0.02 % | ✅ None / None / 0.25–0.25 | n/a | ✅ 1 / warn / pass |
| bezel | cushion | L | 9.0×9.9 | 1 | ✅ 100.0 % / 0 | ✅ 0.02 % | ✅ None / None / 0.25–0.25 | n/a | ✅ 1 / warn / pass |
| bezel | princess | S | 3.0×3.0 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ None / None / 0.25–0.25 | n/a | ✅ 1 / pass / pass |
| bezel | princess | M | 6.0×6.0 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ None / None / 0.25–0.25 | n/a | ✅ 1 / warn / pass |
| bezel | princess | L | 9.0×9.0 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ None / None / 0.25–0.25 | n/a | ✅ 1 / warn / pass |
| bezel | emerald | S | 3.0×4.2 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ None / None / 0.25–0.25 | n/a | ✅ 1 / pass / pass |
| bezel | emerald | M | 6.0×8.4 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ None / None / 0.25–0.25 | n/a | ✅ 1 / warn / pass |
| bezel | emerald | L | 9.0×12.6 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ None / None / 0.25–0.25 | n/a | ✅ 1 / warn / pass |
| bezel | radiant | S | 3.0×3.75 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ None / None / 0.25–0.25 | n/a | ✅ 1 / pass / pass |
| bezel | radiant | M | 6.0×7.5 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ None / None / 0.25–0.25 | n/a | ✅ 1 / warn / pass |
| bezel | radiant | L | 9.0×11.25 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ None / None / 0.25–0.25 | n/a | ✅ 1 / warn / pass |
| bezel | asscher | S | 3.0×3.0 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ None / None / 0.25–0.25 | n/a | ✅ 1 / pass / pass |
| bezel | asscher | M | 6.0×6.0 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ None / None / 0.25–0.25 | n/a | ✅ 1 / warn / pass |
| bezel | asscher | L | 9.0×9.0 | 1 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ None / None / 0.25–0.25 | n/a | ✅ 1 / warn / pass |
| halo | round | S | 4.0×4.0 | 18 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 0.7 / 0.45 / 0.655–0.75 | ✅ rim 0.001 bore 0.0 depth 0.016 | ✅ 1 / pass / pass |
| halo | round | M | 6.5×6.5 | 21 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 1.08 / 0.575 / 0.75–0.82 | ✅ rim 0.003 bore 0.0 depth 0.023 | ✅ 1 / warn / pass |
| halo | round | L | 9.0×9.0 | 22 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 1.08 / 0.65 / 0.75–0.82 | ✅ rim 0.015 bore 0.0 depth 0.033 | ✅ 1 / warn / pass |
| halo | oval | S | 4.0×5.6 | 20 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 0.7 / 0.45 / 0.654–0.75 | ✅ rim 0.001 bore 0.0 depth 0.016 | ✅ 1 / warn / pass |
| halo | oval | M | 6.5×9.1 | 25 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 1.08 / 0.575 / 0.75–0.82 | ✅ rim 0.003 bore 0.0 depth 0.023 | ✅ 1 / warn / pass |
| halo | oval | L | 9.0×12.6 | 26 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 1.08 / 0.65 / 0.75–0.82 | ✅ rim 0.009 bore 0.0 depth 0.03 | ✅ 1 / warn / pass |
| halo | pear | S | 4.0×6.2 | 21 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 0.7 / 0.45 / 0.654–0.75 | ✅ rim 0.001 bore 0.0 depth 0.016 | ✅ 1 / pass / pass |
| halo | pear | M | 6.5×10.075 | 26 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 1.08 / 0.575 / 0.75–0.82 | ✅ rim 0.003 bore 0.0 depth 0.023 | ✅ 1 / warn / pass |
| halo | pear | L | 9.0×13.95 | 27 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 1.08 / 0.65 / 0.75–0.82 | ✅ rim 0.009 bore 0.0 depth 0.03 | ✅ 1 / warn / pass |
| halo | marquise | S | 4.0×8.0 | 24 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 0.7 / 0.45 / 0.654–0.75 | ✅ rim 0.001 bore 0.0 depth 0.016 | ✅ 1 / pass / pass |
| halo | marquise | M | 6.5×13.0 | 29 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 1.08 / 0.575 / 0.75–0.82 | ✅ rim 0.003 bore 0.0 depth 0.023 | ✅ 1 / warn / pass |
| halo | marquise | L | 9.0×18.0 | 31 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 1.08 / 0.65 / 0.75–0.82 | ✅ rim 0.009 bore 0.0 depth 0.03 | ✅ 1 / warn / pass |
| halo | cushion | S | 4.0×4.4 | 20 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 0.7 / 0.45 / 0.654–0.75 | ✅ rim 0.001 bore 0.0 depth 0.016 | ✅ 1 / warn / pass |
| halo | cushion | M | 6.5×7.15 | 24 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 1.08 / 0.575 / 0.749–0.82 | ✅ rim 0.003 bore 0.0 depth 0.023 | ✅ 1 / warn / pass |
| halo | cushion | L | 9.0×9.9 | 25 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 1.08 / 0.65 / 0.749–0.82 | ✅ rim 0.015 bore 0.0 depth 0.033 | ✅ 1 / warn / pass |
| halo | princess | S | 4.0×4.0 | 21 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 0.7 / 0.45 / 0.654–0.75 | ✅ rim 0.001 bore 0.0 depth 0.016 | ✅ 1 / pass / pass |
| halo | princess | M | 6.5×6.5 | 26 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 1.08 / 0.575 / 0.749–0.82 | ✅ rim 0.009 bore 0.0 depth 0.025 | ✅ 1 / warn / pass |
| halo | princess | L | 9.0×9.0 | 27 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 1.08 / 0.65 / 0.749–0.82 | ✅ rim 0.009 bore 0.0 depth 0.03 | ✅ 1 / warn / pass |
| halo | emerald | S | 4.0×5.6 | 23 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 0.7 / 0.45 / 0.654–0.75 | ✅ rim 0.001 bore 0.0 depth 0.016 | ✅ 1 / warn / pass |
| halo | emerald | M | 6.5×9.1 | 28 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 1.08 / 0.575 / 0.737–0.82 | ✅ rim 0.009 bore 0.0 depth 0.025 | ✅ 1 / warn / pass |
| halo | emerald | L | 9.0×12.6 | 30 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 1.08 / 0.65 / 0.745–0.82 | ✅ rim 0.009 bore 0.0 depth 0.03 | ✅ 1 / warn / pass |
| halo | radiant | S | 4.0×5.0 | 22 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 0.7 / 0.45 / 0.655–0.75 | ✅ rim 0.001 bore 0.0 depth 0.016 | ✅ 1 / warn / pass |
| halo | radiant | M | 6.5×8.125 | 27 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 1.08 / 0.575 / 0.745–0.82 | ✅ rim 0.003 bore 0.0 depth 0.023 | ✅ 1 / warn / pass |
| halo | radiant | L | 9.0×11.25 | 29 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 1.08 / 0.65 / 0.749–0.82 | ✅ rim 0.015 bore 0.0 depth 0.033 | ✅ 1 / warn / pass |
| halo | asscher | S | 4.0×4.0 | 19 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 0.7 / 0.45 / 0.654–0.75 | ✅ rim 0.001 bore 0.0 depth 0.016 | ✅ 1 / pass / pass |
| halo | asscher | M | 6.5×6.5 | 23 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 1.08 / 0.575 / 0.749–0.82 | ✅ rim 0.009 bore 0.0 depth 0.025 | ✅ 1 / warn / pass |
| halo | asscher | L | 9.0×9.0 | 25 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 1.08 / 0.65 / 0.749–0.82 | ✅ rim 0.009 bore 0.0 depth 0.03 | ✅ 1 / warn / pass |
| cluster | round | S | 1.5×1.5 | 7 | ✅ 100.0 % / 0 | ✅ 0.01 % | ✅ 0.555 / None / 0.8–0.8 | ✅ rim 0.014 bore 0.0 depth 0.03 | ✅ 1 / pass / pass |
| cluster | round | M | 2.5×2.5 | 7 | ✅ 100.0 % / 0 | ✅ 0.01 % | ✅ 0.6 / None / 0.8–0.8 | ✅ rim 0.025 bore 0.0 depth 0.055 | ✅ 1 / pass / pass |
| cluster | round | L | 4.0×4.0 | 7 | ✅ 100.0 % / 0 | ✅ 0.01 % | ✅ 0.7 / None / 0.752–0.752 | n/a | ✅ 1 / warn / pass |
| cluster | oval | S | 1.5×2.1 | 7 | ✅ 100.0 % / 0 | ✅ 0.03 % | ✅ 0.555 / None / 0.8–0.8 | ✅ rim 0.009 bore 0.0 depth 0.03 | ✅ 1 / pass / pass |
| cluster | oval | M | 2.5×3.5 | 7 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 0.6 / None / 0.8–0.8 | ✅ rim 0.025 bore 0.0 depth 0.055 | ✅ 1 / pass / pass |
| cluster | oval | L | 4.0×5.6 | 7 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 0.7 / None / 0.75–0.752 | n/a | ✅ 1 / warn / pass |
| cluster | pear | S | 1.5×2.325 | 7 | ✅ 100.0 % / 0 | ✅ 0.01 % | ✅ 0.555 / None / 0.8–0.8 | ✅ rim 0.009 bore 0.0 depth 0.03 | ✅ 1 / pass / pass |
| cluster | pear | M | 2.5×3.875 | 7 | ✅ 100.0 % / 0 | ✅ 0.01 % | ✅ 0.6 / None / 0.8–0.8 | ✅ rim 0.025 bore 0.0 depth 0.055 | ✅ 1 / pass / pass |
| cluster | pear | L | 4.0×6.2 | 7 | ✅ 100.0 % / 0 | ✅ 0.01 % | ✅ 0.7 / None / 0.752–0.754 | n/a | ✅ 1 / warn / pass |
| cluster | marquise | S | 1.5×3.0 | 7 | ✅ 100.0 % / 0 | ✅ 0.04 % | ✅ 0.555 / None / 0.8–0.8 | ✅ rim 0.009 bore 0.0 depth 0.03 | ✅ 1 / pass / pass |
| cluster | marquise | M | 2.5×5.0 | 7 | ✅ 100.0 % / 0 | ✅ 0.04 % | ✅ 0.6 / None / 0.8–0.8 | ✅ rim 0.025 bore 0.0 depth 0.055 | ✅ 1 / pass / pass |
| cluster | marquise | L | 4.0×8.0 | 7 | ✅ 100.0 % / 0 | ✅ 0.04 % | ✅ 0.7 / None / 0.742–0.752 | n/a | ✅ 1 / warn / pass |
| cluster | cushion | S | 1.5×1.65 | 7 | ✅ 100.0 % / 0 | ✅ 0.03 % | ✅ 0.555 / None / 0.799–0.8 | ✅ rim 0.009 bore 0.0 depth 0.03 | ✅ 1 / pass / pass |
| cluster | cushion | M | 2.5×2.75 | 7 | ✅ 100.0 % / 0 | ✅ 0.02 % | ✅ 0.6 / None / 0.843–0.845 | ✅ rim 0.025 bore 0.0 depth 0.055 | ✅ 1 / pass / pass |
| cluster | cushion | L | 4.0×4.4 | 7 | ✅ 100.0 % / 0 | ✅ 0.02 % | ✅ 0.7 / None / 0.753–0.82 | n/a | ✅ 1 / warn / pass |
| cluster | princess | S | 1.5×1.5 | 7 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 0.555 / None / 0.769–0.8 | ✅ rim 0.009 bore 0.0 depth 0.03 | ✅ 1 / pass / pass |
| cluster | princess | M | 2.5×2.5 | 7 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 0.6 / None / 0.865–0.865 | ✅ rim 0.025 bore 0.0 depth 0.055 | ✅ 1 / pass / pass |
| cluster | princess | L | 4.0×4.0 | 7 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 0.7 / None / 0.7–0.875 | n/a | ✅ 1 / warn / pass |
| cluster | emerald | S | 1.5×2.1 | 7 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 0.555 / None / 0.8–0.8 | ✅ rim 0.009 bore 0.0 depth 0.03 | ✅ 1 / pass / pass |
| cluster | emerald | M | 2.5×3.5 | 7 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 0.6 / None / 0.823–0.826 | ✅ rim 0.025 bore 0.0 depth 0.055 | ✅ 1 / warn / pass |
| cluster | emerald | L | 4.0×5.6 | 7 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 0.7 / None / 0.741–0.752 | n/a | ✅ 1 / warn / pass |
| cluster | radiant | S | 1.5×1.875 | 7 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 0.555 / None / 0.798–0.8 | ✅ rim 0.009 bore 0.0 depth 0.03 | ✅ 1 / pass / pass |
| cluster | radiant | M | 2.5×3.125 | 7 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 0.6 / None / 0.8–0.839 | ✅ rim 0.025 bore 0.0 depth 0.055 | ✅ 1 / pass / pass |
| cluster | radiant | L | 4.0×5.0 | 7 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 0.7 / None / 0.7–0.761 | n/a | ✅ 1 / warn / pass |
| cluster | asscher | S | 1.5×1.5 | 7 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 0.555 / None / 0.799–0.8 | ✅ rim 0.009 bore 0.0 depth 0.03 | ✅ 1 / pass / pass |
| cluster | asscher | M | 2.5×2.5 | 7 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 0.6 / None / 0.824–0.826 | ✅ rim 0.025 bore 0.0 depth 0.055 | ✅ 1 / pass / pass |
| cluster | asscher | L | 4.0×4.0 | 7 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ 0.7 / None / 0.741–0.752 | n/a | ✅ 1 / warn / pass |
| pave | round | S | 1.0×1.0 | 17 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ None / 0.5 / 0.75–0.75 | ✅ rim 0.004 bore 0.0 depth 0.006 | ✅ 1 / pass / pass |
| pave | round | M | 1.5×1.5 | 14 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ None / 0.65 / 0.75–0.75 | ✅ rim 0.01 bore 0.0 depth 0.005 | ✅ 1 / pass / pass |
| pave | round | L | 2.0×2.0 | 14 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ None / 0.65 / 0.75–0.75 | ✅ rim 0.009 bore 0.0 depth 0.007 | ✅ 1 / pass / pass |
| pave_band | round | S | 1.0×1.0 | 68 | ✅ 100.0 % / 0 | ✅ 0.01 % | ✅ None / 0.5 / 0.736–0.75 | ✅ rim 0.013 bore 0.0 depth 0.013 | ✅ 1 / warn / pass |
| pave_band | round | M | 1.5×1.5 | 29 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ None / 0.65 / 0.72–0.75 | ✅ rim 0.03 bore 0.0 depth 0.022 | ✅ 1 / pass / pass |
| pave_band | round | L | 2.0×2.0 | 23 | ✅ 100.0 % / 0 | ✅ 0.0 % | ✅ None / 0.65 / 0.697–0.75 | ✅ rim 0.041 bore 0.0 depth 0.029 | ✅ 1 / pass / pass |

| cut | table | crown | girdle | pavilion | depth | crown° | pavilion° | faceting | B5 |
|---|---|---|---|---|---|---|---|---|---|
| round | 0.56 | 0.15 | 0.03 | 0.431 | 0.611 | 34.29 | 40.76 | brilliant | ✅ |
| oval | 0.55 | 0.14 | 0.03 | 0.43 | 0.6 |  |  | step | ✅ |
| pear | 0.55 | 0.14 | 0.03 | 0.43 | 0.6 |  |  | step | ✅ |
| marquise | 0.55 | 0.14 | 0.03 | 0.43 | 0.6 |  |  | step | ✅ |
| cushion | 0.6 | 0.15 | 0.03 | 0.5 | 0.68 |  |  | step | ✅ |
| princess | 0.7 | 0.1 | 0.03 | 0.6 | 0.73 |  |  | brilliant | ✅ |
| emerald | 0.65 | 0.12 | 0.03 | 0.47 | 0.62 |  |  | step | ✅ |
| radiant | 0.65 | 0.12 | 0.03 | 0.49 | 0.64 |  |  | step | ✅ |
| asscher | 0.65 | 0.12 | 0.03 | 0.47 | 0.62 |  |  | step | ✅ |
