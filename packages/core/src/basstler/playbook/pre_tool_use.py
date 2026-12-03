"""
What Claude Code hands a ``PreToolUse`` hook about the tool call about to run, and the
answer the hook prints to allow or deny it.
"""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path
from typing import Annotated

from pydantic import Field

from basstler.json_model import ValidatedJSONModel
from basstler.playbook.plugin import HookEvent

# %% what Claude Code sends


class ToolCall(ValidatedJSONModel):
    """
    The input Claude Code gives a ``PreToolUse`` hook, of which each tool's arguments
    are read by a subclass.
    """

    tool_name: str
    """
    The tool about to run.
    """


class ShellArguments(ValidatedJSONModel):
    """
    The command a call of :attr:`basstler.session_tool.BuiltInTool.RUN_SHELL_COMMAND`
    runs.
    """

    command: str
    """
    The command line as the session wrote it.
    """


class ShellCall(ToolCall):
    """
    The input Claude Code gives a ``PreToolUse`` hook for a shell command.
    """

    tool_input: ShellArguments
    """
    The tool's arguments, read as those of
    :attr:`basstler.session_tool.BuiltInTool.RUN_SHELL_COMMAND`.
    """

    working_directory: Annotated[Path, Field(alias="cwd")]
    """
    The directory the session runs the command in.
    """


# %% what the hook answers


class PermissionDecision(StrEnum):
    """
    What a hook decides about a tool call.
    """

    ALLOW = "allow"
    """
    Run the tool without asking.
    """

    DENY = "deny"
    """
    Refuse the call, telling the session why.
    """


class ToolCallDecision(ValidatedJSONModel):
    """
    The part of a hook's answer that decides the tool call.
    """

    permission: Annotated[PermissionDecision, Field(alias="permissionDecision")]
    """
    What is decided.
    """

    reason: Annotated[str, Field(alias="permissionDecisionReason")]
    """
    Why: shown to the user when the call is allowed, and to the session when it is
    denied.
    """

    event: Annotated[HookEvent, Field(alias="hookEventName")] = HookEvent.PRE_TOOL_USE
    """
    The event the answer is for.
    """


class ToolCallAnswer(ValidatedJSONModel):
    """
    What a ``PreToolUse`` hook prints to decide a tool call.
    """

    decision: Annotated[ToolCallDecision, Field(alias="hookSpecificOutput")]
    """
    The decision, under the key Claude Code reads it from.
    """
