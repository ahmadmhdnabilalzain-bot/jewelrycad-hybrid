"""Run: python engine/test_job_cost.py (offline; no model is called). What a job cost, and the estimate of the next."""
import json
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

from PIL import Image

import estimate as E
import job_cost as J
import render_judge as RJ
from jeweller.model import Meter


class Model:
    """Stands where the model stands: every call is 1000 input and 100 output tokens at the usual price."""
    def __init__(self):
        self.meter = Meter((4, 20, .2))

    def say(self, messages, system, tools=(), schema=None, max_tokens=0):
        self.meter.add({'input_tokens': 1000, 'output_tokens': 100})
        return {}


def test_each_call_is_booked_to_who_asked(job: Path):
    model = Model()
    say = J.metered(model, model.say, job)
    say([], 'system', [{'name': 'write'}])
    say([], 'system', [{'name': 'write'}])
    say([], 'card', schema={}, max_tokens=1)
    say([], 'card', max_tokens=1)
    cost = json.loads((job / 'cost.json').read_text())
    assert {k: v['calls'] for k, v in cost['model'].items()} == {'designer': 2, 'judge': 1, 'coarse_look': 1}, cost
    assert cost['model']['designer']['dollars'] == 0.012 and cost['model']['judge']['tokens']['input'] == 1000, cost
    print('ok test_each_call_is_booked_to_who_asked')


def test_a_run_that_breaks_still_says_what_it_cost(job: Path):
    model = Model()
    (job / 'result.json').write_text(json.dumps({'status': 'not_finished', 'dollars': 25.3, 'minutes': 12,
                                                 'limits': {'dollars': 25}}))
    try:
        with J.counted(job) as cost:
            J.metered(model, model.say, job)([], 'system', [1])
            client = SimpleNamespace(messages=SimpleNamespace(create=lambda **k: SimpleNamespace(
                stop_reason='end_turn', usage=SimpleNamespace(model_dump=lambda: {'input_tokens': 500_000}),
                content=[SimpleNamespace(type='text', text=json.dumps({
                    k: 'ok' if k in ('verdict', 'reasons') else 4
                    for k in RJ.RENDER_RUBRIC_JSON_SCHEMA['properties']}))])))
            try:
                RJ.AnthropicRenderProvider(client=client).judge_render(Image.new('RGB', (8, 8)), 'yellow', False)
            except RJ.model_answer.NoAnswer:
                pass                                                # the made-up verdict is not the point: it was paid
            time.sleep(0.6)
            raise RuntimeError('the machine broke')
    except RuntimeError:
        pass
    cost = json.loads((job / 'cost.json').read_text())
    # an unreadable answer is asked for once more (model_answer.ask): both calls are paid and both are booked
    assert cost['picture_model'] == {'calls': 2, 'dollars': 4.0}, cost
    assert cost['machine_minutes'] > 0 and cost['sketch_3d'] == {'count': 0, 'dollars': 0.0}, cost
    assert cost['dollar_limit'] == {'dollars': 25, 'reached': True}, cost
    assert cost['outcome'] == 'not_finished' and cost['design_minutes'] == 12, cost
    assert cost['total_dollars'] == round(4.0 + cost['model']['designer']['dollars'], 4), cost
    print('ok test_a_run_that_breaks_still_says_what_it_cost')


def test_no_estimate_without_enough_measured_runs():
    piece = {'kind': 'ring.band', 'stones': 10, 'sculpted': False, 'castings': 1, 'size_mm': 21.0}
    run = lambda minutes, **other: {'outcome': 'delivered', 'design_minutes': minutes, 'piece': piece | other}
    few = [run(20)] * (E.MIN_RUNS - 1) + [run(99, sculpted=True), {**run(5), 'outcome': 'not_finished'}]
    assert E.estimate(piece, few) == {'minutes': None, 'note': 'not enough runs yet'}
    enough = few + [run(40)] + [run(170, stones=300)] * 3
    got = E.estimate(piece, enough)
    assert got == {'minutes': 20, 'runs': E.MIN_RUNS + 3}, got        # the nearest five; the 300-stone ones are far
    print('ok test_no_estimate_without_enough_measured_runs')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as d:
        test_each_call_is_booked_to_who_asked(Path(d))
    with tempfile.TemporaryDirectory() as d:
        test_a_run_that_breaks_still_says_what_it_cost(Path(d))
    test_no_estimate_without_enough_measured_runs()
