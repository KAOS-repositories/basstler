"""
A docstring read into the parts a flow file shows: its summary, the paragraphs after it
and its field list.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Self

FIELD_MARKER = ":"
"""
What opens a field of a reStructuredText field list, and closes its name.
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
        blocks = [block for block in text.strip().split("\n\n") if block.strip()]
        prose = [
            block for block in blocks if not block.lstrip().startswith(FIELD_MARKER)
        ]
        fields: dict[str, str] = {}
        for block in blocks:
            if block.lstrip().startswith(FIELD_MARKER):
                fields.update(cls.fields_in(block))
        if not prose:
            return cls(summary="", fields=fields)
        return cls(
            summary=" ".join(prose[0].split()),
            paragraphs=tuple(" ".join(block.split()) for block in prose[1:]),
            fields=fields,
        )

    @staticmethod
    def fields_in(block: str) -> dict[str, str]:
        """
        :param block: A paragraph holding a field list.
        :return: Each field's text by its name, continuation lines joined to it.
        """
        fields: dict[str, list[str]] = {}
        name = ""
        for line in block.splitlines():
            stripped = line.strip()
            if stripped.startswith(FIELD_MARKER):
                name, _, text = stripped.removeprefix(FIELD_MARKER).partition(
                    FIELD_MARKER
                )
                fields[name] = [text.strip()]
                continue
            fields[name].append(stripped)
        return {
            name: " ".join(" ".join(lines).split()) for name, lines in fields.items()
        }

    @property
    def summary_phrase(self) -> str:
        """
        The summary without its closing full stop, to read as a title or a phrase.
        """
        return self.summary.removesuffix(".")
