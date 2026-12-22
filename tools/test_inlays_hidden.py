"""Offline check of tools/inlays_hidden.py's budget guard (no network, no credits).
Run: uv run python tools/test_inlays_hidden.py"""
import json
import tempfile
from pathlib import Path

import inlays_hidden as ih


def write(p: Path, rec):
    p.write_text(json.dumps(rec))


def main():
    # the plan fits the budget and the task cap
    need = sum(ih.ESTIMATE[s] for item in ih.PLAN for s in ih.STEPS[item.split(':')[1]])
    assert need <= ih.BUDGET, need
    assert sum(len(ih.STEPS[i.split(':')[1]]) for i in ih.PLAN) <= ih.MAX_TASKS

    with tempfile.TemporaryDirectory() as d:
        t = Path(d)
        assert ih.spent(t) == 0 and ih.paid_tasks(t) == 0
        assert len(ih.remaining(t)) == 6
        # a finished single task counts its own credits_consumed
        write(t / 'CB04-single.task.json', {'task_id': 'a', 'credits_consumed': 40})
        (t / 'CB04-single.glb').write_bytes(b'glTF')
        # a multiview task paid for step 1 only: step 2 still pending, at its estimate when unfinished
        write(t / 'CB05-multiview.mv.task.json', {'task_id': 'b', 'credits_consumed': 10})
        assert ih.spent(t) == 50 and ih.paid_tasks(t) == 2
        rem = ih.remaining(t)
        assert ('CB05-multiview', 'multiview-to-model') in rem and ('CB05-multiview', 'image-to-multiview') not in rem
        assert not any(h.startswith('CB04') for h, _ in rem)
        write(t / 'CB05-multiview.task.json', {'task_id': 'c'})  # created, still polling: counted at 40
        assert ih.spent(t) == 90
        # a cache hit is free and is not a paid task
        write(t / 'CB06-single.task.json', {'task_id': 'x', 'credits_consumed': 40, 'cache_hit': 'k'})
        assert ih.spent(t) == 90 and ih.paid_tasks(t) == 3
        # a request whose answer was lost may have been charged: it counts at its estimate, until its task is known
        write(t / 'CB09-multiview.mv.started.json', {'route': 'image-to-multiview'})
        assert ih.spent(t) == 100 and ih.paid_tasks(t) == 4
        write(t / 'CB05-multiview.started.json', {'route': 'multiview-to-model'})  # its task file is there: once
        assert ih.spent(t) == 100 and ih.paid_tasks(t) == 4
        (t / 'CB09-multiview.mv.started.json').unlink()
        # the guard stops at the cap
        assert ih.budget_ok(150, 4, 'multiview-to-model')
        assert not ih.budget_ok(170, 4, 'multiview-to-model')
        assert not ih.budget_ok(0, 6, 'image-to-model')
        ledger = {'events': []}
        try:
            ih.guard(t, ledger, 'CB09-multiview', 'image-to-model', lambda: 5.0)  # balance below one step
            raise AssertionError('guard did not stop on a low balance')
        except SystemExit:
            pass
        assert ledger['events'][-1]['stopped']
        ih.guard(t, ledger, 'CB09-multiview', 'image-to-multiview', lambda: 1000.0)
        assert 'stopped' not in ledger['events'][-1]
    print('test_inlays_hidden: ok')


if __name__ == '__main__':
    main()
