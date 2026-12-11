"""
The rules every plan of a repository follows, kept on the repository's notes branch.
"""

from __future__ import annotations

from functools import reduce
from typing import Annotated

import pydantic

from basstler.json_model import ValidatedJSONModel
from basstler.plan.exceptions import UnknownRepositoryRuleError
from basstler.plan.notes_document import NotesDocument

# %% rules


class RepositoryRule(ValidatedJSONModel):
    """
    One rule every plan of the repository follows.
    """

    identifier: Annotated[str, pydantic.Field(alias="id")]
    """
    The rule's short name, unique among the repository's rules.
    """

    text: str
    """
    What the rule says.
    """


class RepositoryRules(NotesDocument):
    """
    The rules of one repository, in the order its owner wrote them.
    """

    rules: list[RepositoryRule] = pydantic.Field(default_factory=list)
    """
    The rules, each with an id no other holds.
    """

    @pydantic.field_validator("rules")
    @classmethod
    def refuse_repeated_identifier(
        cls, rules: list[RepositoryRule]
    ) -> list[RepositoryRule]:
        """
        :param rules: The rules as read.
        :raises ValueError: If two rules share an id.
        :return: The same rules.
        """
        identifiers = [rule.identifier for rule in rules]
        repeated = sorted({i for i in identifiers if identifiers.count(i) > 1})
        if repeated:
            raise ValueError(f"rule ids used more than once: {', '.join(repeated)}")
        return rules

    @property
    def identifiers(self) -> tuple[str, ...]:
        """
        The rules' ids, in order.
        """
        return tuple(rule.identifier for rule in self.rules)

    def with_rule(self, rule: RepositoryRule) -> RepositoryRules:
        """
        :param rule: The rule to add, or to put in place of the one with its id.
        :return: These rules with it, keeping the replaced rule's position.
        """
        if rule.identifier not in self.identifiers:
            return RepositoryRules([*self.rules, rule])
        return RepositoryRules(
            [
                rule if held.identifier == rule.identifier else held
                for held in self.rules
            ]
        )

    def with_rules(self, rules: RepositoryRules) -> RepositoryRules:
        """
        :param rules: The rules to set, each as :meth:`with_rule` sets one.
        :return: These rules with all of them, in their order.
        """
        return reduce(RepositoryRules.with_rule, rules.rules, self)

    def without(self, identifier: str) -> RepositoryRules:
        """
        :param identifier: The id of the rule to drop.
        :raises UnknownRepositoryRuleError: If no rule has that id.
        :return: These rules without it.
        """
        if identifier not in self.identifiers:
            raise UnknownRepositoryRuleError(identifier, self.identifiers)
        return RepositoryRules(
            [rule for rule in self.rules if rule.identifier != identifier]
        )
