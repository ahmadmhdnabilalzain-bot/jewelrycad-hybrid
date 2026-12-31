"""The pieces of test_flow_steady.py named in its PART_B, a file of their own for the CI shards.

    PYTHONPATH=engine python engine/test_flow_steady_b.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import test_flow_steady as T  # noqa: E402

if __name__ == '__main__':
    T.main(list(T.PART_B))
