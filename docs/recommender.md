# Recommender: the priority policy

`basstler-recommender` ranks what to work on next by one policy file the owner writes:
`.claude/personal/plans/_priorities.yaml` on the personal-notes branch of the hub's
registry, next to `_hub.yaml`. Every rule the ranking follows comes from this file; the
recommender itself names no repository, plan or topic.

The distribution is opt-in. Installing it adds nothing to the default playbook; a
project adds it in its own playbook module, or an owner in their
[personal playbook](personal-playbook.md):

```python
BASSTLER_PLAYBOOK = DefaultPlaybook().with_components(
    *RecommenderContribution.playbook_components
)
```

`basstler recommender show-policy` reads the registry's policy, checks it against the
playbook of the checkout it runs in and prints it.
A policy that breaks a rule is refused with an error naming the rule and how to fix it,
and a key no section reads is refused rather than ignored.

## The sections

| Key | What it sets |
|---|---|
| `kind_order` | Every item kind (`bug`, `maintenance`, `feature`) once, the one ranked first leading. |
| `daily_queue` | The day's queue: `maximum_point_budget_for_the_day`, and `slots`, each a `task_source_name` and its `slot_count`. A task source is named by the playbook that provides it. |
| `awaiting_review_limit` | No new item starts while more of the owner's own open pull requests wait for review than this. |
| `size_buckets` | The size classes a change falls in, smallest first; see below. |
| `weekly_targets` | Optional. A `focus_area_name`, as `plan.yaml`'s `focus` names it, and the `least_point_share_of_the_week` its items take. The checkout's playbook, the project's or the owner's [personal playbook](personal-playbook.md), declares the area as a `FocusArea`, so a misspelt name is refused rather than never met. The shares add up to 1 at most. |
| `topics` | Optional. A subject within a focus area, such as a thesis chapter: a `name`, the `focus_area_name` it belongs to, and a `work_matcher` saying what marks work no plan item describes, such as someone else's pull request, as about it: `repositories`, `path_patterns` (globs over changed files), `labels` and `keywords`. A plan item names its area through its own `focus`. |
| `writing_projects` | Optional. A long document: its `repository`, `target_page_count` and `bibliography_files` (BibTeX, relative to the repository's root). |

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
