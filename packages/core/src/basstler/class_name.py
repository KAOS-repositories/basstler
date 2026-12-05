"""
A class's own name, spelled the way a command line or a document spells it.
"""

from __future__ import annotations


WORD_SEPARATOR = "_"
"""
What separates two words of a name written in snake case.
"""

HYPHEN = "-"
"""
What joins the words of a hyphenated name.
"""

# %% hyphenating


class ClassNameWords:
    """
    The words a class name is spelled in.
    """

    @classmethod
    def split(cls, name: str) -> list[str]:
        """
        :param name: A class name.
        :return: Its words, in order: one starts at each capital after a lower-case
            letter or a digit, an acronym stays whole, and every character but an
            underscore between words is kept.
        """
        words: list[str] = []
        current = ""
        for index, character in enumerate(name):
            if character == WORD_SEPARATOR:
                words.append(current)
                current = ""
                continue
            previous = name[index - 1] if index else ""
            following = name[index + 1 : index + 2]
            if (
                current
                and character.isupper()
                and (previous.islower() or previous.isdigit() or following.islower())
            ):
                words.append(current)
                current = ""
            current += character
        words.append(current)
        return [word for word in words if word]

    @classmethod
    def hyphenated(cls, name: str) -> str:
        """
        :param name: A class name.
        :return: Its words in lower case, joined by hyphens.
        """
        return HYPHEN.join(word.lower() for word in cls.split(name))


class HyphenatedClassName:
    """
    Gives a class the hyphenated, lower-case form of its own name.
    """

    @classmethod
    def hyphenated_class_name(cls, suffix: str = "") -> str:
        """
        :param suffix: A trailing part of the class name to leave out.
        :return: The class name in lower case, words joined by hyphens.
        """
        return ClassNameWords.hyphenated(cls.__name__.removesuffix(suffix))
