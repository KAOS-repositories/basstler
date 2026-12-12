"""
The answers a client gives, each pointing to the question it answers.
"""

from __future__ import annotations

from .questions import WEEKS_AHEAD, Question


class Answers:
    """
    What one client answered.
    """

    def budget(self) -> int | None:
        """
        :return: The answer to :attr:`~questionnaire.questions.Question.BUDGET`.
        """
        return None

    def horizon(self) -> int:
        """
        :return: The answer to :attr:`Question.HORIZON`.
        """
        return len(Question)

    def start(self) -> str:
        """:return: The answer to
        :attr:`Question.START`."""
        return ""

    def unknown(self) -> None:
        """
        :return: The answer to :attr:`Question.UNKNOWN`.
        """

    def weeks_ahead(self) -> int:
        """
        :return: The answer to :data:`WEEKS_AHEAD`.
        """
        return WEEKS_AHEAD

    def address(self) -> str:
        """
        :return: https://plans.example.org/clients/the-client-who-asked/weekly-plans/latest-version-of-the-plan
            for the adviser.
        """
        return ""

    def total(self) -> int:
        """
        The total the client spends.


        :return: The total.
        """
        return 0

    def price(self) -> int:
        """
        :return: The price in euros, e.g. 5 for a child, i.e. half an adult's. Never
            negative.
        """
        return 5

    def label(self) -> str:
        """
        :return: The label :meth:`budget` reads, with ``None`` written as no limit.
        """
        return ""

    def weekly_plan(self) -> list[str]:
        """
        :return: The plan of every week the client asked for, each with its amounts and
            rates, and the notes the adviser wrote for it in the order of the weeks.
            Empty when no week is asked.
        """
        return []

    def first_week(self) -> str:
        """
        :return: The first week, which the adviser opens every meeting of the season
            with before the plan of the weeks after it is read out.
        """
        return ""
