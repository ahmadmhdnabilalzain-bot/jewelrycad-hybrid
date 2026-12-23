"""The one place that says which Tripo model a job buys and what it costs (checked against developers.tripo3d.ai,
2026-12-22). Benchmarks pin their own model (analysis/BENCHMARK_POLICY.md rule 3) and do not read MODEL.

H3.5 (v3.5-20261108) is Tripo's newest and recommended model since December 2026: up to 5,000,000 faces in detailed
geometry where H3.1 stops at 2,000,000, and it can enlarge a small photo first (`upscale`). Every form this project has
judged was made with H3.1, so MODEL changes only after both were compared on the same jewelry photos.
"""
H31, H35 = 'v3.1-20260211', 'v3.5-20261108'
MODEL = H31
DOLLARS_PER_CREDIT = 0.01
CREDITS = {H31: 40, H35: 45}           # one image-to-model with detailed geometry and no texture
UPSCALES = {H35}                       # the models that accept upscale=true; the others answer 400 / 1004


def credits(model: str = MODEL) -> int:
    if model not in CREDITS:
        raise ValueError(f'{model}: no price known; read developers.tripo3d.ai and add it to CREDITS')
    return CREDITS[model]


def check(body: dict) -> dict:
    """The request body, or ValueError before anything is sent."""
    if body.get('upscale') and body['model'] not in UPSCALES:
        raise ValueError(f"{body['model']} does not take upscale; only {', '.join(sorted(UPSCALES))} does")
    return body
