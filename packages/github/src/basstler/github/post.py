"""
The bodies basstler posts on GitHub as issues and comments, each declared once as a
class whose titled sections render its Markdown and read it back.
"""

from __future__ import annotations

from abc import ABC
from collections.abc import Collection
from dataclasses import dataclass
from typing import Any, Self

from basstler.class_name import ClassNameWords
from basstler.class_property import classproperty
from basstler.github.exceptions import (
    PostKindMismatch,
    SectionlessPostField,
    BodyIsNotAKnownTemplate,
)
from basstler.github.locations import GitHubTemplate
from basstler.github.repository import HasRepository
from basstler.github.wire_form import WireForm
from basstler.json_model import ValidatedJSONModel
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

    def text_under_heading(self, lines: list[str], headings: Collection[str]) -> str:
        """
        :param lines: The lines of a body holding :attr:`heading`.
        :param headings: The headings of every section the body may hold.
        :return: The text from the line after :attr:`heading` to the next of
            *headings*, stripped.
        """
        start = lines.index(self.heading) + 1
        end = next(
            (index for index in range(start, len(lines)) if lines[index] in headings),
            len(lines),
        )
        return "\n".join(lines[start:end]).strip()


@dataclass(frozen=True)
class FilledSection(PostSection):
    """
    A section with the text a post holds in it.
    """

    text: str
    """
    Its text, in Markdown.
    """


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
    def from_markdown(cls, markdown: str) -> Self:
        """
        :param markdown: A body posted on GitHub.
        :return: The post it renders.
        :raises PostKindMismatch: If the body does not open with this kind's marker.
        :raises pydantic.ValidationError: If it lacks a section the post must hold.
        """
        lines = markdown.splitlines()
        if not lines or lines[0] != cls.marker:
            raise PostKindMismatch(kind=cls.kind)
        headings = {section.heading for section in cls.sections.values()}
        texts = {
            name: section.text_under_heading(lines, headings)
            for name, section in cls.sections.items()
            if section.heading in lines
        }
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
