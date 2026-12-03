# Scope decision: is this new work, or a change to work already in flight?

Every skill that drafts, starts, resolves or adds work asks this, and all need the same
answer, applied the same way.

## The question

Prefer the change. Work is genuinely new only if it still stands on its own once the
work before it lands. If instead it *modifies* what an unlanded item introduces, it is
that item's work, and stacking it is an artifact of authoring order rather than a real
dependency.

## The mechanical check

Compare the files the work touches against the base it ultimately targets:

```bash
git ls-tree <base-branch> -- <paths the work touches>
```

Empty output means those files do not exist on the base yet, so whichever unlanded item
introduces them is a candidate owner of this work. `${CHECK_SCOPE_OVERLAP_MODULE}` runs
this against every candidate branch at once and reports which paths are missing from the
base and which unlanded branches touch them; prefer it, as skipping this step is how
collisions happen.

## It is a trigger to look, not a verdict

Ask what the work would be if the overlapping edits were removed:

- **Something substantial remains**: the item is real. Carry on, but name the overlapping
  files so the two branches do not build the same thing twice.
- **Nothing remains**: it exists *only* to change what the parent introduces. Fold it.

## Compare by purpose, not only by path

Two items that built the same thing under different names share no path. Read what the
candidate branches changed (`${CHECK_SCOPE_OVERLAP_MODULE}` reports each one's changed
files) and compare intent. Decide which copy survives *before* either lands; afterwards
it is a merge conflict instead of a choice.

## Split on what the work is

Prefer one item with a coherent story over two that only make sense read in order, and
split on *what the work is*, not on when it was thought of.
