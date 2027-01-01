"""No karat, size or finger is taken by itself on the way to the caster's file: the order is refused with the question.

    cd engine && PYTHONPATH=$PWD python -P test_no_guessed_order.py
"""
import contextlib
import io
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

import contract as C
import handed_over as H
from jeweller import __main__ as cli


def refused(call, *words: str) -> None:
    try:
        got = call()
    except (H.NotDeliverable, ValueError) as e:
        assert all(w in str(e) for w in words), (words, str(e))
    else:
        raise AssertionError(f'not refused: {got!r}')


def test_an_order_with_no_karat_is_asked_for_it():
    refused(lambda: H.order_of({'piece_type': 'ring'}, {'id_mm': 17.35}), 'karat')
    refused(lambda: C.karat_of({}), 'karat')
    refused(lambda: C.karat_of({'karat': ''}), 'karat')
    refused(lambda: C.karat_of({'karat': '10k'}), '10k')
    assert H.order_of({'karat': '21k'}, None)['karat'] == '21k' and C.karat_of({'karat': '22k'}) == '22k'
    print('ok test_an_order_with_no_karat_is_asked_for_it')


def test_a_piece_that_is_worn_to_size_is_asked_for_it():
    with tempfile.TemporaryDirectory() as d:
        photo = Path(d) / 'photo.png'
        Image.new('RGBA', (64, 64), (200, 170, 90, 255)).save(photo)
        for piece, word in (('ring', 'ring size'), ('bangle', 'length'), ('necklace', 'length')):
            order = {'piece_type': piece, 'karat': '18k', 'size': {'kind': 'none'}}
            refused(lambda: C.lay_job(Path(d) / piece, order, photo, Path(d) / 'none'), word)
            assert not (Path(d) / piece / 'order.json').exists()
        C.lay_job(Path(d) / 'pendant', {'piece_type': 'pendant', 'karat': '18k', 'size': {'kind': 'none'}}, photo,
                  Path(d) / 'none')
        assert (Path(d) / 'pendant/order.json').is_file()
    print('ok test_a_piece_that_is_worn_to_size_is_asked_for_it')


def test_the_command_lines_ask_for_the_karat():
    import argparse
    ap = argparse.ArgumentParser()
    cli.order_arguments(ap)
    said = io.StringIO()
    with contextlib.redirect_stderr(said):
        try:
            got = cli.order_of(ap.parse_args(['--kind', 'ring', '--diameter', '17.35']))
        except SystemExit as e:
            assert '--karat' in said.getvalue() + str(e), (said.getvalue(), e)
        else:
            raise AssertionError(f'not refused: {got}')
    for script in ('job.py', 'retry.py'):
        run = subprocess.run([sys.executable, '-P', script, 'no_such_photo.png', '--us', '7'], capture_output=True,
                             text=True, timeout=300)
        assert run.returncode == 2 and '--karat' in run.stderr.splitlines()[-1], (script, run.stderr[-600:])
    print('ok test_the_command_lines_ask_for_the_karat')


if __name__ == '__main__':
    failed = 0
    for test in (test_an_order_with_no_karat_is_asked_for_it, test_a_piece_that_is_worn_to_size_is_asked_for_it,
                 test_the_command_lines_ask_for_the_karat):
        try:
            test()
        except Exception as e:      # noqa: BLE001 - every failure is printed before the file exits non-zero
            failed += 1
            print(f'FAIL {test.__name__}: {type(e).__name__}: {str(e)[:300]}')
    sys.exit(1 if failed else 0)
