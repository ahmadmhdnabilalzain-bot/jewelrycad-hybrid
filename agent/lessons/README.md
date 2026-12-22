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
Jobs are customers' jobs, so **nothing from a job reaches a file in git until a person has read it**. No job runs these
commands; a person does.

    python tools/lessons.py collect JOBS_DIR            # only says what would change
    python tools/lessons.py collect JOBS_DIR --write    # writes jobs/lessons_collected.yaml (not in git), never pool.yaml
    python tools/lessons.py merge jobs/lessons_collected.yaml    # after reading it: adds to pool.yaml, prints what it adds
    python tools/lessons.py propose                     # the skill page or test each checked lesson belongs in

`--out FILE` names another file for `collect`; one that git tracks or would take is refused. Before `merge`, read every line
of the file and delete or correct whatever names a person or an order.

A job's files are not trusted: `collect` takes the piece id from the job folder's name (not from `piece` or `pieces`) and
drops `checked_by`, which only a person adds, in the pool. A file that is large, uses YAML aliases or has a field over 300
characters is refused.
