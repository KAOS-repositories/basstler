"""
The bodies basstler posts on GitHub as issues and comments, each declared once as a
class whose titled sections render its Markdown and read it back.
"""

from __future__ import annotations

import re
from abc import ABC
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Self

import yaml
from pydantic import GetCoreSchemaHandler, SerializerFunctionWrapHandler
from pydantic_core import core_schema

from basstler.class_name import ClassNameWords
from basstler.class_property import classproperty
from basstler.github.exceptions import (
    PostKindMismatch,
    SectionlessPostField,
    BodyIsNotAKnownTemplate,
    SectionIsNotACodeBlock,
)
from basstler.github.locations import GitHubTemplate
from basstler.github.repository import HasRepository
from basstler.github.wire_form import WireForm
from basstler.json_model import ValidatedJSONModel
from basstler.markdown_code_block import CodeBlockLanguage
from basstler.regular_expression import CodeFence, RegularExpression, Wildcard
from basstler.render_common import TemplatePage

# %% sections


@dataclass(frozen=True)
class PostSection:
    """
    The title of one part of a post, annotating the field that holds the part's text.
    """

    label: str
    """
    The section's title, as its heading shows it.
    """

    @property
    def heading(self) -> str:
        """
        The line the section's text follows, as GitHub writes an issue form's answers.
        """
        return f"### {self.label}"


@dataclass(frozen=True)
class FilledSection(PostSection):
    """
    A section with the text a post holds in it.
    """

    text: str
    """
    Its text, in Markdown.
    """


# %% a section holding data


class CodeBlockGroup(StrEnum):
    """
    The parts of a section's code block its data is read from.
    """

    CONTENT = "content"
    """
    The lines between its fences.
    """


@dataclass(frozen=True)
class YAMLCodeBlock:
    """
    A field annotation posting a section's data as one YAML code block, and reading the
    section back only from that block.
    """

    @classproperty
    def pattern(cls) -> re.Pattern[str]:
        """
        A section's text holding one YAML code block, its data captured.
        """
        return RegularExpression.sequence(
            CodeFence(
                CodeBlockLanguage.YAML,
                Wildcard.ANY_CHARACTER.zero_or_more().captured_as(
                    CodeBlockGroup.CONTENT
                ),
            )
        ).compiled()

    def read_data(self, value: Any) -> Any:
        """
        :param value: The section's text, or its data already built.
        :return: The data its code block holds.
        :raises SectionIsNotACodeBlock: If the text is anything but the one code block.
        :raises yaml.YAMLError: If the code block does not hold YAML.
        """
        if not isinstance(value, str):
            return value
        block = self.pattern.fullmatch(value.strip())
        if block is None or any(
            line.startswith(CodeBlockLanguage.fence)
            for line in block[CodeBlockGroup.CONTENT].splitlines()
        ):
            raise SectionIsNotACodeBlock(CodeBlockLanguage.YAML)
        return yaml.safe_load(block[CodeBlockGroup.CONTENT])

    def write_markdown(
        self, value: Any, serialize: SerializerFunctionWrapHandler
    ) -> str:
        """
        :param value: The section's data.
        :param serialize: Writes the data as JSON.
        :return: The data as the section's code block.
        """
        written = yaml.safe_dump(serialize(value), sort_keys=False)
        return CodeBlockLanguage.YAML.fenced(written.rstrip("\n"))

    def __get_pydantic_core_schema__(
        self, source: type[Any], handler: GetCoreSchemaHandler
    ) -> core_schema.CoreSchema:
        """
        :param source: The field's type.
        :param handler: Builds pydantic's own schema for a type.
        :return: The field's own schema, read through :meth:`read_data` and written to
            JSON through :meth:`write_markdown`.
        """
        schema = handler(source)
        return core_schema.no_info_before_validator_function(
            self.read_data,
            schema,
            serialization=core_schema.wrap_serializer_function_ser_schema(
                self.write_markdown, schema=schema, when_used="json"
            ),
        )


# %% posts


class GitHubPost(ValidatedJSONModel, TemplatePage, ABC):
    """
    A body basstler posts on GitHub, whose fields are the texts of its sections, each
    annotated with its :class:`PostSection`; a field that may be ``None`` is a section
    the post may leave out.
    """

    @classproperty
    def kind(cls) -> str:
        """
        The name of the post's template in its :attr:`marker`: the words of its class
        name before ``Post``, in lower case and joined by hyphens.

        .. note:: A class renamed once posts of it exist keeps its old name as its kind.
        """
        words = ClassNameWords.split(cls.__name__.removesuffix("Post"))
        return "-".join(word.lower() for word in words)

    @classproperty
    def template(cls) -> str:
        return GitHubTemplate.POST.name

    @classproperty
    def marker(cls) -> str:
        """
        The hidden line every post of this kind opens with.
        """
        return f"<!-- basstler:{cls.kind} -->"

    @classproperty
    def sections(cls) -> dict[str, PostSection]:
        """
        Each section, by the name of the field holding its text, in rendering order.

        :raises SectionlessPostField: If a field is annotated with no section.
        """
        sections = {}
        for name, field_info in cls.__pydantic_fields__.items():
            annotations = [
                annotation
                for annotation in field_info.metadata
                if isinstance(annotation, PostSection)
            ]
            if not annotations:
                raise SectionlessPostField(post=cls.__name__, field_name=name)
            sections[name] = annotations[0]
        return sections

    @property
    def markdown(self) -> str:
        """
        The post as it is sent: its marker, then each section it holds under its
        heading.
        """
        texts = self.to_json()
        return self.render_template(
            marker=self.marker,
            sections=[
                FilledSection(section.label, texts[name])
                for name, section in self.sections.items()
                if texts[name] is not None
            ],
        )

    @classmethod
    def opens_with_marker(cls, markdown: str) -> bool:
        """
        :param markdown: A body posted on GitHub.
        :return: Whether it is a post of this kind.
        """
        return markdown.splitlines()[:1] == [cls.marker]

    @classmethod
    def from_markdown(cls, markdown: str) -> Self:
        """
        :param markdown: A body posted on GitHub.
        :return: The post it renders.
        :raises PostKindMismatch: If the body does not open with this kind's marker.
        :raises pydantic.ValidationError: If it lacks a section the post must hold.
        :raises SectionIsNotACodeBlock: If a section holding data as a code block holds
            anything else.
        :raises yaml.YAMLError: If such a code block does not hold YAML.
        """
        if not cls.opens_with_marker(markdown):
            raise PostKindMismatch(kind=cls.kind)
        lines = markdown.splitlines()
        headings = {section.heading for section in cls.sections.values()}
        texts = {}
        for name, section in cls.sections.items():
            if section.heading not in lines:
                continue
            start = lines.index(section.heading) + 1
            end = next(
                (
                    index
                    for index in range(start, len(lines))
                    if lines[index] in headings
                ),
                len(lines),
            )
            texts[name] = "\n".join(lines[start:end]).strip()
        return cls.from_json(texts)


# %% the wire form of a body


class PostMarkdown(WireForm[GitHubPost]):
    """
    A field annotation sending a :class:`GitHubPost` as its Markdown, refusing any other
    body.
    """

    def read(self, value: Any, read: HasRepository | None) -> GitHubPost:
        raise BodyIsNotAKnownTemplate(given_type=type(value).__name__)

    def write(self, owned: GitHubPost) -> str:
        return owned.markdown
