"""The guard tests of test_fine_detail.py, a file of their own for the CI shards.

    PYTHONPATH=engine python engine/test_fine_detail_guards.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import test_fine_detail as T  # noqa: E402

if __name__ == '__main__':
    P = T.piece()
    T.test_guards(P)
    T.test_a_word_with_no_strokes_keeps_the_input(P)
    T.test_a_refused_layer_keeps_the_input(P)
    print('test_fine_detail_guards: OK')
