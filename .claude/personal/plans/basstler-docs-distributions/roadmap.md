# basstler docs: distribution pages - standing rules

- One distribution, one page, one pull request: a page never waits for another distribution's.
- A page follows the distribution page template of basstler-docs/documentation-rules, and the facts the code declares come from basstler-docs/distribution-facts, never retyped.
- Each distribution gains a README.md, its PyPI description, which its docs page includes as its opening instead of copying it.
- Write for someone who has never seen basstler: what problem the distribution solves, when you would use it on its own, one picture of how it works, one example that runs.
- An existing docs/ page of the subject is restructured into the new page; the old path is removed and every link to it updated in the same pull request.
- A page describes what is on main, never what an open pull request will add.
- A user-facing page ends with where the developer decides: what the distribution automates, and what it hands back to a person.
- Docs only, so every item is a patch release.
