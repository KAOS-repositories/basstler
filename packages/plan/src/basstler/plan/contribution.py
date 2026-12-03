"""
What basstler-plan adds to the default playbook.
"""

from __future__ import annotations

from abc import ABC
from dataclasses import dataclass

from basstler.class_property import classproperty
from basstler.plan.handover_command import plan_handover_app
from basstler.plan.kickoff_review import KickoffReviewStep
from basstler.plan.repository_rules_command import repository_rules_app
from basstler.plan.work_classification import NewItemRequirement
from basstler.playbook.command_group import CommandGroup
from basstler.playbook.component import PlaybookComponent
from basstler.playbook.contribution import PackageContribution
from basstler.playbook.skill import Skill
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
    def allowed_tools(cls) -> tuple[SessionTool, ...]:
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
    def allowed_tools(cls) -> tuple[SessionTool, ...]:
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
class PullRequestWorkSkill(Skill, ABC):
    """
    A skill that works on a pull request's branch, with the tools every such skill uses.
    """

    @classproperty
    def allowed_tools(cls) -> tuple[SessionTool, ...]:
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


@dataclass(frozen=True)
class PullRequestKickoffSkill(PullRequestWorkSkill):
    """
    The ``/pull-request-kickoff`` skill.
    """

    @classproperty
    def description(cls) -> str:
        return (
            "Start new work from a description: gather its context, open its branch"
            " and draft PR, then plan or implement per the execution mode. Invoke as"
            ' "/pull-request-kickoff {description}". Use when asked to start work no'
            " plan tracks."
        )

    @classproperty
    def allowed_tools(cls) -> tuple[SessionTool, ...]:
        return (*PullRequestWorkSkill.allowed_tools, GitHubTool.CREATE_PULL_REQUEST)


@dataclass(frozen=True)
class PlanItemKickoffSkill(PullRequestKickoffSkill):
    """
    The ``/plan-item-kickoff`` skill, which starts work with its plan item's context.
    """

    @classproperty
    def description(cls) -> str:
        return (
            "Start one tracked plan item: gather its context, open its branch and"
            " draft PR, record it, then plan or implement per the execution mode."
            ' Invoke as "/plan-item-kickoff {plan-id} {item-id}". Use when /work-on'
            " routes to it or when asked to start or kick off an item."
        )

    @classproperty
    def allowed_tools(cls) -> tuple[SessionTool, ...]:
        return (*PullRequestKickoffSkill.allowed_tools, GitHubTool.READ_ISSUE)


@dataclass(frozen=True)
class IssueKickoffSkill(PullRequestKickoffSkill):
    """
    The ``/issue-kickoff`` skill, which starts work with a GitHub issue as its brief.
    """

    @classproperty
    def description(cls) -> str:
        return (
            "Start work on a GitHub issue: read it as the brief, fold it into a plan"
            " item when one covers it, else assign it, open a draft PR that closes it,"
            ' then plan or implement per the execution mode. Invoke as "/issue-kickoff'
            ' {#number|number|url}". Use when /work-on routes to it.'
        )

    @classproperty
    def allowed_tools(cls) -> tuple[SessionTool, ...]:
        return (*PullRequestKickoffSkill.allowed_tools, GitHubTool.READ_ISSUE)


@dataclass(frozen=True)
class WorkOnSkill(Skill):
    """
    The ``/work-on`` skill, which runs the kickoff or resolve skill its target's state
    calls for.
    """

    @classproperty
    def description(cls) -> str:
        return (
            "Work on a plan item, an issue, a pull request or described work: basstler"
            " decides from the notes and GitHub whether to start or resolve it, then"
            ' runs that skill. Invoke as "/work-on {plan-id} {item-id}", "/work-on'
            ' {#number-or-url}" or "/work-on {description}", optionally followed by'
            ' plan, auto or ask and --worktree, or "/work-on --issues [--author'
            " {login}] [--recent {n}]\". Use from a plan page's buttons or whenever"
            " asked to work on something."
        )

    @classproperty
    def allowed_tools(cls) -> tuple[SessionTool, ...]:
        return (
            BuiltInTool.RUN_SHELL_COMMAND,
            BuiltInTool.READ_FILE,
            BuiltInTool.RUN_SKILL,
            BuiltInTool.ENTER_WORKTREE,
            BuiltInTool.ASK_USER,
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
    def allowed_tools(cls) -> tuple[SessionTool, ...]:
        return (
            BuiltInTool.RUN_SHELL_COMMAND,
            BuiltInTool.READ_FILE,
        )


@dataclass(frozen=True)
class PullRequestResolveSkill(PullRequestWorkSkill):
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


@dataclass(frozen=True)
class PlanItemResolveSkill(PullRequestResolveSkill):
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
            'or "/plan-item-resolve {pull-request-number}". Use when /work-on '
            "routes to it or when asked to resolve, unblock or resume an item."
        )

    @classproperty
    def allowed_tools(cls) -> tuple[SessionTool, ...]:
        return (*PullRequestResolveSkill.allowed_tools, GitHubTool.READ_ISSUE)


@dataclass(frozen=True)
class IssueResolveSkill(PullRequestResolveSkill):
    """
    The ``/issue-resolve`` skill, which resumes an issue's pull request with the issue's
    discussion since the last session.
    """

    @classproperty
    def description(cls) -> str:
        return (
            "Resume work on a GitHub issue whose draft PR is open: read the issue's"
            " comments since the last session, then resolve its PR per the execution"
            ' mode. Invoke as "/issue-resolve {#number|number|url}". Use when /work-on'
            " routes to it."
        )

    @classproperty
    def allowed_tools(cls) -> tuple[SessionTool, ...]:
        return (*PullRequestResolveSkill.allowed_tools, GitHubTool.READ_ISSUE)


@dataclass(frozen=True)
class IssuePromptsSkill(Skill):
    """
    The ``/issue-prompts`` skill, which writes one ``/work-on`` prompt per listed issue.
    """

    @classproperty
    def description(cls) -> str:
        return (
            "List an author's recent open issues and print one copyable /work-on prompt"
            " for each, judging whether it is a small fix (auto) or needs a plan first"
            ' (plan); starts nothing. Invoke as "/issue-prompts [--author {login}]'
            ' [--recent {n}]". Use when /work-on --issues routes to it.'
        )

    @classproperty
    def allowed_tools(cls) -> tuple[SessionTool, ...]:
        return (
            BuiltInTool.RUN_SHELL_COMMAND,
            BuiltInTool.READ_FILE,
            GitHubTool.READ_ISSUE,
        )


@dataclass(frozen=True)
class PlanRecommendModelsSkill(Skill):
    """
    The ``/plan-recommend-models`` skill.
    """

    @classproperty
    def description(cls) -> str:
        return (
            "Judge and set the recommended model (opus, sonnet or haiku) of plan "
            'items by task difficulty. Invoke as "/plan-recommend-models '
            '{plan-id} [{item-id}...]". Use when session start lists items '
            "without a recommended model, and from plan-create and add-plan-item "
            "when they add items."
        )

    @classproperty
    def allowed_tools(cls) -> tuple[SessionTool, ...]:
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
            AddPlanItemSkill(),
            PlanCreateSkill(),
            PlanItemKickoffSkill(),
            PlanItemModeSkill(),
            PullRequestResolveSkill(),
            PullRequestKickoffSkill(),
            WorkOnSkill(),
            PlanItemResolveSkill(),
            IssueKickoffSkill(),
            IssueResolveSkill(),
            IssuePromptsSkill(),
            PlanRecommendModelsSkill(),
            KickoffReviewStep(),
            *NewItemRequirement.defaults,
        )
