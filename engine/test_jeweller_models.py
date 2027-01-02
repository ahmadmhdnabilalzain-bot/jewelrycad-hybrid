"""AG-13: after a refusal the fallback model answers; the job's records name it, not only the model that was asked.
Real loop and judge, a fake client, no network. Run from engine/:  uv run python test_jeweller_models.py"""
import json
import tempfile

from test_jeweller import SIZES, call, job, text


def test_the_records_name_the_model_that_really_answered():
    def reading(model: str, seen: str) -> dict:
        elements = [{'grade': 'SAME', 'main': True, 'element': f'element {i}', 'photo': seen, 'build': seen} for i in range(6)]
        return text(json.dumps({'elements': elements, 'worst': 'nothing', 'workmanship': 'nothing'})) | {'model': model}

    moved = call('hand_over', notes='first')
    moved['content'] = [{'type': 'fallback'}, *moved['content']]
    with tempfile.TemporaryDirectory() as d:
        # two readings, told apart by their words: the same answer twice is one reader
        j, _ = job(d, [moved | {'model': 'fallback-designer'}, reading('fallback-judge', 'a band'),
                       reading('second-judge', 'a plain band')])
        (j.bench / 'build.py').write_text('')                   # the hand-over asks that it is there; check() is stood in

        def checked(out, notes):                                # what the real check leaves behind for an accepted piece
            (out / 'sizes.yaml').write_text(SIZES)
            return {'accepted': True, 'reasons': [], 'files': {}, 'lightweight': {'files': {}},
                    'verdict': j.shop.handover.judge(j.folder / 'photo.png', {}, {})}
        j.shop.handover.check = checked
        out = j.run()
        assert out['status'] == 'delivered', out
        handed = json.loads(next(j.folder.glob('handover/try_1/handover.json')).read_text())
        for record in (json.loads((j.folder / 'result.json').read_text()), handed):
            assert record.get('designed_by') == ['fallback-designer'], record.get('designed_by')
            assert record.get('judged_by') == ['fallback-judge', 'second-judge'], record.get('judged_by')
        assert handed['verdict'].get('models') == ['fallback-judge', 'second-judge'], handed['verdict']


if __name__ == '__main__':
    test_the_records_name_the_model_that_really_answered()
    print('ok')
