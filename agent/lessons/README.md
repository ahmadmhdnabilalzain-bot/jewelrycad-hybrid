# Lessons

What earlier jobs taught, by element of the design vocabulary. `pool.yaml` is the pool; `engine/bench/lessons.py` reads it.

## At the end of every job, passed or not
Write `lessons.yaml` in the job folder: a list, `[]` if the job taught nothing.

```yaml
- what: what went wrong
  seen: how it was seen
  cause: why
  cure: what cured it
  proof: the measurement that proves it (with a number)
  element: pave.bead_set          # an id of the vocabulary (bench.vocabulary.kinds() or parts())
  piece: CB16                     # the job or piece id, nothing that names a person or an order
  checked_by: engine/x.py::test_name      # only if such a test exists and reproduces it
```

The repository is public: no customer, order, photo name, address, phone or web address. The reader refuses the ones it can
recognise; it cannot recognise a bare name, so read your entry before you collect it.

## A lesson is not a rule
It is **checked** when a test named in `checked_by` exists, or two different pieces showed it. Otherwise it is **seen once**
and is always shown so. Entries with the same element and the same cause (in the same words) are one lesson.

## Collecting

    python tools/lessons.py collect JOBS_DIR            # says what would change
    python tools/lessons.py collect JOBS_DIR --write    # merges into pool.yaml
    python tools/lessons.py propose                     # the skill page or test each checked lesson belongs in
