# Recommender: what to work on next

The recommender decides what to implement and in which order, across every plan of every
repository a plan hub lists. It is a personal feature of the plan site: each person ranks
by a policy they keep themselves. It is not part of a project's playbook, which configures
a repository's hooks, skills and tools for everyone who works on it.

## How it is built

| Part | Where | What it does |
|---|---|---|
| The engine | `basstler-recommender` (`basstler.recommender`) | The policy model, the task sources and the ranking. It reads plans through basstler-plan and pull requests through basstler-github, and knows nothing of the site or of a playbook. |
| The site | `basstler-hub` (`basstler.plan_site`) | Reads the policy from the registry's notes, runs the ranking in the site build, publishes its result and mounts the `basstler recommender` commands. |

The engine installs with basstler and does nothing until a policy file exists. With one,
every build of the plan site ranks what to work on next.

## The ranking

The site build ranks what you can act on now, across every repository the hub lists. Each
thing to do is a task, drawn by a task source:

| Task source | What it draws |
|---|---|
| `pull-request-stage` | A plan item's open pull request that needs you: to resolve its conflicts, fix its failing checks, answer its unresolved review threads, or review it yourself and mark it ready. A pull request is at the first of these that applies, and that stage is the task. |
| `startable-item` | A plan item that is not started, has no open pull request, and whose dependencies are all ready to build on. |
| `external-issue` | An open issue someone else opened that nobody is assigned to. It ranks as a `bug`. |

Work that waits on someone else is listed and never ranked: a pull request out of draft
with nothing for you to fix, which waits for its checks or for a review, and an issue
someone is assigned to. A deferred item is neither.

Tasks are ordered by four rules, each deciding only what the one before leaves equal:

1. The policy's `kind_order`. A task whose item names no kind comes after every kind.
2. Moving an open pull request on comes before starting an item or taking an issue.
3. Higher leverage first. A task's leverage is the number of items still to be done that
   wait on its item, directly or through other items, in any plan of the same repository.
   A done or deferred item does not count. Nothing is written in `plan.yaml` for it.
4. The smaller size bucket first. A task that is not sized comes last.

A task's size is the bucket holding the lines its open pull request adds and deletes.
Before there is a pull request, it is the bucket the item's own `size` names in
`plan.yaml`; an item without one is shown as not sized and counts no points.

The day's queue takes, for each entry of `daily_queue.slots` in order, the highest ranked
tasks of that task source, as many as `slot_count`. A task that would take the day past
`maximum_point_budget_for_the_day` is passed over for the next one that fits. A slot
naming a task source the ranking does not have is reported and stays empty.

The build writes the result twice at the site's root, and the hub links the page:

| File | What it holds |
|---|---|
| `recommendations.html` | The day's queue, every ranked task and the waiting work. Each task shows its reasons, in the order of the four rules, a link to its item's card or its issue, and the command that card offers. |
| `recommendations.json` | The same, for the site's pages to read. |

A `focus` or a `size` the policy does not declare is shown under its task as a finding.

## The policy file

Every rule the ranking follows comes from one file, `_priorities.yaml`, in the plans
directory of the notes branch of a person's own registry, next to `_hub.yaml`. The
recommender itself names no repository, plan, topic or focus area.

A policy that breaks a rule is refused with an error naming the rule and how to fix it,
and a key no section reads is refused rather than ignored.

| Key | What it sets |
|---|---|
| `kind_order` | Every item kind (`bug`, `maintenance`, `feature`) once, the one ranked first leading. |
| `daily_queue` | The day's queue: `maximum_point_budget_for_the_day`, and `slots`, each a `task_source_name` and its `slot_count`. |
| `awaiting_review_limit` | No new item starts while more of the owner's own open pull requests wait for review than this. |
| `size_buckets` | The size classes a change falls in, smallest first; see below. |
| `focus_areas` | Optional. The areas of work plans and items serve, each a `name`: why work is done, such as a degree or a product. |
| `weekly_targets` | Optional. A `focus_area_name` and the `least_point_share_of_the_week` its items take. The shares add up to 1 at most. |
| `topics` | Optional. A subject within a focus area, such as a thesis chapter: a `name`, the `focus_area_name` it belongs to, and a `work_matcher` saying what marks work no plan item describes, such as someone else's pull request, as about it: `repositories`, `path_patterns` (globs over changed files), `labels` and `keywords`. |
| `writing_projects` | Optional. A long document: its `repository`, `target_page_count` and `bibliography_files` (BibTeX, relative to the repository's root). |

## Focus areas

A focus area is declared once, under `focus_areas`:

```yaml
focus_areas:
- name: research
- name: tooling
weekly_targets:
- focus_area_name: research
  least_point_share_of_the_week: 0.5
```

A weekly target or a topic naming an area the policy does not declare is refused, so a
misspelt name is never silently left unmet.

A plan names the areas it serves in `plan.yaml`'s `focus`, and an item may name one of its
own. Saving a plan refuses only a `focus` of the wrong shape. When the notes branch it
saves to holds the policy, the save also names every `focus` the policy does not declare,
and saves all the same. Across every repository of the hub, the same check is:

```bash
basstler recommender check-focus
```

It names every plan and item, across the hub's repositories, whose `focus` is an area the
policy does not declare, and exits with a status of its own when there is one.

## Commands

| Command | What it does |
|---|---|
| `basstler recommender show-policy` | Reads the registry's policy, checks it and prints it. |
| `basstler recommender check-focus` | Checks every hub plan's `focus` against the policy's focus areas. |
| `basstler recommender check-plan-focus <plan.yaml> --policy <file>` | Checks one plan's `focus` against a policy file. A plan save runs it. |

The first two take `--registry <owner/repository>`; without it they use the registry the
checkout's notes name.

## Size buckets

Effort is counted in points, never in items. A size bucket is a size class of a change,
like a T-shirt size: a `name`, the `points` a change in it counts for, and
`most_changed_lines`, the most added and deleted lines a change in it has. A change falls
in the first bucket it fits. The last bucket has no `most_changed_lines`, so every change
falls in one, each other bucket ends above the one before it, and each bucket counts more
points than the one before it.

```yaml
size_buckets:
- name: S
  most_changed_lines: 50
  points: 1
- name: M
  most_changed_lines: 200
  points: 2
- name: XL
  points: 8
```

A change of 120 lines is an `M` and counts 2 points toward the day's budget and the
week's targets.
