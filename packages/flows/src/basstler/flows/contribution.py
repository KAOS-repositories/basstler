"""
What basstler-flows adds to the default playbook.
"""

from __future__ import annotations

from basstler.class_property import classproperty
from basstler.flows.command_line import flows_app
from basstler.playbook.command_group import CommandGroup
from basstler.playbook.component import PlaybookComponent
from basstler.playbook.contribution import PackageContribution

# %% contribution


class FlowsContribution(PackageContribution):
    """
    The ``basstler flows`` commands.
    """

    @classproperty
    def playbook_components(cls) -> tuple[PlaybookComponent, ...]:
        return (CommandGroup(flows_app),)
