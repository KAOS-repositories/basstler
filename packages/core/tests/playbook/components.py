"""
Components and contributions the playbook tests build playbooks from.
"""

from __future__ import annotations

from dataclasses import dataclass

from basstler.class_property import classproperty
from basstler.playbook.component import PlaybookComponent
from basstler.playbook.contribution import PackageContribution
from basstler.playbook.setup_steps import RepositoryCheckout, SetupStep, SetupSteps
from basstler.playbook.skill import ProcedureStep, Skill, SkillPart
from basstler.session_tool import BuiltInTool, SessionTool

# %% components of two kinds


@dataclass(frozen=True)
class LabelledComponent(PlaybookComponent):
    """
    A component of one kind, told apart by its label.
    """

    label: str
    """
    What tells it apart from another of its kind.
    """


@dataclass(frozen=True)
class OtherKindComponent(PlaybookComponent):
    """
    A component of a second kind.
    """

    label: str
    """
    What tells it apart from another of its kind.
    """


# %% contributions


class EarlierContribution(PackageContribution):
    """
    A contribution registered under the entry point name sorting first.
    """

    @classproperty
    def playbook_components(cls) -> tuple[PlaybookComponent, ...]:
        return (LabelledComponent("earlier"), OtherKindComponent("earlier"))


class LaterContribution(PackageContribution):
    """
    A contribution registered under the entry point name sorting last.
    """

    @classproperty
    def playbook_components(cls) -> tuple[PlaybookComponent, ...]:
        return (LabelledComponent("later"),)


# %% setup steps


@dataclass(frozen=True)
class TitledStep(SetupStep):
    """
    A setup step whose title is given.
    """

    step_title: str
    """
    What the step changes.
    """

    @property
    def title(self) -> str:
        return self.step_title

    @property
    def reason(self) -> str:
        return "It is needed."

    def instructions(self) -> list[str]:
        return ["Do it."]


@dataclass(frozen=True)
class StepsNamingTheCheckout(SetupSteps):
    """
    Setup steps titled after the repository checkout they are worked out for.
    """

    prefix: str
    """
    What every step's title starts with.
    """

    def steps_for_repository_checkout(
        self, repository_checkout: RepositoryCheckout
    ) -> tuple[SetupStep, ...]:
        return (TitledStep(f"{self.prefix} {repository_checkout.working_tree.name}"),)


# %% skills


@dataclass(frozen=True)
class DeclaredSkill(Skill):
    """
    The skill the dataset plugin ships a body for.
    """

    @classproperty
    def description(cls) -> str:
        return "Use when a test needs a skill the plugin ships."

    @classproperty
    def added_tools(cls) -> tuple[SessionTool, ...]:
        return (BuiltInTool.RUN_SHELL_COMMAND, BuiltInTool.READ_FILE)


@dataclass(frozen=True)
class UnshippedSkill(Skill):
    """
    A skill the dataset plugin ships no instructions for.
    """

    @classproperty
    def description(cls) -> str:
        return "Use when a test needs a skill the plugin lacks."

    @classproperty
    def added_tools(cls) -> tuple[SessionTool, ...]:
        return ()


@dataclass(frozen=True)
class CheckCIStatusSkill(Skill):
    """
    A skill whose class name holds an acronym.
    """

    @classproperty
    def description(cls) -> str:
        return "Use when a test needs a name with an acronym in it."

    @classproperty
    def added_tools(cls) -> tuple[SessionTool, ...]:
        return ()


# %% skills extending one another


@dataclass(frozen=True)
class ProcedureSkill(Skill):
    """
    A skill whose body is divided into numbered steps, which other skills extend.
    """

    @classproperty
    def description(cls) -> str:
        return "Use when a test needs a skill other skills extend."

    @classproperty
    def added_tools(cls) -> tuple[SessionTool, ...]:
        return (BuiltInTool.RUN_SHELL_COMMAND, BuiltInTool.READ_FILE)

    @classproperty
    def steps(cls) -> tuple[ProcedureStep, ...]:
        return (ProcedureStep.GATHERING, ProcedureStep.CARRYING_OUT)


@dataclass(frozen=True)
class RepeatedStepProcedureSkill(Skill):
    """
    A skill declaring carrying the work out as two of its steps.
    """

    @classproperty
    def description(cls) -> str:
        return "Use when a test needs a skill declaring one step twice."

    @classproperty
    def added_tools(cls) -> tuple[SessionTool, ...]:
        return ()

    @classproperty
    def steps(cls) -> tuple[ProcedureStep, ...]:
        return (
            ProcedureStep.GATHERING,
            ProcedureStep.CARRYING_OUT,
            ProcedureStep.CARRYING_OUT,
        )


@dataclass(frozen=True)
class MiscountedProcedureSkill(Skill):
    """
    A skill declaring more steps than its body is divided into.
    """

    @classproperty
    def description(cls) -> str:
        return "Use when a test needs a skill miscounting its steps."

    @classproperty
    def added_tools(cls) -> tuple[SessionTool, ...]:
        return ()

    @classproperty
    def steps(cls) -> tuple[ProcedureStep, ...]:
        return (
            ProcedureStep.GATHERING,
            ProcedureStep.PLANNING,
            ProcedureStep.CARRYING_OUT,
        )


@dataclass(frozen=True)
class ExtensionSkill(ProcedureSkill):
    """
    A skill adding to the first step of :class:`ProcedureSkill`.
    """

    @classproperty
    def description(cls) -> str:
        return "Use when a test needs a skill extending another."

    @classproperty
    def added_tools(cls) -> tuple[SessionTool, ...]:
        return (BuiltInTool.EDIT_FILE,)


@dataclass(frozen=True)
class MisplacedExtensionSkill(ProcedureSkill):
    """
    A skill adding to a step :class:`ProcedureSkill` does not have.
    """

    @classproperty
    def description(cls) -> str:
        return "Use when a test needs an extension naming a step its base lacks."


@dataclass(frozen=True)
class ReplacingExtensionSkill(ProcedureSkill):
    """
    A skill with a section replacing a step of :class:`ProcedureSkill` instead of adding
    to it.
    """

    @classproperty
    def description(cls) -> str:
        return "Use when a test needs an extension replacing a step of its base."


@dataclass(frozen=True)
class ExtensionOfExtensionSkill(ExtensionSkill):
    """
    A skill extending :class:`ExtensionSkill`, itself an extension.
    """

    @classproperty
    def description(cls) -> str:
        return "Use when a test needs an extension of an extension."


# %% parts skills mix in


@dataclass(frozen=True)
class ReviewPart(SkillPart):
    """
    A part adding a review to the step that carries the work out.
    """

    @classproperty
    def required_tools(cls) -> tuple[SessionTool, ...]:
        return (BuiltInTool.WRITE_FILE,)

    @classproperty
    def extended_steps(cls) -> tuple[ProcedureStep, ...]:
        return (ProcedureStep.CARRYING_OUT,)


@dataclass(frozen=True)
class PlanningReviewPart(SkillPart):
    """
    A part adding to a step :class:`ProcedureSkill` lacks.
    """

    @classproperty
    def required_tools(cls) -> tuple[SessionTool, ...]:
        return ()

    @classproperty
    def extended_steps(cls) -> tuple[ProcedureStep, ...]:
        return (ProcedureStep.PLANNING,)


@dataclass(frozen=True)
class MissectionedPart(SkillPart):
    """
    A part whose document heads its one section with another step than it adds to.
    """

    @classproperty
    def required_tools(cls) -> tuple[SessionTool, ...]:
        return ()

    @classproperty
    def extended_steps(cls) -> tuple[ProcedureStep, ...]:
        return (ProcedureStep.CARRYING_OUT,)


@dataclass(frozen=True)
class NoStepPart(SkillPart):
    """
    A part adding to no step, so no skill mixing it in links it.
    """

    @classproperty
    def required_tools(cls) -> tuple[SessionTool, ...]:
        return ()

    @classproperty
    def extended_steps(cls) -> tuple[ProcedureStep, ...]:
        return ()


@dataclass(frozen=True)
class ReviewedExtensionSkill(ProcedureSkill, ReviewPart):
    """
    A skill extending :class:`ProcedureSkill` and mixing in :class:`ReviewPart`.
    """

    @classproperty
    def description(cls) -> str:
        return "Use when a test needs an extension mixing in a part."


@dataclass(frozen=True)
class ExtensionOfReviewedExtensionSkill(ReviewedExtensionSkill):
    """
    A skill extending :class:`ReviewedExtensionSkill`, mixing in no part of its own.
    """

    @classproperty
    def description(cls) -> str:
        return "Use when a test needs an extension of a skill mixing in a part."


@dataclass(frozen=True)
class FaultyPartsExtensionSkill(ProcedureSkill, PlanningReviewPart, MissectionedPart):
    """
    A skill mixing in a part at a step its root lacks and a part whose document is
    divided wrongly.
    """

    @classproperty
    def description(cls) -> str:
        return "Use when a test needs an extension mixing in faulty parts."


@dataclass(frozen=True)
class NoStepExtensionSkill(ProcedureSkill, NoStepPart):
    """
    A skill mixing in :class:`NoStepPart`.
    """

    @classproperty
    def description(cls) -> str:
        return "Use when a test needs an extension mixing in a part adding to no step."
