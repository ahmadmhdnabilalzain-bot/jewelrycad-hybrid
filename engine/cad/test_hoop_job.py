"""uv run python -P engine/cad/test_hoop_job.py: a customer's hoop driven through the job, reading to files, and the
closure check measuring the snap on the way (bench/closures)."""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PIL import Image  # noqa: E402

import contract  # noqa: E402
import job as J  # noqa: E402
from cad import earring_build as EBU  # noqa: E402
from cad import earring_hoop as EH  # noqa: E402
from cad import intent as I  # noqa: E402
from cad.test_earrings import reading  # noqa: E402


def test_a_customers_hoop_is_measured_on_its_way_through_the_job():
    tmp = Path(tempfile.mkdtemp())
    Image.new("RGB", (32, 32), "white").save(tmp / "photo.png")
    spec = reading("earring.hoop")
    real = J.module
    J.module = lambda name: None if name in ("photo_gate", "preprocess", "regression") else real(name)    # a blank photo
    try:
        J.run_job(tmp / "photo.png", None, job_dir=tmp / "j", cad=True, judge=None, render=False, intent=json.loads(I.design_intent(spec, None, karat=18).to_json()),
                  understand_provider=contract.OrderReader(spec.to_dict()))
    finally:
        J.module = real
    rep = json.loads((tmp / "j" / "job_report.json").read_text())
    said = {s["step"]: s for s in rep["steps"]}
    assert "closures" in said, list(said)
    step = said["closures"]
    assert step["status"] == "ok" and step["report"]["measured"] == ["body"], step
    assert any("snaps behind" in line for line in step["report"]["said"]), step
    assert any("do not anneal" in line for line in said["cad_build"]["report"]["notes"]), said["cad_build"]["report"]


def test_a_hoop_whose_post_springs_past_nothing_fails_the_attempt():
    keep = EH.NIB
    try:
        EH.NIB = 0.0
        asm = EBU.build(I.design_intent(reading("earring.hoop"), None, karat=18).to_dict(), None, 18)
    finally:
        EH.NIB = keep
    failing = asm.meta["closures"]["failing"]
    assert failing, asm.meta["closures"]
    steps = J.Steps()
    steps.run("closures", J.step_closures, asm.meta["closures"], required=False, module_name="bench.closures")
    assert steps.records[-1]["status"] == "failed" and "body" in steps.records[-1]["report"], steps.records[-1]
    assert J.attempt_failed(steps.records)


if __name__ == "__main__":
    for test in (test_a_customers_hoop_is_measured_on_its_way_through_the_job,
                 test_a_hoop_whose_post_springs_past_nothing_fails_the_attempt):
        test()
        print("ok", test.__name__)
