# Skills, their extensions and parts

How a skill, the skills that extend it and the parts they mix in fit together, and where each
piece is written. A skill's class lives in its distribution's `contribution.py`. The generated
lines of its `SKILL.md` come from that class through `basstler skills build`; the rest of the file
is written by hand.

## How they relate

```mermaid
classDiagram
    direction LR
    class Skill
    class SkillPart
    class ProcedureStep {
        <<enumeration>>
        GATHERING
        MODE
        PLANNING
        CARRYING_OUT
    }
    Skill <|-- ProcedureSkill : root skill
    ProcedureSkill <|-- ReviewedExtensionSkill : extends
    SkillPart <|-- ReviewPart
    ReviewPart <|-- ReviewedExtensionSkill : mixed in
    ProcedureSkill ..> ProcedureStep : steps numbers them
    ReviewPart ..> ProcedureStep : extended_steps adds to them
```

| Piece | What it is | Declares | Written in |
| --- | --- | --- | --- |
| Root skill | A concrete `Skill` that extends no other skill | `steps`: the `ProcedureStep` each `## <n>.` heading carries out, in order, each step once | `skills/<name>/SKILL.md` |
| Step | A `ProcedureStep` member: one kind of step a procedure has. It knows no skill and no part, and each root numbers it by its own order | nothing | the heading `## <n>. …` of a root skill |
| Part | A `SkillPart` mixin: instructions only some skills need. It adds to at least one step and brings the tools it needs | `extended_steps`, `required_tools` | `skills/<name>.md`, one `## <step>` section per step, in that order |
| Extension | A subclass of a concrete skill. It only adds to its base, under `## At step <n>:` headings naming steps of its root | `added_tools`, and its parts as further base classes | `skills/<name>/SKILL.md` |
| Part section | A `SkillPartSection`: one section of a part's document, placed at its step's number in a root skill | nothing; the build derives it | the generated `Also follow …` line |

A skill whose root declares no steps can mix in no part: the build refuses a part that adds to a
step the root lacks, and a part that adds to no step.

## Skeleton

The skeleton below is the test dataset's, so the suite checks it:
`packages/core/tests/playbook/components.py` and
`test_support/basstler_testing/dataset/playbook/extending-plugin/skills/`.

### The classes

```python
@dataclass(frozen=True)
class ProcedureSkill(Skill):
    @classproperty
    def description(cls) -> str: ...

    @classproperty
    def added_tools(cls) -> tuple[SessionTool, ...]:
        return (BuiltInTool.RUN_SHELL_COMMAND, BuiltInTool.READ_FILE)

    @classproperty
    def steps(cls) -> tuple[ProcedureStep, ...]:
        return (ProcedureStep.GATHERING, ProcedureStep.CARRYING_OUT)


@dataclass(frozen=True)
class ReviewPart(SkillPart):
    @classproperty
    def required_tools(cls) -> tuple[SessionTool, ...]:
        return (BuiltInTool.WRITE_FILE,)

    @classproperty
    def extended_steps(cls) -> tuple[ProcedureStep, ...]:
        return (ProcedureStep.CARRYING_OUT,)


@dataclass(frozen=True)
class ReviewedExtensionSkill(ProcedureSkill, ReviewPart):
    @classproperty
    def description(cls) -> str: ...
```

### The root skill: `skills/procedure/SKILL.md`

```markdown
---
name: procedure                                    <- generated
description: …                                     <- generated
allowed-tools: Bash, Read                          <- generated
---

# Procedure                                        <- generated

## 1. Gather                                       <- steps[0]: GATHERING

Read what the work needs.

## 2. Change                                       <- steps[1]: CARRYING_OUT

Change what the work asks for.
```

### The part: `skills/review.md`

```markdown
# Review

## Carrying it out                                 <- one section per extended step

Review the change before publishing it.
```

### The extension: `skills/reviewed-extension/SKILL.md`

```markdown
---
name: reviewed-extension                           <- generated
description: …                                     <- generated
allowed-tools: Bash, Read, Write                   <- generated: base's, own, then parts'
---

# Reviewed extension                               <- generated

Extends [`/procedure`](../procedure/SKILL.md): read it in full, then follow it, doing what the sections below add at the steps they name.                                 <- generated

Also follow [`review.md`](../review.md)'s *Carrying it out* section at step 2.    <- generated, one per part section

## At step 1: the request                          <- hand-written, adds to step 1

Read the review request too.
```
