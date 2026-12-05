"""
A docstring read into the parts a flow file shows: its summary, the paragraphs after it,
its field list and what its function returns, in plain words.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Self

from basstler.regular_expression import (
    BacktickQuoted,
    CharacterClass,
    CharacterSet,
    RegularExpression,
    Separator,
)

FIELD_MARKER = ":"
"""
What opens a field of a reStructuredText field list, and closes its name.
"""

ELLIPSIS = "…"
"""
What ends a text cut short.
"""


class DocstringField(StrEnum):
    """
    The names of the fields a function's docstring describes its parameters and result
    with.
    """

    PARAMETER = "param"
    """
    Describes the parameter named after it.
    """

    RETURN = "return"
    """
    Describes what the function returns.
    """


# %% the docstring


@dataclass(frozen=True)
class Docstring:
    """
    The prose of one docstring, paragraph by paragraph, and its fields by name.
    """

    summary: str
    """
    The first paragraph, its lines joined.
    """

    paragraphs: tuple[str, ...] = ()
    """
    The paragraphs after the summary that are not a field list, each with its lines
    joined.
    """

    fields: dict[str, str] = field(default_factory=dict)
    """
    The field list's texts by field name, such as ``return`` or ``param basket``.
    """

    @classmethod
    def from_text(cls, text: str) -> Self:
        """
        :param text: A docstring as :func:`ast.get_docstring` cleans it.
        """
        blocks = [
            block.strip() for block in text.strip().split("\n\n") if block.strip()
        ]
        field_lists = [
            block for block in blocks if cls.opens_field(block.splitlines()[0])
        ]
        prose = [block for block in blocks if block not in field_lists]
        fields: dict[str, str] = {}
        for block in field_lists:
            fields.update(cls.parse_fields(block))
        if not prose:
            return cls(summary="", fields=fields)
        return cls(
            summary=" ".join(prose[0].split()),
            paragraphs=tuple(" ".join(block.split()) for block in prose[1:]),
            fields=fields,
        )

    @staticmethod
    def parse_fields(block: str) -> dict[str, str]:
        """
        :param block: A paragraph holding a field list.
        :return: Each field's text by its name, continuation lines joined to it.
        """
        fields: dict[str, list[str]] = {}
        name = ""
        for line in block.splitlines():
            stripped = line.strip()
            if Docstring.opens_field(stripped):
                name, _, text = stripped.removeprefix(FIELD_MARKER).partition(
                    FIELD_MARKER
                )
                fields[name] = [text.strip()]
                continue
            fields[name].append(stripped)
        return {
            name: " ".join(" ".join(lines).split()) for name, lines in fields.items()
        }

    @staticmethod
    def opens_field(line: str) -> bool:
        """
        :return: Whether *line* opens a field: a name between colons followed by a space
            or the line's end, which a role such as ``:attr:`` before a backtick is not.
        """
        stripped = line.strip()
        _, closed, text = stripped.removeprefix(FIELD_MARKER).partition(FIELD_MARKER)
        return (
            stripped.startswith(FIELD_MARKER) and bool(closed) and not text[:1].strip()
        )

    def parameter_description(self, parameter_name: str) -> str | None:
        """
        :return: What the ``:param:`` field of *parameter_name* says, or ``None``.
        """
        return self.fields.get(f"{DocstringField.PARAMETER} {parameter_name}")

    @property
    def return_description(self) -> str | None:
        """
        What the ``:return:`` field says, or ``None``.
        """
        return self.fields.get(DocstringField.RETURN)

    @property
    def summary_phrase(self) -> str:
        """
        The summary without its closing full stop, to read as a title or a phrase.
        """
        return self.summary.removesuffix(".")


# %% references and what a function returns


class ReferenceGroup(StrEnum):
    """
    The parts of a Sphinx cross-reference or an inline literal read back from a match.
    """

    ROLE = "role"
    """
    The role, such as ``attr`` or ``meth``.
    """

    TARGET = "target"
    """
    The name referenced, as written between the backticks.
    """

    LITERAL = "literal"
    """
    The text of an inline literal, between its double backticks.
    """


class ReferenceMark(StrEnum):
    """
    What a reference's target may carry besides the name it references.
    """

    LAST_PART_ONLY = "~"
    """
    Leads a target shown by its last part.
    """

    CALL = "()"
    """
    Ends a target that names a function.
    """


SPHINX_MARKUP = RegularExpression.either(
    RegularExpression.sequence(
        ":",
        CharacterClass.WORD_CHARACTER.one_or_more().captured_as(ReferenceGroup.ROLE),
        ":",
        BacktickQuoted(
            CharacterSet.any_except("`")
            .one_or_more()
            .captured_as(ReferenceGroup.TARGET)
        ),
    ),
    BacktickQuoted(
        BacktickQuoted(
            CharacterSet.any_except("`")
            .one_or_more()
            .captured_as(ReferenceGroup.LITERAL)
        )
    ),
).compiled()
"""
A Sphinx cross-reference such as ``:attr:`Question.BUDGET```, or an inline literal.
"""


class Abbreviation(StrEnum):
    """
    The abbreviations whose full stop ends no sentence.
    """

    FOR_EXAMPLE = "e.g."
    """
    *Exempli gratia*: for example.
    """

    THAT_IS = "i.e."
    """
    *Id est*: that is.
    """


SENTENCE_END = RegularExpression.sequence(
    RegularExpression.negative_lookbehind(RegularExpression.either(*Abbreviation)),
    RegularExpression.lookbehind(CharacterSet.any_of(".?!;")),
    Separator.WHITESPACE,
).compiled()
"""
The space after a full stop, question mark, exclamation mark or semicolon, unless the
full stop closes an :class:`Abbreviation`.
"""


@dataclass(frozen=True)
class SphinxReference:
    """
    A Sphinx cross-reference in a docstring.
    """

    role: str
    """
    The kind of thing referenced, such as ``attr`` or ``meth``.
    """

    target: str
    """
    The dotted name referenced, without the marks around it.
    """

    @classmethod
    def from_match(cls, match: re.Match[str]) -> Self:
        """
        :param match: A match of :data:`SPHINX_MARKUP` that is a cross-reference.
        """
        return cls(
            role=match[ReferenceGroup.ROLE],
            target=match[ReferenceGroup.TARGET]
            .removeprefix(ReferenceMark.LAST_PART_ONLY)
            .removesuffix(ReferenceMark.CALL),
        )

    @classmethod
    def find_all(cls, text: str) -> tuple[Self, ...]:
        """
        :return: The cross-references in *text*, in order.
        """
        return tuple(
            cls.from_match(match)
            for match in SPHINX_MARKUP.finditer(text)
            if match[ReferenceGroup.LITERAL] is None
        )

    @classmethod
    def pointed_to(cls, sentence: str, most_words: int = 4) -> Self | None:
        """
        :param most_words: The most words a sentence that only points elsewhere holds
            besides its reference.
        :return: The one reference *sentence* holds when it says little else, or
            ``None``.
        """
        references = cls.find_all(sentence)
        other_words = SPHINX_MARKUP.sub("", sentence).split()
        if len(references) != 1 or len(other_words) > most_words:
            return None
        return references[0]

    @property
    def plain_name(self) -> str:
        """
        The last part of the target, as a reader names it.
        """
        return self.target.rpartition(".")[2]

    @classmethod
    def plain_text(cls, text: str) -> str:
        """
        :return: *text* with each cross-reference replaced by its plain name and each
            inline literal by its text.
        """
        return SPHINX_MARKUP.sub(cls.plain_words, text)

    @classmethod
    def plain_words(cls, match: re.Match[str]) -> str:
        """
        :param match: A match of :data:`SPHINX_MARKUP`.
        :return: The literal's text, or the reference's plain name.
        """
        if match[ReferenceGroup.LITERAL] is not None:
            return match[ReferenceGroup.LITERAL]
        return cls.from_match(match).plain_name


class ClauseMark(StrEnum):
    """
    What ends a clause a long sentence can be cut after.
    """

    COMMA = ", "
    """
    A comma, ending a clause or one item of a list.
    """

    COLON = ": "
    """
    A colon, before what explains the clause.
    """

    SEMICOLON = "; "
    """
    A semicolon, between two clauses that stand on their own.
    """

    AND = " and "
    """
    The word joining a last clause or item.
    """


@dataclass(frozen=True)
class ReturnText:
    """
    What a function returns, in plain words: a short form to show and the whole
    sentence to show on hovering.
    """

    shown: str
    """
    The first sentence, cut near the limit when it runs longer.
    """

    in_full: str
    """
    The whole first sentence.
    """

    @property
    def sentence_cut_short(self) -> str | None:
        """
        The whole sentence where :attr:`shown` cuts it short, else ``None``.
        """
        return None if self.in_full == self.shown else self.in_full

    @classmethod
    def from_description(
        cls, description: str, limit: int = 90, shortest_cut: int = 30
    ) -> Self:
        """
        :param description: A ``:return:`` field's text, or the text it points to.
        :param limit: The most characters shown before the text is cut.
        :param shortest_cut: The fewest characters a cut at a clause keeps; a cut that
            keeps fewer falls back to the last word before the limit.
        """
        plain = SphinxReference.plain_text(" ".join(description.split()))
        sentence = SENTENCE_END.split(plain, maxsplit=1)[0].rstrip(".;")
        if len(sentence) <= limit:
            return cls(shown=sentence, in_full=sentence)
        cut = max(sentence.rfind(mark, 0, limit) for mark in ClauseMark)
        if cut < shortest_cut:
            cut = sentence.rfind(" ", 0, limit)
        if cut <= 0:
            cut = limit
        return cls(shown=f"{sentence[:cut].rstrip(',;:')}{ELLIPSIS}", in_full=sentence)
