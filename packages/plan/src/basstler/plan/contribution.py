"""
What basstler-plan adds to the default playbook.
"""

from __future__ import annotations

from dataclasses import dataclass

from basstler.class_property import classproperty
from basstler.plan.handover_command import plan_handover_app
from basstler.plan.kickoff_review import KickoffReviewStep
from basstler.plan.model_scale import ModelScale
from basstler.plan.model_scale_command import model_scale_app
from basstler.plan.repository_rules_command import repository_rules_app
from basstler.plan.tracking_issue_command import plan_tracking_issue_app
from basstler.plan.work_classification import NewItemRequirement
from basstler.playbook.command_group import CommandGroup
from basstler.playbook.component import PlaybookComponent
from basstler.playbook.contribution import PackageContribution
from basstler.playbook.feature_hint import FeatureHint
from basstler.playbook.skill import ProcedureStep, Skill, SkillPart
from basstler.session_tool import BuiltInTool, CloudSessionTool, GitHubTool, SessionTool

# %% skills


@dataclass(frozen=True)
class AddPlanItemSkill(Skill):
    """
    The ``/add-plan-item`` skill.
    """

    @classproperty
    def description(cls) -> str:
        return (
            "Decide where new work belongs - folded into an unlanded item, a new "
            "item, a new plan, or untracked - and propose it via plan mode "
            'without writing code. Invoke as "/add-plan-item {description of the '
            'work}". Use when asked where new work goes, to add a plan item, or '
            "whether it should be its own PR."
        )

    @classproperty
    def added_tools(cls) -> tuple[SessionTool, ...]:
        return (
            BuiltInTool.RUN_SHELL_COMMAND,
            BuiltInTool.READ_FILE,
            BuiltInTool.SEARCH_FILE_CONTENTS,
            BuiltInTool.FIND_FILES,
            BuiltInTool.ASK_USER,
            BuiltInTool.RUN_SKILL,
            BuiltInTool.ENTER_PLAN_MODE,
            BuiltInTool.EXIT_PLAN_MODE,
            GitHubTool.LIST_PULL_REQUESTS,
            GitHubTool.READ_PULL_REQUEST,
            GitHubTool.READ_REPOSITORY_FILE,
            GitHubTool.READ_ISSUE,
            CloudSessionTool.SUBSCRIBE_PULL_REQUEST_ACTIVITY,
        )


@dataclass(frozen=True)
class PlanCreateSkill(Skill):
    """
    The ``/plan-create`` skill.
    """

    @classproperty
    def description(cls) -> str:
        return (
            "Create a multi-PR plan on the personal-notes branch, or migrate a "
            "roadmap doc into one, which publishes its page on the plan site. "
            'Invoke as "/plan-create {plan-id}". Use when asked to start tracking'
            " work as a plan."
        )

    @classproperty
    def added_tools(cls) -> tuple[SessionTool, ...]:
        return (
            BuiltInTool.RUN_SHELL_COMMAND,
            BuiltInTool.READ_FILE,
            BuiltInTool.WRITE_FILE,
            BuiltInTool.SEARCH_FILE_CONTENTS,
            BuiltInTool.FIND_FILES,
            BuiltInTool.ASK_USER,
            BuiltInTool.RUN_SKILL,
            GitHubTool.LIST_PULL_REQUESTS,
            GitHubTool.READ_PULL_REQUEST,
            GitHubTool.WRITE_ISSUE,
            GitHubTool.CREATE_PULL_REQUEST,
            CloudSessionTool.SUBSCRIBE_PULL_REQUEST_ACTIVITY,
        )


@dataclass(frozen=True)
class PlanItemKickoffSkill(Skill):
    """
    The ``/plan-item-kickoff`` skill.
    """

    @classproperty
    def description(cls) -> str:
        return (
            "Start one tracked plan item: gather its context, open its branch and"
            " draft PR, record it, then plan or implement per the execution mode."
            ' Invoke as "/plan-item-kickoff {plan-id} {item-id}". Use from a plan'
            ' page\'s "Start now" link or when asked to start or kick off an item.'
        )

    @classproperty
    def added_tools(cls) -> tuple[SessionTool, ...]:
        return (
            BuiltInTool.RUN_SHELL_COMMAND,
            BuiltInTool.READ_FILE,
            BuiltInTool.SEARCH_FILE_CONTENTS,
            BuiltInTool.FIND_FILES,
            BuiltInTool.EDIT_FILE,
            BuiltInTool.WRITE_FILE,
            BuiltInTool.ASK_USER,
            BuiltInTool.RUN_SKILL,
            BuiltInTool.ENTER_PLAN_MODE,
            BuiltInTool.EXIT_PLAN_MODE,
            GitHubTool.LIST_PULL_REQUESTS,
            GitHubTool.READ_PULL_REQUEST,
            GitHubTool.READ_REPOSITORY_FILE,
            GitHubTool.CREATE_PULL_REQUEST,
            GitHubTool.UPDATE_PULL_REQUEST,
            CloudSessionTool.SUBSCRIBE_PULL_REQUEST_ACTIVITY,
            GitHubTool.READ_ISSUE,
        )


@dataclass(frozen=True)
class PlanItemModeSkill(Skill):
    """
    The ``/plan-item-mode`` skill.
    """

    @classproperty
    def description(cls) -> str:
        return (
            "Pin whether kickoff and resolve implement directly (auto), present a"
            " plan first (plan), or ask each time (ask). Invoke as "
            '"/plan-item-mode {auto|plan|ask} [kickoff|resolve|both]". Use when '
            "the user states a standing preference about being asked."
        )

    @classproperty
    def added_tools(cls) -> tuple[SessionTool, ...]:
        return (
            BuiltInTool.RUN_SHELL_COMMAND,
            BuiltInTool.READ_FILE,
        )


@dataclass(frozen=True)
class PullRequestResolveSkill(Skill):
    """
    The ``/pull-request-resolve`` skill.
    """

    @classproperty
    def description(cls) -> str:
        return (
            "Resolve what stalls a pull request - conflicts, CI, review threads, "
            "upstream reviews - on its existing branch, per the execution mode. "
            'Invoke as "/pull-request-resolve {pull-request-number}". Use when asked '
            "to resolve, unblock or resume a pull request no plan tracks."
        )

    @classproperty
    def added_tools(cls) -> tuple[SessionTool, ...]:
        return (
            BuiltInTool.RUN_SHELL_COMMAND,
            BuiltInTool.READ_FILE,
            BuiltInTool.SEARCH_FILE_CONTENTS,
            BuiltInTool.FIND_FILES,
            BuiltInTool.EDIT_FILE,
            BuiltInTool.WRITE_FILE,
            BuiltInTool.ASK_USER,
            BuiltInTool.RUN_SKILL,
            BuiltInTool.ENTER_PLAN_MODE,
            BuiltInTool.EXIT_PLAN_MODE,
            GitHubTool.LIST_PULL_REQUESTS,
            GitHubTool.READ_PULL_REQUEST,
            GitHubTool.READ_REPOSITORY_FILE,
            GitHubTool.UPDATE_PULL_REQUEST,
            CloudSessionTool.SUBSCRIBE_PULL_REQUEST_ACTIVITY,
        )

    @classproperty
    def steps(cls) -> tuple[ProcedureStep, ...]:
        return (
            ProcedureStep.GATHERING,
            ProcedureStep.MODE,
            ProcedureStep.PLANNING,
            ProcedureStep.CARRYING_OUT,
        )


@dataclass(frozen=True)
class PlanItemGatheringPart(SkillPart):
    """
    Reading a plan item's brief and its plan's tracking issue.
    """

    @classproperty
    def required_tools(cls) -> tuple[SessionTool, ...]:
        return (GitHubTool.READ_ISSUE,)

    @classproperty
    def extended_steps(cls) -> tuple[ProcedureStep, ...]:
        return (ProcedureStep.GATHERING,)


@dataclass(frozen=True)
class PlanItemRecordPart(SkillPart):
    """
    Keeping a plan item's entry in its plan to what is true now.
    """

    @classproperty
    def required_tools(cls) -> tuple[SessionTool, ...]:
        return ()

    @classproperty
    def extended_steps(cls) -> tuple[ProcedureStep, ...]:
        return (ProcedureStep.PLANNING, ProcedureStep.CARRYING_OUT)


@dataclass(frozen=True)
class PlanItemResolveSkill(
    PullRequestResolveSkill, PlanItemGatheringPart, PlanItemRecordPart
):
    """
    The ``/plan-item-resolve`` skill, which resolves a pull request with its plan item's
    context.
    """

    @classproperty
    def description(cls) -> str:
        return (
            "Resolve what stalls an underway plan item - conflicts, CI, review "
            "threads, tracking-issue discussion - on its existing branch, per the"
            ' execution mode. Invoke as "/plan-item-resolve {plan-id} {item-id}" '
            'or "/plan-item-resolve {pull-request-number}". Use from a plan '
            "page's Resolve/Resume/Reconsider link or when asked to resolve, "
            "unblock or resume an item."
        )

    @classproperty
    def added_tools(cls) -> tuple[SessionTool, ...]:
        return ()


@dataclass(frozen=True)
class PlanRecommendModelsSkill(Skill):
    """
    The ``/plan-recommend-models`` skill.
    """

    @classproperty
    def description(cls) -> str:
        return (
            "Judge and set the difficulty of plan items, which decides the model "
            'and effort each is recommended on. Invoke as "/plan-recommend-models '
            '{plan-id} [{item-id}...]". Use when session start lists items '
            "without a recommended model, and from plan-create and add-plan-item "
            "when they add items."
        )

    @classproperty
    def added_tools(cls) -> tuple[SessionTool, ...]:
        return (
            BuiltInTool.RUN_SHELL_COMMAND,
            BuiltInTool.READ_FILE,
        )


# %% contribution


class PlanContribution(PackageContribution):
    """
    The plan commands, the skills that create and work plans, the turn-end step that
    ends a kickoff with its code review, and the keys a new item must set.
    """

    @classproperty
    def playbook_components(cls) -> tuple[PlaybookComponent, ...]:
        return (
            CommandGroup(plan_handover_app),
            CommandGroup(repository_rules_app),
            CommandGroup(plan_tracking_issue_app),
            CommandGroup(model_scale_app),
            FeatureHint(
                "model-scale",
                "On a Claude Max subscription? Run `basstler model-scale set "
                f"{ModelScale.MAX}` to have your plan items recommended on Opus and "
                "Fable.",
            ),
            AddPlanItemSkill(),
            PlanCreateSkill(),
            PlanItemKickoffSkill(),
            PlanItemModeSkill(),
            PullRequestResolveSkill(),
            PlanItemResolveSkill(),
            PlanRecommendModelsSkill(),
            KickoffReviewStep(),
            *NewItemRequirement.defaults,
        )
