"""The tests of test_bench_exam.py named in its PART_B, a file of its own for the CI shards.

    PYTHONPATH=engine python tools/test_bench_exam_b.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import test_bench_exam  # noqa: E402

test_bench_exam.run(part_b=True)
