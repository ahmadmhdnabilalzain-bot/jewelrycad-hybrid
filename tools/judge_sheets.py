"""The independent API judge for photo-vs-CAD compare sheets (ledger #66 rule R2: no agent grades its own build;
analysis/JUDGE_INDEPENDENT.md). Workflow .github/workflows/judge.yml runs it; a session runs `pack` and `merge`.

    uv run python tools/judge_sheets.py pack JOB_DIR_OR_REQUEST [...] --out sheets.zip
        every compare/request.json (engine/cad/compare.request) and its sheet into one zip with manifest.json
    uv run python tools/judge_sheets.py run --sheets sheets.zip --out judgments.json [--max-calls 10] [--dry-run]
        one Anthropic API call per sheet: engine/judge.py rubric v3 (RUBRIC, RUBRIC_JSON_SCHEMA, rubric_verdict) and
        the compare QUESTIONS for the photo and the CAD, in one structured answer. The output is in the
        analysis/compare/answers.json format ({design: {sheet_sha: {photo, cad, notes, judge, judge_id, rubric}}}),
        judge "anthropic-v3". --dry-run makes no call and costs $0: it builds every request, checks it and prints
        the call count and the estimated cost. --max-calls is capped at HARD_CAP whatever is asked.
    uv run python tools/judge_sheets.py merge judgments.json [--answers analysis/compare/answers.json]
        the API judgments into answers.json (a later API judgment of the same sheet replaces the earlier one)

The sheet (compare.sheet) is cut back into its tiles: row 1 the photo and the CAD renders, row 2 the photo's zooms,
row 3 the CAD hero's zooms. The photo and its zooms go in as the rubric's REFERENCE, the renders and the CAD zooms
as the CANDIDATE. No refusal fallback to another model: a judgment from a model other than the calibrated one would
not be calibrated, so a refused sheet is reported and left unanswered.
"""
from __future__ import annotations

import argparse
import base64
import io
import json
import math
import sys
import time
import uuid
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "engine")]

MODEL = "claude-opus-5-6"
EFFORT = "high"
HARD_CAP = 60                          # calls per run, whatever --max-calls says
PRICE_PER_MTOK = {"claude-opus-5-6": (4.00, 20.00)}  # (input, output) USD, Anthropic first-party rates (2026-10)
OUT_TOKENS_EST = 6000                  # thinking at effort high + the JSON answer, per call (estimate)
TILE, LABEL = 640, 28                  # compare.sheet's tile size and label band


def tiles(sheet_path):
    """compare.sheet's tiles: {'photo', 'renders', 'photo_zooms', 'cad_zooms'} as PIL images (blank tiles dropped)."""
    from PIL import Image
    import numpy as np
    im = Image.open(sheet_path).convert("RGB")
    cols, rows = max(1, im.width // TILE), max(1, im.height // (TILE + LABEL))
    grid = []
    for r in range(rows):
        row = []
        for c in range(cols):
            t = im.crop((c * TILE, r * (TILE + LABEL) + LABEL, (c + 1) * TILE, (r + 1) * (TILE + LABEL)))
            if np.asarray(t).min() < 250:  # not blank
                row.append(t)
        grid.append(row)
    grid += [[]] * (3 - len(grid))
    return {"photo": grid[0][:1], "renders": grid[0][1:], "photo_zooms": grid[1], "cad_zooms": grid[2]}


def _b64(im) -> str:
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return base64.standard_b64encode(buf.getvalue()).decode()


def image_tokens(im) -> int:
    """The API's estimate for an image: about width x height / 750 tokens (after its 1568 px long-side resize)."""
    w, h = im.size
    k = min(1.0, 1568 / max(w, h))
    return math.ceil(w * k * h * k / 750)


def schema():
    import judge as J
    from cad import compare as C
    props = {k: ({"type": "integer"} if v[0] == "int" else {"type": "string"} if v[0] == "str"
                 else {"type": "string", "enum": list(v[0])}) for k, v in C.QUESTIONS.items()}
    side = {"type": "object", "properties": props, "required": list(C.QUESTIONS), "additionalProperties": False}
    return {"type": "object", "properties": {"photo": side, "cad": side, "notes": {"type": "string"},
                                             "rubric": J.RUBRIC_JSON_SCHEMA},
            "required": ["photo", "cad", "notes", "rubric"], "additionalProperties": False}


def system_prompt() -> str:
    import judge as J
    from cad import compare as C
    return (J.RUBRIC + "\nSTRUCTURAL QUESTIONS. Besides the rubric (put it in \"rubric\"), answer each question below "
            "twice: for the REFERENCE photo (\"photo\") and, separately, for the CANDIDATE CAD (\"cad\"). Count what you "
            "see; do not copy the photo's answers into the CAD's. Put anything else the CAD lacks or adds in "
            "\"notes\".\n" + "\n".join(f"- {k}: {v[1]}" for k, v in C.QUESTIONS.items()))


def build_request(sheet_path, model: str = MODEL, effort: str = EFFORT) -> tuple[dict, int]:
    """(messages.create kwargs, estimated input tokens) for one sheet."""
    t = tiles(sheet_path)
    if not t["photo"] or not t["renders"]:
        raise ValueError(f"{sheet_path}: no photo or no CAD render on the sheet")
    content, ntok = [], 0

    def add(label, ims):
        nonlocal ntok
        if not ims:
            return
        content.append({"type": "text", "text": label})
        for im in ims:
            content.append({"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": _b64(im)}})
            ntok += image_tokens(im)

    add("REFERENCE photo:", t["photo"])
    add("REFERENCE photo zooms (the photo's own pixels, enlarged):", t["photo_zooms"])
    add(f"CANDIDATE renders ({len(t['renders'])} views):", t["renders"])
    add("CANDIDATE hero render zooms:", t["cad_zooms"])
    content.append({"type": "text", "text": "Score the candidate against the reference with the rubric, and answer "
                                            "the structural questions for the photo and for the CAD."})
    system = system_prompt()
    ntok += math.ceil(len(system) / 3.5) + 200
    kw = {"model": model, "max_tokens": 16000, "system": system, "thinking": {"type": "adaptive"},
          "output_config": {"effort": effort, "format": {"type": "json_schema", "schema": schema()}},
          "messages": [{"role": "user", "content": content}]}
    return kw, ntok


def cost(model: str, tok_in: float, tok_out: float) -> float:
    pin, pout = PRICE_PER_MTOK.get(model, PRICE_PER_MTOK[MODEL])
    return tok_in / 1e6 * pin + tok_out / 1e6 * pout


def parse(raw: dict, model: str, run_id: str, resp_id: str = "") -> dict:
    """An API answer -> an answers.json record, with the engine's own rubric verdict."""
    import judge as J
    j = J.parse_judgment(raw["rubric"], f"anthropic-v3:{model}")
    return {"photo": raw["photo"], "cad": raw["cad"], "notes": raw.get("notes", ""), "judge": "anthropic-v3",
            "judge_id": f"anthropic-v3:{model}:{run_id}", "response_id": resp_id, "rubric_version": J.RUBRIC_VERSION,
            "rubric": {**raw["rubric"], "engine_verdict": J.rubric_verdict(j), "weighted": round(j.weighted, 3)}}


def load_sheets(src) -> tuple[list[dict], Path]:
    """The manifest entries and the folder holding their sheets (a zip is unpacked next to it)."""
    src = Path(src)
    if src.suffix == ".zip":
        d = src.with_suffix("")
        with zipfile.ZipFile(src) as z:
            for n in z.namelist():  # no path outside the folder
                if n.startswith("/") or ".." in Path(n).parts:
                    raise ValueError(f"unsafe path in {src}: {n}")
            z.extractall(d)
        src = d
    return json.loads((src / "manifest.json").read_text()), src


def ask(client, request: dict, model: str, run_id: str) -> tuple[dict | None, str, int, int]:
    """One paid call → (the answer record or None, why there is none, input tokens, output tokens). Nothing that one
    answer does may stop the run: the answers before it are paid for."""
    try:
        resp = client.messages.create(**request)
    except Exception as ex:
        return None, f"{type(ex).__name__}: {ex}", 0, 0
    used = resp.usage.input_tokens, resp.usage.output_tokens
    if resp.stop_reason != "end_turn":      # a refusal, or an answer cut off at max_tokens
        return None, str(resp.stop_reason), *used
    try:
        raw = json.loads(next(b.text for b in resp.content if b.type == "text"))
        return parse(raw, model, run_id, resp.id), "", *used
    except (StopIteration, ValueError, KeyError, TypeError) as ex:
        return None, f"unreadable answer: {type(ex).__name__}: {ex}", *used


def run(sheets, out, max_calls: int = 10, dry_run: bool = False, model: str = MODEL, effort: str = EFFORT,
        client=None, run_id: str | None = None) -> dict:
    """Judge every sheet, at most min(max_calls, HARD_CAP) API calls. Returns the run summary. The answers and the
    summary are written after every call."""
    entries, base = load_sheets(sheets)
    cap = min(int(max_calls), HARD_CAP)
    run_id = run_id or time.strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:6]
    todo = entries[:cap]
    requests = [(e, *build_request(base / e["sheet"], model, effort)) for e in todo]
    est_in, est_out = sum(n for *_, n in requests), OUT_TOKENS_EST * len(todo)
    est = cost(model, est_in, est_out)
    print(f"[judge] {len(entries)} sheets, {len(todo)} calls planned (cap {cap}), estimated "
          f"{est_in:,} input + {est_out:,} output tokens = ${est:.2f} ({model}, effort {effort})", flush=True)
    summary = {"run_id": run_id, "model": model, "effort": effort, "dry_run": dry_run, "sheets": len(entries),
               "calls_planned": len(todo), "cap": cap,
               "over_cap_skipped": [e["design"] + "/" + e["sheet_sha"] for e in entries[cap:]],
               "estimate": {"input_tokens": est_in, "output_tokens": est_out, "usd": round(est, 4)},
               "calls": 0, "judged": 0, "failed": [], "usage": {"input_tokens": 0, "output_tokens": 0, "usd": 0}}
    out, answers = Path(out), {}
    out.parent.mkdir(parents=True, exist_ok=True)

    def save():
        out.write_text(json.dumps(answers, indent=1, sort_keys=True))
        out.with_name(out.stem + "_summary.json").write_text(json.dumps(summary, indent=1))

    save()
    if not dry_run and client is None:
        import anthropic
        client = anthropic.Anthropic(max_retries=0)  # every HTTP call is counted against the cap
    for e, request, _ in [] if dry_run else requests:
        record, why, used_in, used_out = ask(client, request, model, run_id)
        summary["calls"] += 1
        usage = summary["usage"]
        usage["input_tokens"] += used_in
        usage["output_tokens"] += used_out
        usage["usd"] = round(cost(model, usage["input_tokens"], usage["output_tokens"]), 4)
        if record:
            answers.setdefault(e["design"], {})[e["sheet_sha"]] = record
            summary["judged"] += 1
        else:
            summary["failed"].append({"sheet": e["sheet_sha"], "design": e["design"], "error": why})
        save()
        print(f"[judge] {e['design']} {e['sheet_sha']}: {record['rubric']['engine_verdict'] if record else why}", flush=True)
    usage = summary["usage"]
    print(f"[judge] calls made: {summary['calls']}; tokens {usage['input_tokens']:,} in / {usage['output_tokens']:,} out; "
          f"cost ${usage['usd']:.2f}", flush=True)
    return summary


def pack(items, out) -> int:
    """compare/request.json files (or job dirs holding them) and their sheets -> one zip with manifest.json."""
    reqs = []
    for it in items:
        p = Path(it)
        reqs += sorted(p.rglob("compare/request.json")) if p.is_dir() else [p]
    manifest = []
    with zipfile.ZipFile(out, "w") as z:
        for rp in reqs:
            r = json.loads(rp.read_text())
            sheet = Path(r["sheet"])
            if not sheet.is_absolute():
                sheet = rp.parent.parent / sheet
            name = f"sheets/{r['design']}_{r['sheet_sha']}.jpg"
            z.write(sheet, name)
            manifest.append({"design": r["design"], "round": r.get("round"), "sheet_sha": r["sheet_sha"],
                             "builder_id": r.get("builder_id"), "sheet": name})
        z.writestr("manifest.json", json.dumps(manifest, indent=1))
    print(f"packed {len(manifest)} sheets into {out}")
    return len(manifest)


def merge(judgments, answers=None) -> int:
    from cad import compare as C
    path = Path(answers or C.ANSWERS)
    data = json.loads(path.read_text()) if path.exists() else {}
    new = json.loads(Path(judgments).read_text())
    n = 0
    for design, recs in new.items():
        for sha, rec in recs.items():
            if rec.get("judge") != "anthropic-v3" or not rec.get("judge_id"):
                raise SystemExit(f"{design}/{sha}: not an API judgment (judge {rec.get('judge')!r})")
            data.setdefault(design, {})[sha] = rec
            n += 1
    path.write_text(json.dumps(data, indent=1, sort_keys=True))
    print(f"merged {n} API judgments into {path}")
    return n


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pack")
    p.add_argument("items", nargs="+")
    p.add_argument("--out", required=True)
    r = sub.add_parser("run")
    r.add_argument("--sheets", required=True, help="a pack zip or its unpacked folder")
    r.add_argument("--out", required=True)
    r.add_argument("--max-calls", type=int, default=10)
    r.add_argument("--dry-run", action="store_true")
    r.add_argument("--model", default=MODEL)
    r.add_argument("--effort", default=EFFORT)
    m = sub.add_parser("merge")
    m.add_argument("judgments")
    m.add_argument("--answers")
    a = ap.parse_args(argv)
    if a.cmd == "pack":
        pack(a.items, a.out)
    elif a.cmd == "run":
        s = run(a.sheets, a.out, a.max_calls, a.dry_run, a.model, a.effort)
        return 1 if s["failed"] else 0
    else:
        merge(a.judgments, a.answers)
    return 0


if __name__ == "__main__":
    sys.exit(main())
