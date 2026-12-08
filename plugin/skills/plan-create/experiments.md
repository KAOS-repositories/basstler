# Experiments and verdicts

`experiment: true` marks a plan or an item of `plan.yaml` as testing an idea; `verdict: true`
marks the item that decides on it. See [`plan-schema.md`](./plan-schema.md) for the rest of the
schema.

A verdict lists the experiment it decides on in its `depends_on`, like any other dependency:

- the experiment item's id, or `<plan-id>/<item-id>` when it is in another plan;
- `<plan-id>/*` for a whole experiment plan. A verdict on a whole plan lives in another plan:
  an item cannot depend on all of its own plan.

A save refuses a verdict whose `depends_on` names no experiment, and an `experiment` or
`verdict` that is not `true` or `false`.

A `<plan-id>/*` entry is ready once every item that plan holds is: done, merged, or its pull
request out of draft. A plan whose items all landed counts as ready; one that never held an
item does not. Any item may depend on a whole plan this way, a verdict or not; the cycle check
follows the entry through every item of that plan.
