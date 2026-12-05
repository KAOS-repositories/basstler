"""
The ``basstler playbook`` commands: reading and approving the personal playbook.
"""

from __future__ import annotations

from pathlib import Path

from cyclopts import App

from basstler.exit_codes import ExitCode
from basstler.playbook.commands import PlaybookCommand
from basstler.playbook.personal_playbook import PersonalPlaybook
from basstler.standard_streams import StandardStreamHandler

logger = StandardStreamHandler.logger_for(__name__)
"""
This module's logger, which is also what its commands print through.
"""


class PersonalPlaybookExitCode(ExitCode):
    """
    What a ``basstler playbook`` command's exit status tells its caller.
    """

    SUCCESS = 0
    """
    The command did what it was asked.
    """

    NO_PERSONAL_PLAYBOOK = 1
    """
    The fetched personal-notes branch holds no personal playbook.
    """


playbook_app = App(
    name=PlaybookCommand.group,
    help="Read and approve the personal playbook this clone runs.",
)
"""
The ``playbook`` command group.
"""


@playbook_app.command(name=PlaybookCommand.SHOW_PERSONAL)
def show_personal() -> PersonalPlaybookExitCode:
    """
    Print the git blob id of the current clone's fetched personal playbook, then its
    source.
    """
    personal_playbook = PersonalPlaybook(Path.cwd())
    blob_id = personal_playbook.fetched_blob_id()
    if blob_id is None:
        logger.error(
            f"The fetched personal-notes branch holds no {personal_playbook.object_name}."
        )
        return PersonalPlaybookExitCode.NO_PERSONAL_PLAYBOOK
    logger.info(blob_id)
    logger.info(personal_playbook.source(blob_id).removesuffix("\n"))
    return PersonalPlaybookExitCode.SUCCESS


@playbook_app.command(name=PlaybookCommand.APPROVE_PERSONAL)
def approve_personal(blob_id: str) -> PersonalPlaybookExitCode:
    """
    Let the current clone run its fetched personal playbook while it is that version.

    :param blob_id: The git blob id :func:`show_personal` printed.
    :raises PersonalPlaybookNotFetched: If the fetched personal playbook is another
        version.
    """
    PersonalPlaybook(Path.cwd()).approve(blob_id)
    logger.info(f"Approved the personal playbook {blob_id}.")
    return PersonalPlaybookExitCode.SUCCESS
