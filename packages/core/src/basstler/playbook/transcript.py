"""
A session's transcript, as Claude Code writes it: one JSON entry a line, read for the
skills the session ran.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, TypeAdapter

from basstler.json_model import ValidatedJSONModel
from basstler.playbook.skill import SkillInvocation
from basstler.session_tool import BuiltInTool
from basstler.text_file import TextFile

# %% a skill the session ran


class SkillCall(ValidatedJSONModel):
    """
    The input of one :attr:`BuiltInTool.RUN_SKILL` call.
    """

    skill_name: Annotated[str, Field(alias="skill")]
    """
    The skill run.
    """

    argument_text: Annotated[str, Field(alias="args")] = ""
    """
    Its arguments, as the skill receives them.
    """

    def runs(self, invocation: SkillInvocation) -> bool:
        """
        :param invocation: A skill with its arguments.
        :return: Whether this call runs that skill with those arguments.
        """
        return (self.skill_name, self.argument_text) == (
            invocation.skill.skill_name,
            invocation.argument_text,
        )


# %% the blocks of an assistant message


class ContentBlock(ValidatedJSONModel):
    """
    One block of an assistant message: text, thinking or a tool call.
    """

    kind: Annotated[str, Field(alias="type")]
    """
    The kind of block, as the transcript tags it.
    """


class SkillToolUse(ContentBlock):
    """
    A block calling :attr:`BuiltInTool.RUN_SKILL`.
    """

    kind: Annotated[Literal["tool_use"], Field(alias="type")]
    """
    The tag of a tool call.
    """

    tool: Annotated[Literal[BuiltInTool.RUN_SKILL], Field(alias="name")]
    """
    The tool called.
    """

    call: Annotated[SkillCall, Field(alias="input")]
    """
    The skill run, with its arguments.
    """


MessageBlock = Annotated[SkillToolUse | ContentBlock, Field(union_mode="left_to_right")]
"""
A block of an assistant message, read as a skill call when it is one.
"""


# %% an entry of the transcript


class TranscriptEntry(ValidatedJSONModel):
    """
    One line of the transcript: a message, a summary or a system notice.
    """

    kind: Annotated[str, Field(alias="type")]
    """
    The kind of entry, as the transcript tags it.
    """

    @property
    def skill_calls(self) -> list[SkillCall]:
        """
        Every skill the entry calls.
        """
        return []

    @staticmethod
    def from_line(line: str) -> TranscriptEntry:
        """
        :param line: One line of the transcript.
        :return: Its entry, as an :class:`AssistantEntry` when it is one.
        """
        return TypeAdapter(
            Annotated[
                AssistantEntry | TranscriptEntry, Field(union_mode="left_to_right")
            ]
        ).validate_json(line)


class AssistantMessage(ValidatedJSONModel):
    """
    What the assistant said and called in one entry.
    """

    content: list[MessageBlock]
    """
    Its blocks, in order.
    """


class AssistantEntry(TranscriptEntry):
    """
    An entry holding one assistant message.
    """

    kind: Annotated[Literal["assistant"], Field(alias="type")]
    """
    The tag of an assistant entry.
    """

    message: AssistantMessage
    """
    The message.
    """

    @property
    def skill_calls(self) -> list[SkillCall]:
        """
        :meth:`TranscriptEntry.skill_calls`, read from the message's skill blocks.
        """
        return [
            block.call
            for block in self.message.content
            if isinstance(block, SkillToolUse)
        ]


# %% the transcript


@dataclass(frozen=True)
class SessionTranscript:
    """
    The transcript of one session.
    """

    path: Path
    """
    Where Claude Code writes it, as a hook's input names it.
    """

    def ran(self, invocation: SkillInvocation) -> bool:
        """
        :param invocation: A skill with its arguments.
        :return: Whether the session ran it; ``False`` when there is no transcript.
        """
        if not self.path.is_file():
            return False
        return any(
            call.runs(invocation)
            for line in TextFile(self.path).read().splitlines()
            if line.strip()
            for call in TranscriptEntry.from_line(line).skill_calls
        )
