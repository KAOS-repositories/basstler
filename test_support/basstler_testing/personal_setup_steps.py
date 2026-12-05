"""
Setup steps a personal playbook under test adds.
"""

from __future__ import annotations

from dataclasses import dataclass

from basstler.playbook.setup_steps import RepositoryCheckout, SetupStep, SetupSteps


@dataclass(frozen=True)
class ThesisRepositoryAccess(SetupStep):
    """
    A step only the personal playbook's owner has: reaching their thesis repository.
    """

    @property
    def title(self) -> str:
        return "Give the session access to the thesis repository"

    @property
    def reason(self) -> str:
        return "The thesis meter reads its page count from there."

    def instructions(self) -> list[str]:
        return ["Attach the thesis repository to the session."]


@dataclass(frozen=True)
class PersonalSetupSteps(SetupSteps):
    """
    :class:`ThesisRepositoryAccess`, for every repository checkout.
    """

    def steps_for_repository_checkout(
        self, repository_checkout: RepositoryCheckout
    ) -> tuple[SetupStep, ...]:
        return (ThesisRepositoryAccess(),)
