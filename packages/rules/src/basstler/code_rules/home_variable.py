"""
Finds tests that move the home directory by setting ``HOME``, which
:meth:`pathlib.Path.home` ignores on Windows.
"""

from __future__ import annotations

import ast
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import override

from libcst import matchers

from basstler.class_property import classproperty
from basstler.code_modification.patterns import CodePattern
from basstler.code_modification.positions import PositionedModule
from basstler.code_rules.checker import CodeRuleViolation
from basstler.code_rules.syntax_tree_checker import SyntaxTreeChecker
from basstler.environment import OperatingSystemVariable

# %% the pattern


class HomeVariableSetting(CodePattern):
    """
    A call of a method named ``setenv``, as :meth:`pytest.MonkeyPatch.setenv` is, whose
    first argument is the literal name ``HOME``.
    """

    @classproperty
    def matcher(cls) -> matchers.Call:
        variable = OperatingSystemVariable.HOME
        return matchers.Call(
            func=matchers.Attribute(attr=matchers.Name("setenv")),
            args=[
                matchers.Arg(
                    value=matchers.SimpleString(
                        value=matchers.MatchIfTrue(
                            lambda text: ast.literal_eval(text) == variable
                        )
                    )
                ),
                matchers.ZeroOrMore(),
            ],
        )


# %% the check


@dataclass(frozen=True)
class HomeVariableChecker(SyntaxTreeChecker):
    """
    Finds code setting ``HOME`` to move the home directory: Windows reads
    ``USERPROFILE``, so there the code under test still reads the real home.
    """

    @override
    def violations_of_module(
        self, path: Path, module: PositionedModule
    ) -> Iterator[CodeRuleViolation]:
        for occurrence in HomeVariableSetting.found_in(module):
            yield CodeRuleViolation(
                path,
                occurrence.location.start.line,
                occurrence.location.end.line,
                f"sets {OperatingSystemVariable.HOME} to move the home directory, which "
                f"{Path.__name__}.{Path.home.__name__}() ignores on Windows; patch "
                f"{Path.__name__}.{Path.home.__name__} instead",
            )
