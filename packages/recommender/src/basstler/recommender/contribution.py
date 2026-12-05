"""
What basstler-recommender adds to a playbook that opts into it.
"""

from __future__ import annotations

from basstler.class_property import classproperty
from basstler.playbook.command_group import CommandGroup
from basstler.playbook.component import PlaybookComponent
from basstler.playbook.contribution import PackageContribution
from basstler.recommender.recommender_command import recommender_app


class RecommenderContribution(PackageContribution):
    """
    The recommender commands, registered under no entry point: a project's playbook adds
    them.
    """

    @classproperty
    def playbook_components(cls) -> tuple[PlaybookComponent, ...]:
        return (CommandGroup(recommender_app),)
