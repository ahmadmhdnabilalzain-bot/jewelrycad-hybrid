"""One likeness verdict for a customer's job (RJ-03): verify reads the delivered renders with agent/JUDGE.md's card.
Recorded answers only.  python engine/test_card_design_match.py"""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

import card_judge
import verify as V
from jeweller import model
from test_jeweller import Recorded, text
from test_verify import make_job


def answer(grade: str, who: str):
    worst = 'nothing' if grade == 'SAME' else 'the stone'
    elements = [{'grade': grade if i == 0 else 'SAME', 'main': True, 'element': f'e{i}', 'photo': 'p', 'build': who}
                for i in range(6)]
    return text(json.dumps({'worst': worst, 'workmanship': 'nothing', 'elements': elements}))


def check(*answers):
    client = Recorded(list(answers))
    with tempfile.TemporaryDirectory() as d:
        job = make_job(Path(d) / 'job')
        v = V.verify(job, checks=('design_match',), vision=card_judge.CardJudge(model.Model(client, 'recorded')))
        return v, client.requests


def test_two_readers_of_the_card_pass_the_delivered_pictures():
    v, asked = check(answer('SAME', 'a'), answer('SAME', 'b'))
    assert v.passed and v.get('design_match').data['yes'] == 2, V.summary(v)
    sent = json.dumps(asked[0])
    assert 'You are the head of a jewelry workshop' in sent and 'largest size a reader sees' in sent


def test_a_named_fault_fails_the_job():
    v, _ = check(answer('MISSING', 'a'), answer('WRONG', 'b'))
    assert v.failing == ['design_match'] and 'e0' in v.get('design_match').reason, V.summary(v)


def test_a_reader_that_refuses_stops_delivery():
    v, _ = check({**text(''), 'stop_reason': 'refusal'})
    assert v.failing == ['design_match'] and 'could not verify' in v.get('design_match').reason, V.summary(v)


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
