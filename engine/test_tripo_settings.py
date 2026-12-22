"""Run: uv run python engine/test_tripo_settings.py (which Tripo model a job buys: one place, one price, no refused
option sent). Spends nothing."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'engine'), str(ROOT / 'tools')]
import retry  # noqa: E402
import tripo_generate as G  # noqa: E402
import tripo_settings as T  # noqa: E402
from jeweller import form  # noqa: E402


def refused(call) -> bool:
    try:
        call()
    except ValueError:
        return True
    return False


def test_every_buyer_reads_the_same_model():
    assert form.MODEL == retry.TRIPO_MODEL == T.MODEL
    assert G.CREDITS_PER_RUN == T.credits() and abs(form.DOLLARS - T.credits() * T.DOLLARS_PER_CREDIT) < 1e-9
    for name in ('job.py', 'retry.py', 'jeweller/form.py'):
        assert T.H31 not in (ROOT / 'engine' / name).read_text(encoding='utf-8'), f'{name} names a model itself'


def test_upscale_goes_only_to_a_model_that_takes_it():
    assert G.request_body('t', T.H35, True, {'upscale': True})['upscale'] is True
    assert refused(lambda: G.request_body('t', T.H31, True, {'upscale': True}))
    assert 'upscale' not in G.request_body('t', T.H31, True)


def test_a_model_without_a_price_is_refused():
    assert T.credits(T.H35) == 45 and refused(lambda: T.credits('v9'))


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print(f'ok {name}')
