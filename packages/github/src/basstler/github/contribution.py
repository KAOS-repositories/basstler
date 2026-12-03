"""
What basstler-github adds to the default playbook.
"""

from __future__ import annotations

import basstler.github.issue_form_check
from basstler.class_property import classproperty
from basstler.github.constants import GitHubExecutable
from basstler.github.issue_creation_command import (
    IssueCommandWord,
    IssueCreationSubcommand,
)
from basstler.playbook.component import PlaybookComponent
from basstler.playbook.contribution import PackageContribution
from basstler.playbook.plugin import PackageModuleCommand, PreToolUseHook
from basstler.session_tool import BuiltInTool


class GitHubContribution(PackageContribution):
    """
    The hooks that refuse, before it runs, an issue opened through GitHub's command line
    whose body does not follow one of the repository's issue forms: one for each
    spelling of the subcommand.
    """

    @classproperty
    def playbook_components(cls) -> tuple[PlaybookComponent, ...]:
        return tuple(
            PreToolUseHook(
                PackageModuleCommand(basstler.github.issue_form_check),
                matcher=BuiltInTool.RUN_SHELL_COMMAND,
                condition=(
                    f"{BuiltInTool.RUN_SHELL_COMMAND}(*{GitHubExecutable.COMMAND_LINE} "
                    f"{IssueCommandWord.ISSUE} {subcommand}*)"
                ),
            )
            for subcommand in IssueCreationSubcommand
        )
