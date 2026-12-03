## Plan
- Resolve the review of PR 369, with the design agreed with the user: extensions only add (`## At step N:`), may chain, inherit tools (`added_tools`); optional parts are `SkillPart` mixins tied to `ProcedureStep` stages.
- Also fold in: a base skill's commands name `${BASSTLER_PLUGIN_ROOT}`, since an extension's session reads the base as a linked document.

## Done
- Redesign implemented and committed (`1d718162`), plugin-root fix (`79b73f7e`), `main` merged at `4e13d311`.
- Plan recorded: item notes, standing rule, new item `skill-description-parts`, #366 comment.
- Progress-note pruning bug split out as PR 375.

## Next
- Push with `maintenance push`, rewrite the PR description, reply to the 9 threads (leave report-or-raise and router open).
- Clear the item's blocker; PR 371 (kickoff-split) must move to `## At step` sections, `added_tools` and parts.
