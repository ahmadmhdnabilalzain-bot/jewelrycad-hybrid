# Proof run

**0 of 65 designs pass, 65 fail.** Engine a505d1902 (key bc8c525c6ac9ccea-af670371), set cfd27a69af409007.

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
| 33 | no result | no result: not run or the run was lost | CB01, CB02, CB03, CB04, CB05, CB07, CB08, CB09, CB11, CB12, CB13, CB14, ring008, rg112, rg154, rg168, rg193, rg230, scrollband, mermaid, N1, N2, N3, N4, rg158, rg180, rg188, rg190, stark, r46, dragon, panther, sunflower |
| 9 | compare | no recorded photo-vs-CAD judge answer for this build (offline: a new build is a new sheet) | H1, H2, H3, fivestone, rg173, neck10010, ring021, adcad323, glbr0020 |
| 5 | cad_intent | PlanGap: piece.category = earring: the CAD library builds only bracelet, pendant, ring | H7, CB17, CB18, CB19, N6 |
| 2 | image_to_3d | no cached ND sketch of this photo (offline: none is generated) | crossrod, gpd0006 |
| 2 | quality | {"verdict": "fail", "gate": "escalate", "failing": ["content"], "summary": "quality gate: escalate (content: set stones vs the reading N vs bar N on… | glbr0031, glbr0013 |
| 1 | cad_build | PlanGap: the reading asks for more than the design carries: motif:custom:double_c = custom:double_c: no builder claims it | N5 |
| 1 | cad_build | PlanGap: the reading asks for more than the design carries: stones[N] = N x pear (eye, single, prong): no layout rule for it; stones[N] = N x pear (ac… | CB16 |
| 1 | cad_build | PlanGap: the reading asks for more than the design carries: technique:engraving.hand = engraving.hand: no builder claims it; stones[N] = N x round (m… | CB10 |
| 1 | cad_build | PlanGap: the reading asks for more than the design carries: technique:pave.bead_set = pave.bead_set: no builder claims it; motif:custom:flower_cluster… | CB23 |
| 1 | cad_build | PlanGap: the reading asks for more than the design carries: technique:relief.figurative = relief.figurative: no builder claims it; motif:custom:panthe… | CB21 |
| 1 | cad_build | PlanGap: the reading asks for more than the design carries: technique:texture.scale = texture.scale: no builder claims it; technique:relief.figurative… | CB22 |
| 1 | cad_intent | BraceletError: bangle stones: N pave stones of N mm in N rows need N mm, the piece has N | CB20 |
| 1 | cad_intent | BraceletError: bangle stones: N stones of up to N mm need N mm, the front has N | N8 |
| 1 | cad_intent | PlanGap: piece.category = necklace: the CAD library builds only bracelet, pendant, ring | H5 |
| 1 | cad_intent | no CAD path for a earring | earring122 |
| 1 | quality | {"verdict": "fail", "gate": "escalate", "failing": ["content"], "summary": "quality gate: escalate (content: head surface vs the sketch's N vs bar… | H4 |
| 1 | quality | {"verdict": "fail", "gate": "escalate", "failing": ["stones", "content"], "summary": "quality gate: escalate (stones: stone N (round N pave) culet b… | pavedome |
| 1 | quality | {"verdict": "fail", "gate": "escalate", "failing": ["stones"], "summary": "quality gate: escalate (stones: stone N (princess N\uNdN claw) culet buri… | H6 |
| 1 | quality | {"verdict": "fail", "gate": "escalate", "failing": ["surface", "detail", "content"], "summary": "quality gate: escalate (surface: lumpy skin: plain-me… | N7 |

## Every failing check of the closest attempt

A design fails on all of these, not only on its first. `job`: a step did not finish (offline, often the photo-vs-CAD judge).

| Designs | Check | Ids |
|---|---|---|
| 32 | job | H1, H2, H3, H4, H5, H6, H7, CB10, CB16, CB17, CB18, CB19, CB20, CB21, CB22, CB23, fivestone, rg173, pavedome, glbr0031, neck10010, N5, N6, N7, N8, ring021, adcad323, crossrod, earring122, glbr0013, glbr0020, gpd0006 |
| 19 | stone_seats | H5, H6, H7, CB10, CB16, CB17, CB18, CB19, CB20, CB21, CB22, CB23, pavedome, N5, N6, N8, crossrod, earring122, gpd0006 |
| 16 | castability | H5, H7, CB10, CB16, CB17, CB18, CB19, CB20, CB21, CB23, N5, N6, N8, crossrod, earring122, gpd0006 |
| 16 | watertight | H5, H7, CB10, CB16, CB17, CB18, CB19, CB20, CB21, CB23, N5, N6, N8, crossrod, earring122, gpd0006 |
| 16 | weight | H5, H7, CB10, CB16, CB17, CB18, CB19, CB20, CB21, CB23, N5, N6, N8, crossrod, earring122, gpd0006 |
| 5 | ring_id | CB20, CB21, CB22, CB23, N8 |

## Ring

| Design | Order | Outcome | First failing step | Cause | Every failing check | Seconds | Peak GB (step) |
|---|---|---|---|---|---|---|---|
| H1 | us 7 | escalated | compare | no recorded photo-vs-CAD judge answer for this build (offline: a new build is a new sheet) | job | 1223.2 | 5.4 (cad_reference) |
| H2 | us 7 | escalated | compare | no recorded photo-vs-CAD judge answer for this build (offline: a new build is a new sheet) | job | 527.4 | 4.67 (cad_reference) |
| H3 | us 7 | escalated | compare | no recorded photo-vs-CAD judge answer for this build (offline: a new build is a new sheet) | job | 629.1 | 4.9 (cad_reference) |
| H6 | us 7 | escalated | quality | {"verdict": "fail", "gate": "escalate", "failing": ["stones"], "summary": "quality gate: escalate (stones: stone 0 (princess 7\u00d77 claw) culet buri… | job, stone_seats | 761.6 | 4.69 (cad_reference) |
| CB01 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| CB02 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| CB03 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| CB04 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| CB05 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| CB07 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| CB08 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| CB09 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| CB11 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| CB12 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| CB13 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| CB14 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| ring008 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| rg112 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| fivestone | us 7 | escalated | compare | no recorded photo-vs-CAD judge answer for this build (offline: a new build is a new sheet) | job | 500.8 | 4.52 (cad_reference) |
| rg154 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| rg168 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| rg173 | us 7 | escalated | compare | no recorded photo-vs-CAD judge answer for this build (offline: a new build is a new sheet) | job | 642.9 | 4.66 (cad_reference) |
| rg193 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| rg230 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| scrollband | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| pavedome | us 7 | escalated | quality | {"verdict": "fail", "gate": "escalate", "failing": ["stones", "content"], "summary": "quality gate: escalate (stones: stone 0 (round 0.8 pave) culet b… | job, stone_seats | 1641.9 | 5.43 (cad_reference) |
| mermaid | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| N1 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| N2 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| N3 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| N4 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| rg158 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| rg180 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| rg188 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| rg190 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| ring021 | us 7 | escalated | compare | no recorded photo-vs-CAD judge answer for this build (offline: a new build is a new sheet) | job | 758.4 | 7.94 (photo_gate) |
| adcad323 | us 7 | escalated | compare | no recorded photo-vs-CAD judge answer for this build (offline: a new build is a new sheet) | job | 646.4 | 7.88 (photo_gate) |
| stark | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| r46 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| dragon | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| panther | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| sunflower | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |

## Bracelet

| Design | Order | Outcome | First failing step | Cause | Every failing check | Seconds | Peak GB (step) |
|---|---|---|---|---|---|---|---|
| H4 | length_mm 180 | escalated | quality | {"verdict": "fail", "gate": "escalate", "failing": ["content"], "summary": "quality gate: escalate (content: head surface vs the sketch's 0.328 vs bar… | job | 827.8 | 2.76 (compare_0) |
| CB23 | length_mm 180 | escalated | cad_build | PlanGap: the reading asks for more than the design carries: technique:pave.bead_set = pave.bead_set: no builder claims it; motif:custom:flower_cluster… | job, castability, ring_id, weight, stone_seats, watertight | 352.8 | 5.04 (general_body) |
| glbr0031 | length_mm 180 | escalated | quality | {"verdict": "fail", "gate": "escalate", "failing": ["content"], "summary": "quality gate: escalate (content: set stones vs the reading 24 vs bar 28 on… | job | 1630.4 | 5.31 (check) |
| glbr0013 | length_mm 180 | escalated | quality | {"verdict": "fail", "gate": "escalate", "failing": ["content"], "summary": "quality gate: escalate (content: set stones vs the reading 22 vs bar 26 on… | job | 982.5 | 3.97 (check) |
| glbr0020 | length_mm 180 | escalated | compare | no recorded photo-vs-CAD judge answer for this build (offline: a new build is a new sheet) | job | 806.8 | 2.92 (compare_0) |

## Bangle

| Design | Order | Outcome | First failing step | Cause | Every failing check | Seconds | Peak GB (step) |
|---|---|---|---|---|---|---|---|
| CB20 | length_mm 180 | escalated | cad_intent | BraceletError: bangle stones: 900 pave stones of 1.3 mm in 6 rows need 219.1 mm, the piece has 193.8 | job, castability, ring_id, weight, stone_seats, watertight | 9.0 | 1.25 (between steps) |
| CB21 | length_mm 180 | escalated | cad_build | PlanGap: the reading asks for more than the design carries: technique:relief.figurative = relief.figurative: no builder claims it; motif:custom:panthe… | job, castability, ring_id, weight, stone_seats, watertight | 226.4 | 4.82 (general_body) |
| CB22 | length_mm 180 | escalated | cad_build | PlanGap: the reading asks for more than the design carries: technique:texture.scale = texture.scale: no builder claims it; technique:relief.figurative… | job, ring_id, stone_seats | 1345.4 | 7.3 (check) |
| N7 | length_mm 180 | escalated | quality | {"verdict": "fail", "gate": "escalate", "failing": ["surface", "detail", "content"], "summary": "quality gate: escalate (surface: lumpy skin: plain-me… | job | 564.9 | 3.15 (check) |
| N8 | length_mm 180 | escalated | cad_intent | BraceletError: bangle stones: 10 stones of up to 31.0 mm need 357.8 mm, the front has 226.4 | job, castability, ring_id, weight, stone_seats, watertight | 10.3 | 1.22 (between steps) |

## Necklace

| Design | Order | Outcome | First failing step | Cause | Every failing check | Seconds | Peak GB (step) |
|---|---|---|---|---|---|---|---|
| H5 | length_mm 450 | escalated | cad_intent | PlanGap: piece.category = necklace: the CAD library builds only bracelet, pendant, ring | job, castability, weight, stone_seats, watertight | 19.7 | 1.68 (photo_gate) |

## Pendant

| Design | Order | Outcome | First failing step | Cause | Every failing check | Seconds | Peak GB (step) |
|---|---|---|---|---|---|---|---|
| CB10 | no size | escalated | cad_build | PlanGap: the reading asks for more than the design carries: technique:engraving.hand = engraving.hand: no builder claims it; stones[0] = 30 x round (m… | job, castability, weight, stone_seats, watertight | 15.2 | 1.64 (general_body) |
| CB16 | no size | escalated | cad_build | PlanGap: the reading asks for more than the design carries: stones[1] = 2 x pear (eye, single, prong): no layout rule for it; stones[2] = 4 x pear (ac… | job, castability, weight, stone_seats, watertight | 20.9 | 1.65 (general_body) |
| neck10010 | no size | escalated | compare | no recorded photo-vs-CAD judge answer for this build (offline: a new build is a new sheet) | job | 707.9 | 2.56 (compare_0) |
| N5 | no size | escalated | cad_build | PlanGap: the reading asks for more than the design carries: motif:custom:double_c = custom:double_c: no builder claims it | job, castability, weight, stone_seats, watertight | 16.7 | 1.64 (general_body) |
| crossrod | no size | escalated | image_to_3d | no cached 3D sketch of this photo (offline: none is generated) | job, castability, weight, stone_seats, watertight | 55.2 | 8.01 (photo_gate) |
| gpd0006 | no size | escalated | image_to_3d | no cached 3D sketch of this photo (offline: none is generated) | job, castability, weight, stone_seats, watertight | 11.7 | 1.59 (photo_gate) |

## Earrings

| Design | Order | Outcome | First failing step | Cause | Every failing check | Seconds | Peak GB (step) |
|---|---|---|---|---|---|---|---|
| H7 | no size | escalated | cad_intent | PlanGap: piece.category = earring: the CAD library builds only bracelet, pendant, ring | job, castability, weight, stone_seats, watertight | 11.9 | 1.7 (general_body) |
| CB17 | no size | escalated | cad_intent | PlanGap: piece.category = earring: the CAD library builds only bracelet, pendant, ring | job, castability, weight, stone_seats, watertight | 13.0 | 1.69 (general_body) |
| CB18 | no size | escalated | cad_intent | PlanGap: piece.category = earring: the CAD library builds only bracelet, pendant, ring | job, castability, weight, stone_seats, watertight | 14.4 | 1.69 (general_body) |
| CB19 | no size | escalated | cad_intent | PlanGap: piece.category = earring: the CAD library builds only bracelet, pendant, ring | job, castability, weight, stone_seats, watertight | 13.6 | 1.63 (general_body) |
| N6 | no size | escalated | cad_intent | PlanGap: piece.category = earring: the CAD library builds only bracelet, pendant, ring | job, castability, weight, stone_seats, watertight | 11.6 | 1.62 (general_body) |
| earring122 | no size | escalated | cad_intent | no CAD path for a earring | job, castability, weight, stone_seats, watertight | 93.2 | 8.1 (photo_gate) |

## Time and memory per step

Seconds: all attempts of a design summed. Peak GB: of the whole process tree while the step ran, sampled (a step shorter than the sampling period has none).

| Step | Designs | Median s | Max s | Peak GB |
|---|---|---|---|---|
| compare_0 | 16 | 457.1 | 722.1 | 4.83 |
| cad_reference | 7 | 191.0 | 485.5 | 5.41 |
| general_body | 12 | 4.7 | 341.0 | 5.04 |
| cad_build | 21 | 8.1 | 230.6 | 3.26 |
| quality | 16 | 33.4 | 220.4 | 3.5 |
| export | 16 | 30.2 | 159.6 | 6.35 |
| castfix | 16 | 15.1 | 106.9 | 4.49 |
| castability | 16 | 14.3 | 74.5 | 3.51 |
| cad_intent | 29 | 0.1 | 74.3 | 3.75 |
| photo_gate | 32 | 2.2 | 63.0 | 8.42 |
| one_copy | 7 | 0.2 | 39.2 | 8.25 |
| weigh | 16 | 1.3 | 19.0 | 2.89 |
| judge | 16 | 2.9 | 4.0 | 3.2 |
| image_to_3d | 29 | 1.1 | 1.3 | 1.29 |
| preprocess | 32 | 0.1 | 1.2 | 0.88 |
| render | 16 | 0.1 | 0.6 | 2.76 |
| photo_detail | 32 | 0.0 | 0.0 |  |
| between steps | 0 |  |  | 5.72 |
| check | 0 |  |  | 7.44 |
| reading_check | 32 | 0.0 | 0.0 |  |
| recommend | 32 | 0.0 | 0.0 |  |
| stone_options | 32 | 0.0 | 0.0 |  |
| understand | 32 | 0.0 | 0.0 |  |
