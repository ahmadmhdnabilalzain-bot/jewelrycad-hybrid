# Proof run

**0 of 65 designs pass, 65 fail.** Engine 2aae3a650 (key 990d1eab54b2b548-0d31186e), set cfd27a69af409007.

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
| 56 | no result | no result: not run or the run was lost | H4, H5, H7, CB01, CB02, CB03, CB04, CB05, CB07, CB08, CB09, CB10, CB11, CB12, CB13, CB14, CB16, CB17, CB18, CB19, CB20, CB21, CB22, CB23, ring008, rg112, rg154, rg168, rg193, rg230, scrollband, mermaid, glbr0031, neck10010, N1, N2, N3, N4, N5, N6, N7, N8, rg158, rg180, rg188, rg190, stark, r46, dragon, panther, sunflower, crossrod, earring122, glbr0013, glbr0020, gpd0006 |
| 7 | compare | no recorded photo-vs-CAD judge answer for this build (offline: a new build is a new sheet) | H1, H2, H3, fivestone, rg173, ring021, adcad323 |
| 1 | quality | {"verdict": "fail", "gate": "escalate", "failing": ["stones", "content"], "summary": "quality gate: escalate (stones: stone N (round N pave) culet b… | pavedome |
| 1 | quality | {"verdict": "fail", "gate": "escalate", "failing": ["stones"], "summary": "quality gate: escalate (stones: stone N (princess N\uNdN claw) culet buri… | H6 |

## Every failing check of the closest attempt

A design fails on all of these, not only on its first. `job`: a step did not finish (offline, often the photo-vs-CAD judge).

| Designs | Check | Ids |
|---|---|---|
| 9 | job | H1, H2, H3, H6, fivestone, rg173, pavedome, ring021, adcad323 |
| 2 | castability | H6, pavedome |
| 2 | stone_seats | H6, pavedome |

## Ring

| Design | Order | Outcome | First failing step | Cause | Every failing check | Seconds | Peak GB (step) |
|---|---|---|---|---|---|---|---|
| H1 | us 7 | escalated | compare | no recorded photo-vs-CAD judge answer for this build (offline: a new build is a new sheet) | job | 909.9 | 5.31 (cad_reference) |
| H2 | us 7 | escalated | compare | no recorded photo-vs-CAD judge answer for this build (offline: a new build is a new sheet) | job | 710.1 | 4.65 (cad_reference) |
| H3 | us 7 | escalated | compare | no recorded photo-vs-CAD judge answer for this build (offline: a new build is a new sheet) | job | 657.6 | 4.91 (cad_reference) |
| H6 | us 7 | escalated | quality | {"verdict": "fail", "gate": "escalate", "failing": ["stones"], "summary": "quality gate: escalate (stones: stone 0 (princess 7\u00d77 claw) culet buri… | job, castability, stone_seats | 686.8 | 4.71 (cad_reference) |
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
| fivestone | us 7 | escalated | compare | no recorded photo-vs-CAD judge answer for this build (offline: a new build is a new sheet) | job | 611.4 | 4.52 (cad_reference) |
| rg154 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| rg168 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| rg173 | us 7 | escalated | compare | no recorded photo-vs-CAD judge answer for this build (offline: a new build is a new sheet) | job | 651.8 | 4.52 (cad_reference) |
| rg193 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| rg230 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| scrollband | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| pavedome | us 7 | escalated | quality | {"verdict": "fail", "gate": "escalate", "failing": ["stones", "content"], "summary": "quality gate: escalate (stones: stone 0 (round 0.8 pave) culet b… | job, castability, stone_seats | 1310.9 | 5.4 (cad_reference) |
| mermaid | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| N1 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| N2 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| N3 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| N4 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| rg158 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| rg180 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| rg188 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| rg190 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| ring021 | us 7 | escalated | compare | no recorded photo-vs-CAD judge answer for this build (offline: a new build is a new sheet) | job | 583.1 | 8.04 (photo_gate) |
| adcad323 | us 7 | escalated | compare | no recorded photo-vs-CAD judge answer for this build (offline: a new build is a new sheet) | job | 617.2 | 7.82 (photo_gate) |
| stark | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| r46 | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| dragon | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| panther | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |
| sunflower | us 7 | no result | no result | no result: not run or the run was lost |  |  |  |

## Bracelet

| Design | Order | Outcome | First failing step | Cause | Every failing check | Seconds | Peak GB (step) |
|---|---|---|---|---|---|---|---|
| H4 | length_mm 180 | no result | no result | no result: not run or the run was lost |  |  |  |
| CB23 | length_mm 180 | no result | no result | no result: not run or the run was lost |  |  |  |
| glbr0031 | length_mm 180 | no result | no result | no result: not run or the run was lost |  |  |  |
| glbr0013 | length_mm 180 | no result | no result | no result: not run or the run was lost |  |  |  |
| glbr0020 | length_mm 180 | no result | no result | no result: not run or the run was lost |  |  |  |

## Bangle

| Design | Order | Outcome | First failing step | Cause | Every failing check | Seconds | Peak GB (step) |
|---|---|---|---|---|---|---|---|
| CB20 | length_mm 180 | no result | no result | no result: not run or the run was lost |  |  |  |
| CB21 | length_mm 180 | no result | no result | no result: not run or the run was lost |  |  |  |
| CB22 | length_mm 180 | no result | no result | no result: not run or the run was lost |  |  |  |
| N7 | length_mm 180 | no result | no result | no result: not run or the run was lost |  |  |  |
| N8 | length_mm 180 | no result | no result | no result: not run or the run was lost |  |  |  |

## Necklace

| Design | Order | Outcome | First failing step | Cause | Every failing check | Seconds | Peak GB (step) |
|---|---|---|---|---|---|---|---|
| H5 | length_mm 450 | no result | no result | no result: not run or the run was lost |  |  |  |

## Pendant

| Design | Order | Outcome | First failing step | Cause | Every failing check | Seconds | Peak GB (step) |
|---|---|---|---|---|---|---|---|
| CB10 | no size | no result | no result | no result: not run or the run was lost |  |  |  |
| CB16 | no size | no result | no result | no result: not run or the run was lost |  |  |  |
| neck10010 | no size | no result | no result | no result: not run or the run was lost |  |  |  |
| N5 | no size | no result | no result | no result: not run or the run was lost |  |  |  |
| crossrod | no size | no result | no result | no result: not run or the run was lost |  |  |  |
| gpd0006 | no size | no result | no result | no result: not run or the run was lost |  |  |  |

## Earrings

| Design | Order | Outcome | First failing step | Cause | Every failing check | Seconds | Peak GB (step) |
|---|---|---|---|---|---|---|---|
| H7 | no size | no result | no result | no result: not run or the run was lost |  |  |  |
| CB17 | no size | no result | no result | no result: not run or the run was lost |  |  |  |
| CB18 | no size | no result | no result | no result: not run or the run was lost |  |  |  |
| CB19 | no size | no result | no result | no result: not run or the run was lost |  |  |  |
| N6 | no size | no result | no result | no result: not run or the run was lost |  |  |  |
| earring122 | no size | no result | no result | no result: not run or the run was lost |  |  |  |

## Time and memory per step

Seconds: all attempts of a design summed. Peak GB: of the whole process tree while the step ran, sampled (a step shorter than the sampling period has none).

| Step | Designs | Median s | Max s | Peak GB |
|---|---|---|---|---|
| compare_0 | 9 | 401.7 | 444.4 | 4.55 |
| cad_reference | 7 | 202.3 | 379.7 | 5.38 |
| quality | 9 | 25.9 | 131.3 | 3.22 |
| export | 9 | 24.4 | 110.0 | 4.57 |
| photo_gate | 9 | 6.0 | 59.2 | 8.12 |
| cad_build | 9 | 15.6 | 49.2 | 3.35 |
| castfix | 9 | 13.6 | 32.1 | 3.89 |
| castability | 9 | 12.2 | 23.8 | 2.92 |
| judge | 9 | 2.8 | 3.3 | 3.09 |
| cad_intent | 9 | 0.0 | 3.3 | 1.86 |
| weigh | 9 | 0.8 | 3.1 | 2.37 |
| image_to_3d | 9 | 1.2 | 1.3 | 1.24 |
| render | 9 | 0.2 | 0.6 | 2.54 |
| preprocess | 9 | 0.1 | 0.5 | 0.83 |
| photo_detail | 9 | 0.0 | 0.0 |  |
| one_copy | 1 | 0.0 | 0.0 |  |
| understand | 9 | 0.0 | 0.0 |  |
| between steps | 0 |  |  | 4.07 |
| check | 0 |  |  | 4.53 |
| reading_check | 9 | 0.0 | 0.0 |  |
| recommend | 9 | 0.0 | 0.0 |  |
| stone_options | 9 | 0.0 | 0.0 |  |
