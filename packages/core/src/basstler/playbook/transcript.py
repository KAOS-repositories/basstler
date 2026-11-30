"""
A session's transcript, as Claude Code writes it: one JSON entry a line, read for the
skills the session ran.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Any

from pydantic import Field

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

    @classmethod
    def every_call_in(cls, entry: dict[str, Any]) -> list[SkillCall]:
        """
        :param entry: One transcript entry.
        :return: Every skill call an assistant entry makes, none for any other entry.
        """
        if entry.get("type") != "assistant":
            return []
        content = entry["message"]["content"]
        return [
            cls.from_json(block["input"])
            for block in content
            if isinstance(block, dict)
            and block.get("type") == "tool_use"
            and block.get("name") == BuiltInTool.RUN_SKILL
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
            for call in SkillCall.every_call_in(json.loads(line))
        )
