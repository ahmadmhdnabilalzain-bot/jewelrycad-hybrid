"""Self-check for engine/synth.py, the building-block vocabulary and the benchmark policy (offline, no credits).
Run: uv run python engine/test_synth.py"""
import collections
import json
import sys
import tempfile
import time
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import synth as Y  # noqa: E402

# 1. the vocabulary: every block is complete and honest about what builds it
blocks = Y.load_blocks()
assert len(blocks) >= 30, len(blocks)
for name, b in blocks.items():
    assert b["slot"] in ("piece", "shank", "head", "pave", "ornament", "finding"), name
    assert b["status"] in ("built", "composed", "ai_form", "missing"), name
    assert "engine" in b and "params" in b and "test_status" in b and b.get("taxonomy"), name
    if b["status"] == "missing":
        assert b.get("follow_up") or b.get("pending"), f"{name}: missing block without a follow-up or pending PR"
for slot in ("shank", "head", "pave", "ornament", "finding"):
    assert sum(b["slot"] == slot for b in blocks.values()) >= 3, slot
for must in ("head.prong", "head.bezel", "head.halo", "head.channel", "head.bar", "head.cluster", "head.tension",
             "pave.flat", "pave.cylindrical", "pave.freeform", "lattice.grid", "filigree.scroll", "sculpted.organic",
             "engraving.groove", "texture.surface", "finding.bail", "link.hinge", "piece.bangle"):
    assert must in blocks, must

# 2. the plan: deterministic, every synthesisable block ≥ 10 times, every compatible pair at least once
plan = Y.make_plan(320, 49)
assert plan == Y.make_plan(320, 49), "plan must be deterministic"
committed = json.loads((ROOT / "analysis" / "synth" / "plan.json").read_text())
assert committed["cases"] == plan["cases"], "analysis/synth/plan.json is stale: run `engine/synth.py plan`"
assert plan["n"] == 320 and len({c["id"] for c in plan["cases"]}) == 320
count = collections.Counter(b for c in plan["cases"] for b in c["blocks"])
synthesised = {n for n, b in blocks.items() if b.get("synth")}
for n in synthesised:
    assert count[n] >= 10, (n, count[n])
assert set(count) <= set(blocks), set(count) - set(blocks)
pairs = set().union(*(Y._pairs(c["blocks"]) for c in plan["cases"]))
assert len(pairs) == plan["pairs_total"], "every compatible pair of blocks is exercised"
defects = collections.Counter(c["defect"] for c in plan["cases"])
assert 0.08 <= sum(v for k, v in defects.items() if k) / 320 <= 0.2, defects
assert all(c["defect"] == "thin_wire" for c in plan["cases"] if c["defect"] and c.get("ornament") == "lattice.grid")
print(f"plan: {plan['n']} cases, {len(count)} blocks, {len(pairs)} pairs, defects {dict(defects)}")

# 3. ground truth is deterministic; the twin jitter only moves sizes
case = next(c for c in plan["cases"] if c["blocks"] == ["piece.ring", "shank.classic", "head.prong"])
p1, p2 = Y.sample_params(case), Y.sample_params(case)
assert p1 == p2 and Y.sample_params(case, jitter=0.03)["head"]["stone_d"] != p1["head"]["stone_d"]

# 4. builds against known answers (a few fast cases; the full run is the synth workflow)
meta = blocks


def build(blocks_wanted, defect=None):
    c = next(c for c in plan["cases"] if c["blocks"] == blocks_wanted and c["defect"] == defect)
    return c, Y.build_case(c, meta)


c, b = build(["piece.ring", "shank.classic", "head.prong"])
r = Y.check_build(c, b)
print("prong solitaire:", r["status"], {k: r["checks"][k] for k in ("id_error", "gem_in_metal_max", "bodies")})
assert r["status"] == "pass", r
assert abs(r["checks"]["id_error"]) <= Y.ID_TOL and r["checks"]["stones_built"] == 1
assert b.spec["piece"]["type"] == "ring.solitaire" and b.spec["stones"][0]["setting"] == "prong"
assert b.spec["stones"][0]["prongs"] == p1["head"]["n_prongs"]
rr = Y.check_repair(c, b)
assert rr["status"] == "pass", rr

c, b = build(["piece.ring", "shank.classic", "head.channel"])
r = Y.check_build(c, b)
assert r["status"] == "pass" and r["checks"]["stones_built"] == b.truth["intended_stones"], r
assert b.spec["stones"][0]["setting"] == "channel"

# shank.euro_knife: the section profile is sampled per case; ID and the bottom W x T still hold, spec names it
c, b = build(["piece.ring", "shank.euro_knife"])
sec = Y.sample_params(c)["shank"]["section"]
r = Y.check_build(c, b)
print("euro/knife shank:", sec, r["status"], {k: r["checks"].get(k) for k in ("id_error", "section")})
assert sec in Y.EURO_KNIFE_SECTIONS and r["status"] == "pass" and r["checks"]["section_ok"], r
assert b.spec["shank"]["profile"] == Y.EURO_KNIFE_SECTIONS[sec]
assert {Y.sample_params(c)["shank"]["section"] for c in plan["cases"] if c["shank"] == "shank.euro_knife"} \
    == set(Y.EURO_KNIFE_SECTIONS), "every section profile is exercised"

c, b = build(["piece.earring_stud", "head.bezel", "finding.ear_post"])
r = Y.check_build(c, b)
assert r["status"] == "pass", r
expect = "built" if Y._optional("findings") else "not_covered"
assert b.covered["finding.ear_post"] == expect, b.covered

# a block with no engine builder is not_covered at build, but its test geometry still runs downstream
c, b = build(["piece.ring", "shank.classic", "lattice.grid"])
assert b.covered["lattice.grid"] == "not_covered" and b.truth["wire_d"] >= 0.3
res = {"blocks": c["blocks"], "stages": {s: {"status": "pass"} for s in Y.STAGES}}
att = Y._attribute(res, b.covered)
assert att["lattice.grid"]["build"] == "not_covered" and att["lattice.grid"]["castability"] == "pass"
assert att["shank.classic"]["build"] == "pass"

# 5. castability ground truth: a planted 0.07 mm fin (beyond every proven file) must FAIL
c = next(c for c in plan["cases"] if c["defect"] == "thin_fin" and c["piece"] == "piece.pendant")
b = Y.build_case(c, meta)
cr = Y.check_castability(c, b)
print("planted fin:", cr["checks"]["verdict"], cr["status"])
assert cr["checks"]["verdict"] == "fail" and cr["status"] == "pass", cr

# another check failing does not count as catching the fin (RENDER-20)
analyse, Y.C.analyse = Y.C.analyse, lambda *a, **k: ({"verdict": "fail", "checks": {
    "thickness": {"verdict": "pass"}, "weight": {"verdict": "fail"}}}, None)
try:
    assert Y.check_castability(c, b)["failed"] == ["missed_defect"]
finally:
    Y.C.analyse = analyse
assert set(Y.DEFECT_CHECK) == {d for d in defects if d}, "every planted defect names the check that must catch it"

# 5b. a case whose process dies is reported at once, not after the timeout (RENDER-19)
run_case, Y.run_case = Y.run_case, lambda *a: __import__("os")._exit(7)
t0 = time.time()
try:
    out, _ = Y._isolated(c, meta, None, None, None)
finally:
    Y.run_case = run_case
assert time.time() - t0 < 20 and out["seconds"] < 20 and "exit code 7" in out["stages"]["build"]["checks"]["error"], out

# 6. understanding scorer (recorded readings vs ground truth)
truth = {"piece": {"category": "ring", "type": "ring.halo"}, "openwork": False,
         "stones": [{"setting": "prong", "count": 1, "size_mm_est": 6.0, "size_rel": 0.35},
                    {"setting": "prong", "count": 18, "size_mm_est": 1.1, "size_rel": 0.06}]}
good = json.loads(json.dumps(truth))
good["stones"][1]["count"] = 17  # within ±10 %
assert Y.score_reading(good, truth)["status"] == "pass"
bad = json.loads(json.dumps(truth))
bad["stones"][1]["setting"] = "pave"
assert Y.score_reading(bad, truth)["failed"] == ["setting_ok"]
bad["stones"][1]["count"] = 10
assert "stone_count_ok" in Y.score_reading(bad, truth)["failed"]

# 7. report: per-block aggregation and the coverage map, written to a scratch root
fake = []
for i, st in enumerate(("pass", "pass", "fail")):
    fake.append({"id": f"X{i}", "blocks": ["piece.ring", "shank.classic", "head.halo"], "seconds": 1,
                 "stages": {s: {"status": st if s == "build" else "pass", "failed": ["gems_seated_ok"]}
                            for s in Y.STAGES},
                 "block_status": {k: {s: (st if s == "build" else "pass") for s in Y.STAGES}
                                  for k in ("piece.ring", "shank.classic", "head.halo")}})
with tempfile.TemporaryDirectory() as tmp:
    f = Path(tmp) / "r.jsonl"
    f.write_text("\n".join(json.dumps(x) for x in fake))
    summ, failing = Y.report([str(f)], None, out_root=Path(tmp))
    assert summ["head.halo"]["stages"]["build"]["state"] == "partial" and summ["head.halo"]["stages"]["build"]["n"] == 3
    assert summ["head.tension"]["stages"]["build"]["state"] == "not_covered"
    assert "head.halo" in failing and "lattice.grid" in failing  # failing, and missing builders
    cov = (Path(tmp) / "analysis" / "COVERAGE.md").read_text()
    assert "`head.halo`" in cov and "`pave.freeform`" in cov
    assert (Path(tmp) / "analysis" / "SYNTH_RESULTS.md").exists()

# 8. the benchmark policy: 40-50 fixed designs, every block covered at least 3 times
bench = yaml.safe_load((ROOT / "analysis" / "benchmark" / "benchmark.yaml").read_text())
ids = [d["id"] for d in bench["designs"]]
assert 40 <= len(ids) <= 50 and len(set(ids)) == len(ids), len(ids)
cov = collections.Counter(b for d in bench["designs"] for b in d["blocks"])
assert set(cov) <= set(blocks), set(cov) - set(blocks)
thin = {b: cov[b] for b in blocks if cov[b] < 3}
assert not thin, f"benchmark covers these blocks < 3 times: {thin}"
assert all(d["truth"] in ("designer_stl", "judge_only") for d in bench["designs"])
new = sum(d["status"] == "to_generate" for d in bench["designs"])
policy = (ROOT / "analysis" / "BENCHMARK_POLICY.md").read_text()
assert f"{new * bench['credits_per_design']:,} credits" in policy, "budget in the policy matches benchmark.yaml"
print(f"benchmark: {len(ids)} designs, min block coverage {min(cov[b] for b in blocks)}, "
      f"{new} to generate = {new * bench['credits_per_design']} credits")
print("test_synth OK")
