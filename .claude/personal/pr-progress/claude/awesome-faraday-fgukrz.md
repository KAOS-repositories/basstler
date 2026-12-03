## Plan
- Resolve the review of PR 369, with the design agreed with the user: extensions only add (`## At step N:`), may chain, inherit tools (`added_tools`); optional parts are `SkillPart` mixins tied to `ProcedureStep` stages.
- plan-item-resolve = pull-request-resolve + `PlanItemGatheringPart` + `PlanItemRecordPart`; propagate-a-fix removed; gathering reads `CLAUDE.local.md`; build logs as f-strings.

## Done
- Skill inheritance and the resolve split (first push); plan recorded: item notes, standing rule, new item `skill-description-parts`, #366 comment.

## Next
- Tests first, then the core redesign, then the resolve skills, rule + AGENTS.md, checks.
- Push with `maintenance push`, rewrite the PR description, reply to all 9 threads.
