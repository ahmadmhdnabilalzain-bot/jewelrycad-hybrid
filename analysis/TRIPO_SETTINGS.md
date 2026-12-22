# Tripo: which model and settings a job buys

Checked against developers.tripo3d.ai on 2026-12-22. The code reads all of it from `engine/tripo_settings.py`.

## What we send
Background removed, cropped, square (`engine/preprocess.py`), then image-to-model: `v3.1-20260211`,
`geometry_quality: detailed`, `texture: false`, `pbr: false`, `enable_image_autofix: true`. 40 credits, $0.40.

| Setting | State |
|---|---|
| Model | **One behind.** `v3.5-20261108` (H3.5) came out in December 2026 and is Tripo's recommended model. Ours is still served, without an end date |
| Detail | H3.1 stops at 2,000,000 faces, H3.5 at 5,000,000. The form of CB03 has 1,924,660: at the ceiling |
| `upscale` | New, H3.5 only, no extra charge: enlarges a small photo first. The luxury photos are mostly around 800 px |
| Texture off | Right for us: the photo gives colour, and it costs less |
| `quad`, `smart_low_poly` | Off, right: they cut the detail to 150,000 and 20,000 faces |
| `face_limit` | Left out: the model chooses |
| Autofix on the four-view route | The docs list it for a single image only. The code sends it once and repeats without it when refused; nothing is charged for the refusal |
| Keeping results | Tripo deletes them after 7 days (since 2026-12-01). We download at once, so nothing changes |

The settings comparison of issue #298 was never run: there is no result for any setting but the photo's preparation
(`PHASE0B_RESULTS.md`) and the four-view route (`multiview/`).

## The comparison to run (needs the founder's yes: 360 credits, $3.60)
The H3.1 forms are paid for already, so only H3.5 is bought: four photos of sculpted animals, two settings
each, 45 credits a form.

| Photo | What the H3.1 form was like |
|---|---|
| CB03 hedgehog | spikes melted |
| CB04 double lion | outline good (0.957 before any change); two faces and a mane, the hardest detail of the set |
| CB05 tiger | halo and cabochon melted, face |
| CB21 animal cuff | the head was another animal |

A: today's settings on H3.5. B: A with `upscale: true`.

Judged before anything is built on them: (1) overlap of the outline through the fitted camera; (2) three fresh readers, who
see the photo and the three forms in the same grey material in mixed order, without names, and rank face, small shapes and
hidden sides. H3.5 becomes `MODEL` when it wins on at least three of the four photos and is worse on none; its setting is
the better one of A and B. Otherwise H3.1 stays, and this page says why.
