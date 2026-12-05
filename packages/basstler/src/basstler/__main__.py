"""
The ``basstler`` command: one command tree that each command group of the current
project's playbook is mounted on.
"""

from __future__ import annotations

import sys
from collections.abc import Sequence
from functools import partial
from importlib.metadata import version
from pathlib import Path

from cyclopts import App

from basstler.locations import PackageLocation
from basstler.playbook.command_group import CommandGroup
from basstler.playbook.personal_playbook import CheckoutPlaybook

app = App(
    name=PackageLocation.DIRECTORY.name,
    help="Workflow tooling for stacked pull requests and plans.",
    version=partial(version, PackageLocation.DIRECTORY.name),
)
"""
The command tree; a distribution adds a command group through its playbook contribution.
"""


def main(tokens: Sequence[str] | None = None) -> None:
    """
    Run the command tree on *tokens*, the process's arguments when ``None``.

    A request for the version alone is answered without reading the playbook, which
    imports every installed distribution.
    """
    arguments = list(sys.argv[1:] if tokens is None else tokens)
    if arguments not in ([flag] for flag in app.version_flags):
        for command_group in (
            CheckoutPlaybook(Path.cwd()).read().components_of(CommandGroup)
        ):
            app.command(command_group.app)
    app(arguments)


if __name__ == "__main__":
    main()
