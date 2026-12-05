"""
A flow whose run guards its steps with a try and a with statement, and calls past them.
"""

from __future__ import annotations

from dataclasses import dataclass

from basstler.flows.construct import Flow, step


@dataclass
class ArchiveReport(Flow[str, None]):
    """
    Archive a report.
    """

    def run(self, report: str, /) -> None:
        """
        :param report: The report's path
        :return: Nothing; the report is archived
        """
        try:
            self.check_the_report(len(report))
        except ValueError:
            self.reject_the_report(report)
        with open(report) as archive:
            archive.write(report)

    @step
    def check_the_report(self, size: int) -> None:
        """
        The report is checked.
        """

    @step
    def reject_the_report(self, report: str) -> None:
        """
        A report that fails the check is rejected.
        """
