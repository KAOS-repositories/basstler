"""
What basstler-reviews adds to the default playbook.
"""

from __future__ import annotations

from dataclasses import dataclass

from basstler.class_property import classproperty
from basstler.playbook.component import PlaybookComponent
from basstler.playbook.contribution import PackageContribution
from basstler.playbook.skill import Skill
from basstler.session_tool import BuiltInTool, SessionTool

# %% skills


@dataclass(frozen=True)
class UpstreamReviewsSkill(Skill):
    """
    The ``/upstream-reviews`` skill.
    """

    @classproperty
    def description(cls) -> str:
        return (
            "Report a fork branch's upstream pull request - its CI checks, what each "
            "failed check left behind and its unresolved review threads - from the "
            "comment the fork's Action mirrors onto the fork pull request. Invoke as "
            '"/upstream-reviews [{fork-pull-request-number}|{branch}]". Use when asked '
            "what upstream reviewers or CI said about a contributed branch."
        )

    @classproperty
    def allowed_tools(cls) -> tuple[SessionTool, ...]:
        return (
            BuiltInTool.RUN_SHELL_COMMAND,
            BuiltInTool.READ_FILE,
            BuiltInTool.RUN_SKILL,
        )


# %% contribution


class ReviewsContribution(PackageContribution):
    """
    The skill that reads a branch's upstream review threads and checks.
    """

    @classproperty
    def playbook_components(cls) -> tuple[PlaybookComponent, ...]:
        return (UpstreamReviewsSkill(),)
