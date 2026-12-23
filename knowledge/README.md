# The pool

What `ask` and `brief` read. A hole in it is written in `open_questions.yaml` (`tools/pool_gaps.py --list`, worst first).
**Closing one:** put the answer in the pool with its source, set its status to `answered by <row>`, write the question as
the agent asked it under `asked`; `tools/test_pool_gaps.py` then proves that `ask` finds that row.
