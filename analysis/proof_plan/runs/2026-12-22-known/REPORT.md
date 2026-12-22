# Proof run

**0 of 65 designs pass, 65 fail.** Engine 2aae3a650, 7a76e992b, 9dff42265 (key 990d1eab54b2b548-0d31186e), set cfd27a69af409007.

Conditions: recorded readings and judgments, cached 3D sketches, no paid call; renders OFF (render checks stay pending: nothing can pass); 1 attempt(s), no escalation; one hour judged on the job's clock, process killed after 3900 s or 14.0 GB.

## By kind

| Kind | Designs | Pass | Fail |
|---|---|---|---|
| ring | 42 | 0 | 42 |
| bracelet | 5 | 0 | 5 |
| bangle | 5 | 0 | 5 |
| necklace | 1 | 0 | 1 |
| pendant | 6 | 0 | 6 |
| earrings | 6 | 0 | 6 |

## Failures by cause (most designs blocked first)

| Designs | First failing step | Cause | Ids |
|---|---|---|---|
| 18 | no result | no result: not run or the run was lost | CB07, CB08, CB09, CB11, CB12, CB13, CB14, ring008, rg112, rg154, rg168, N4, rg158, rg180, rg188, rg190, dragon, panther |
| 10 | cad_intent | no CAD path for a bracelet | H4, CB20, CB21, CB22, CB23, glbr0031, N7, N8, glbr0013, glbr0020 |
| 7 | compare | no recorded photo-vs-CAD judge answer for this build (offline: a new build is a new sheet) | H1, H2, H3, fivestone, rg173, ring021, adcad323 |
| 6 | cad_intent | no CAD path for a earring | H7, CB17, CB18, CB19, N6, earring122 |
| 6 | cad_intent | no CAD path for a pendant | CB10, CB16, neck10010, N5, crossrod, gpd0006 |
| 3 | image_to_3d | no cached ND sketch of this photo (offline: none is generated) | stark, r46, sunflower |
| 1 | cad_build | PlanGap: the reading asks for more than the design carries: head.style = head.none_openwork: no builder claims it; technique:twisted_wire.round_wire_l… | rg230 |
| 1 | cad_build | PlanGap: the reading asks for more than the design carries: shank.open = a band open at the head: no builder claims it; head.style = head.tension: no … | N2 |
| 1 | cad_build | PlanGap: the reading asks for more than the design carries: shank.style = shank.channel: no builder claims it | N1 |
| 1 | cad_build | PlanGap: the reading asks for more than the design carries: shank.style = shank.channel: no builder claims it; technique:milgrain = milgrain: no build… | N3 |
| 1 | cad_build | PlanGap: the reading asks for more than the design carries: stones[N] = N x round (melee, pave_field, pave): N laid; stones[N] = N x round (mele… | mermaid |
| 1 | cad_build | PlanGap: the reading asks for more than the design carries: technique:enamel.champleve = enamel.champleve: no builder claims it; technique:relief.figu… | CB05 |
| 1 | cad_build | PlanGap: the reading asks for more than the design carries: technique:openwork.motif_frame = openwork.motif_frame: no builder claims it; motif:motif.g… | rg193 |
| 1 | cad_build | PlanGap: the reading asks for more than the design carries: technique:pave.bead_set = pave.bead_set: no builder claims it; technique:texture.scale = t… | CB02 |
| 1 | cad_build | PlanGap: the reading asks for more than the design carries: technique:relief.figurative = relief.figurative: no builder claims it; stones[N] = N x rou… | CB03 |
| 1 | cad_build | PlanGap: the reading asks for more than the design carries: technique:relief.figurative = relief.figurative: no builder claims it; stones[N] = N x r… | CB01 |
| 1 | cad_build | PlanGap: the reading asks for more than the design carries: technique:relief.figurative = relief.figurative: no builder claims it; technique:engraving… | CB04 |
| 1 | cad_build | PlanGap: the reading asks for more than the design carries: technique:relief.repousse_style = relief.repousse_style: no builder claims it; motif:motif… | scrollband |
| 1 | cad_intent | no CAD path for a necklace | H5 |
| 1 | quality | {"verdict": "fail", "gate": "escalate", "failing": ["stones", "content"], "summary": "quality gate: escalate (stones: stone N (round N pave) culet b… | pavedome |
| 1 | quality | {"verdict": "fail", "gate": "escalate", "failing": ["stones"], "summary": "quality gate: escalate (stones: stone N (princess N\uNdN claw) culet buri… | H6 |

## Every failing check of the closest attempt

A design fails on all of these, not only on its first. `job`: a step did not finish (offline, often the photo-vs-CAD judge).

| Designs | Check | Ids |
|---|---|---|
| 47 | job | H1, H2, H3, H4, H5, H6, H7, CB01, CB02, CB03, CB04, CB05, CB10, CB16, CB17, CB18, CB19, CB20, CB21, CB22, CB23, fivestone, rg173, rg193, rg230, scrollband, pavedome, mermaid, glbr0031, neck10010, N1, N2, N3, N5, N6, N7, N8, ring021, adcad323, stark, r46, sunflower, crossrod, earring122, glbr0013, glbr0020, gpd0006 |
| 40 | castability | H4, H5, H6, H7, CB01, CB02, CB03, CB04, CB05, CB10, CB16, CB17, CB18, CB19, CB20, CB21, CB22, CB23, rg193, rg230, scrollband, pavedome, mermaid, glbr0031, neck10010, N1, N2, N3, N5, N6, N7, N8, stark, r46, sunflower, crossrod, earring122, glbr0013, glbr0020, gpd0006 |
| 40 | stone_seats | H4, H5, H6, H7, CB01, CB02, CB03, CB04, CB05, CB10, CB16, CB17, CB18, CB19, CB20, CB21, CB22, CB23, rg193, rg230, scrollband, pavedome, mermaid, glbr0031, neck10010, N1, N2, N3, N5, N6, N7, N8, stark, r46, sunflower, crossrod, earring122, glbr0013, glbr0020, gpd0006 |
| 38 | watertight | H4, H5, H7, CB01, CB02, CB03, CB04, CB05, CB10, CB16, CB17, CB18, CB19, CB20, CB21, CB22, CB23, rg193, rg230, scrollband, mermaid, glbr0031, neck10010, N1, N2, N3, N5, N6, N7, N8, stark, r46, sunflower, crossrod, earring122, glbr0013, glbr0020, gpd0006 |
| 38 | weight | H4, H5, H7, CB01, CB02, CB03, CB04, CB05, CB10, CB16, CB17, CB18, CB19, CB20, CB21, CB22, CB23, rg193, rg230, scrollband, mermaid, glbr0031, neck10010, N1, N2, N3, N5, N6, N7, N8, stark, r46, sunflower, crossrod, earring122, glbr0013, glbr0020, gpd0006 |
| 15 | ring_id | CB01, CB02, CB03, CB04, CB05, rg193, rg230, scrollband, mermaid, N1, N2, N3, stark, r46, sunflower |

## Ring

| Design | Order | Outcome | First failing step | Cause | Every failing check | Seconds | Peak GB (step) |
|---|---|---|---|---|---|---|---|
| H1 | us 7 | escalated | compare | no recorded photo-vs-CAD judge answer for this build (offline: a new build is a new sheet) | job | 909.9 | 5.31 (cad_reference) |
| H2 | us 7 | escalated | compare | no recorded photo-vs-CAD judge answer for this build (offline: a new build is a new sheet) | job | 710.1 | 4.65 (cad_reference) |
| H3 | us 7 | escalated | compare | no recorded photo-vs-CAD judge answer for this build (offline: a new build is a new sheet) | job | 657.6 | 4.91 (cad_reference) |
| H6 | us 7 | escalated | quality | {"verdict": "fail", "gate": "escalate", "failing": ["stones"], "summary": "quality gate: escalate (stones: stone 0 (princess 7\u00d77 claw) culet buri… | job, castability, stone_seats | 686.8 | 4.71 (cad_reference) |
| CB01 | us 7 | escalated | cad_build | PlanGap: the reading asks for more than the design carries: technique:relief.figurative = relief.figurative: no builder claims it; stones[0] = 140 x r… | job, castability, ring_id, weight, stone_seats, watertight | 332.2 | 5.44 (cad_reference) |
| CB02 | us 7 | escalated | cad_build | PlanGap: the reading asks for more than the design carries: technique:pave.bead_set = pave.bead_set: no builder claims it; technique:texture.scale = t… | job, castability, ring_id, weight, stone_seats, watertight | 221.3 | 5.82 (cad_reference) |
| CB03 | us 7 | escalated | cad_build | PlanGap: the reading asks for more than the design carries: technique:relief.figurative = relief.figurative: no builder claims it; stones[1] = 2 x rou… | job, castability, ring_id, weight, stone_seats, watertight | 639.3 | 5.36 (cad_reference) |
| CB04 | us 7 | escalated | cad_build | PlanGap: the reading asks for more than the design carries: technique:relief.figurative = relief.figurative: no builder claims it; technique:engraving… | job, castability, ring_id, weight, stone_seats, watertight | 235.0 | 5.08 (cad_reference) |
| CB05 | us 7 | escalated | cad_build | PlanGap: the reading asks for more than the design carries: technique:enamel.champleve = enamel.champleve: no builder claims it; technique:relief.figu… | job, castability, ring_id, weight, stone_seats, watertight | 392.3 | 5.25 (cad_reference) |
| CB07 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| CB08 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| CB09 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| CB11 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| CB12 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| CB13 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| CB14 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| ring008 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| rg112 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| fivestone | us 7 | escalated | compare | no recorded photo-vs-CAD judge answer for this build (offline: a new build is a new sheet) | job | 611.4 | 4.52 (cad_reference) |
| rg154 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| rg168 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| rg173 | us 7 | escalated | compare | no recorded photo-vs-CAD judge answer for this build (offline: a new build is a new sheet) | job | 651.8 | 4.52 (cad_reference) |
| rg193 | us 7 | escalated | cad_build | PlanGap: the reading asks for more than the design carries: technique:openwork.motif_frame = openwork.motif_frame: no builder claims it; motif:motif.g… | job, castability, ring_id, weight, stone_seats, watertight | 237.3 | 3.86 (cad_reference) |
| rg230 | us 7 | escalated | cad_build | PlanGap: the reading asks for more than the design carries: head.style = head.none_openwork: no builder claims it; technique:twisted_wire.round_wire_l… | job, castability, ring_id, weight, stone_seats, watertight | 140.8 | 4.7 (cad_reference) |
| scrollband | us 7 | escalated | cad_build | PlanGap: the reading asks for more than the design carries: technique:relief.repousse_style = relief.repousse_style: no builder claims it; motif:motif… | job, castability, ring_id, weight, stone_seats, watertight | 375.0 | 6.53 (cad_reference) |
| pavedome | us 7 | escalated | quality | {"verdict": "fail", "gate": "escalate", "failing": ["stones", "content"], "summary": "quality gate: escalate (stones: stone 0 (round 0.8 pave) culet b… | job, castability, stone_seats | 1310.9 | 5.4 (cad_reference) |
| mermaid | us 7 | escalated | cad_build | PlanGap: the reading asks for more than the design carries: stones[2] = 120 x round (melee, pave_field, pave): 100 laid; stones[2] = 120 x round (mele… | job, castability, ring_id, weight, stone_seats, watertight | 381.5 | 5.79 (cad_reference) |
| N1 | us 7 | escalated | cad_build | PlanGap: the reading asks for more than the design carries: shank.style = shank.channel: no builder claims it | job, castability, ring_id, weight, stone_seats, watertight | 127.0 | 5.68 (cad_reference) |
| N2 | us 7 | escalated | cad_build | PlanGap: the reading asks for more than the design carries: shank.open = a band open at the head: no builder claims it; head.style = head.tension: no … | job, castability, ring_id, weight, stone_seats, watertight | 136.7 | 5.11 (cad_reference) |
| N3 | us 7 | escalated | cad_build | PlanGap: the reading asks for more than the design carries: shank.style = shank.channel: no builder claims it; technique:milgrain = milgrain: no build… | job, castability, ring_id, weight, stone_seats, watertight | 92.8 | 4.57 (cad_reference) |
| N4 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| rg158 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| rg180 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| rg188 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| rg190 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| ring021 | us 7 | escalated | compare | no recorded photo-vs-CAD judge answer for this build (offline: a new build is a new sheet) | job | 583.1 | 8.04 (photo_gate) |
| adcad323 | us 7 | escalated | compare | no recorded photo-vs-CAD judge answer for this build (offline: a new build is a new sheet) | job | 617.2 | 7.82 (photo_gate) |
| stark | us 7 | escalated | image_to_3d | no cached 3D sketch of this photo (offline: none is generated) | job, castability, ring_id, weight, stone_seats, watertight | 77.2 | 8.06 (photo_gate) |
| r46 | us 7 | escalated | image_to_3d | no cached 3D sketch of this photo (offline: none is generated) | job, castability, ring_id, weight, stone_seats, watertight | 59.6 | 8.02 (photo_gate) |
| dragon | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| panther | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| sunflower | us 7 | escalated | image_to_3d | no cached 3D sketch of this photo (offline: none is generated) | job, castability, ring_id, weight, stone_seats, watertight | 63.2 | 7.94 (photo_gate) |

## Bracelet

| Design | Order | Outcome | First failing step | Cause | Every failing check | Seconds | Peak GB (step) |
|---|---|---|---|---|---|---|---|
| H4 | length_mm 180 | escalated | cad_intent | no CAD path for a bracelet | job, castability, weight, stone_seats, watertight | 19.8 | 2.04 (photo_gate) |
| CB23 | length_mm 180 | escalated | cad_intent | no CAD path for a bracelet | job, castability, weight, stone_seats, watertight | 6.4 | 0.84 (photo_gate) |
| glbr0031 | length_mm 180 | escalated | cad_intent | no CAD path for a bracelet | job, castability, weight, stone_seats, watertight | 19.8 | 1.74 (photo_gate) |
| glbr0013 | length_mm 180 | escalated | cad_intent | no CAD path for a bracelet | job, castability, weight, stone_seats, watertight | 14.2 | 1.62 (photo_gate) |
| glbr0020 | length_mm 180 | escalated | cad_intent | no CAD path for a bracelet | job, castability, weight, stone_seats, watertight | 13.3 | 1.81 (photo_gate) |

## Bangle

| Design | Order | Outcome | First failing step | Cause | Every failing check | Seconds | Peak GB (step) |
|---|---|---|---|---|---|---|---|
| CB20 | length_mm 180 | escalated | cad_intent | no CAD path for a bracelet | job, castability, weight, stone_seats, watertight | 7.7 | 0.85 (photo_gate) |
| CB21 | length_mm 180 | escalated | cad_intent | no CAD path for a bracelet | job, castability, weight, stone_seats, watertight | 5.8 | 0.88 (photo_gate) |
| CB22 | length_mm 180 | escalated | cad_intent | no CAD path for a bracelet | job, castability, weight, stone_seats, watertight | 9.3 | 1.13 (photo_gate) |
| N7 | length_mm 180 | escalated | cad_intent | no CAD path for a bracelet | job, castability, weight, stone_seats, watertight | 5.2 | 0.9 (between steps) |
| N8 | length_mm 180 | escalated | cad_intent | no CAD path for a bracelet | job, castability, weight, stone_seats, watertight | 6.4 | 0.83 (between steps) |

## Necklace

| Design | Order | Outcome | First failing step | Cause | Every failing check | Seconds | Peak GB (step) |
|---|---|---|---|---|---|---|---|
| H5 | length_mm 450 | escalated | cad_intent | no CAD path for a necklace | job, castability, weight, stone_seats, watertight | 12.8 | 1.55 (photo_gate) |

## Pendant

| Design | Order | Outcome | First failing step | Cause | Every failing check | Seconds | Peak GB (step) |
|---|---|---|---|---|---|---|---|
| CB10 | no size | escalated | cad_intent | no CAD path for a pendant | job, castability, weight, stone_seats, watertight | 7.0 | 0.96 (photo_gate) |
| CB16 | no size | escalated | cad_intent | no CAD path for a pendant | job, castability, weight, stone_seats, watertight | 11.4 | 1.24 (photo_gate) |
| neck10010 | no size | escalated | cad_intent | no CAD path for a pendant | job, castability, weight, stone_seats, watertight | 12.2 | 1.71 (photo_gate) |
| N5 | no size | escalated | cad_intent | no CAD path for a pendant | job, castability, weight, stone_seats, watertight | 5.8 | 0.83 (photo_gate) |
| crossrod | no size | escalated | cad_intent | no CAD path for a pendant | job, castability, weight, stone_seats, watertight | 62.6 | 7.91 (photo_gate) |
| gpd0006 | no size | escalated | cad_intent | no CAD path for a pendant | job, castability, weight, stone_seats, watertight | 10.6 | 1.56 (photo_gate) |

## Earrings

| Design | Order | Outcome | First failing step | Cause | Every failing check | Seconds | Peak GB (step) |
|---|---|---|---|---|---|---|---|
| H7 | no size | escalated | cad_intent | no CAD path for a earring | job, castability, weight, stone_seats, watertight | 7.8 | 0.88 (photo_gate) |
| CB17 | no size | escalated | cad_intent | no CAD path for a earring | job, castability, weight, stone_seats, watertight | 8.1 | 0.85 (photo_gate) |
| CB18 | no size | escalated | cad_intent | no CAD path for a earring | job, castability, weight, stone_seats, watertight | 8.0 | 0.97 (photo_gate) |
| CB19 | no size | escalated | cad_intent | no CAD path for a earring | job, castability, weight, stone_seats, watertight | 7.2 | 0.89 (photo_gate) |
| N6 | no size | escalated | cad_intent | no CAD path for a earring | job, castability, weight, stone_seats, watertight | 6.2 | 0.88 (between steps) |
| earring122 | no size | escalated | cad_intent | no CAD path for a earring | job, castability, weight, stone_seats, watertight | 96.2 | 8.03 (photo_gate) |

## Time and memory per step

Seconds: all attempts of a design summed. Peak GB: of the whole process tree while the step ran, sampled (a step shorter than the sampling period has none).

| Step | Designs | Median s | Max s | Peak GB |
|---|---|---|---|---|
| cad_reference | 19 | 217.6 | 619.9 | 6.51 |
| compare_0 | 9 | 401.7 | 444.4 | 4.55 |
| quality | 9 | 25.9 | 131.3 | 3.22 |
| export | 9 | 24.4 | 110.0 | 4.57 |
| photo_gate | 47 | 1.9 | 59.2 | 8.33 |
| cad_build | 21 | 4.7 | 49.2 | 3.35 |
| one_copy | 7 | 0.3 | 36.9 | 7.93 |
| castfix | 9 | 13.6 | 32.1 | 3.89 |
| castability | 9 | 12.2 | 23.8 | 2.92 |
| judge | 9 | 2.8 | 3.3 | 3.09 |
| cad_intent | 21 | 0.0 | 3.3 | 2.01 |
| weigh | 9 | 0.8 | 3.1 | 2.37 |
| image_to_3d | 24 | 1.2 | 2.8 | 1.25 |
| preprocess | 47 | 0.1 | 0.9 | 0.86 |
| render | 9 | 0.2 | 0.6 | 2.54 |
| understand | 47 | 0.0 | 0.1 |  |
| photo_detail | 47 | 0.0 | 0.0 | 0.81 |
| between steps | 0 |  |  | 4.07 |
| check | 0 |  |  | 4.53 |
| reading_check | 47 | 0.0 | 0.0 |  |
| recommend | 47 | 0.0 | 0.0 |  |
| stone_options | 47 | 0.0 | 0.0 |  |
