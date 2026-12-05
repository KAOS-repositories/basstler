"""
The ``basstler skills`` commands: building the plugin's files from the playbook.
"""

from __future__ import annotations

from pathlib import Path

from cyclopts import App

from basstler.exit_codes import ExitCode
from basstler.locations import BasstlerRepositoryLocation
from basstler.playbook.commands import SkillsCommand
from basstler.playbook.playbook import PlaybookFile
from basstler.playbook.plugin import PluginFiles
from basstler.playbook.skill import MarkdownMarkup, StepHeading
from basstler.plugin_root import PluginRoot
from basstler.standard_streams import StandardStreamHandler

logger = StandardStreamHandler.logger_for(__name__)
"""
This module's logger, which is also what its commands print through.
"""


class SkillsExitCode(ExitCode):
    """
    What a ``basstler skills`` command's exit status tells its caller.
    """

    SUCCESS = 0
    """
    The plugin matches the playbook.
    """

    CHANGES_NEEDED = 1
    """
    A file was rewritten or is out of date, or the plugin's skills and the playbook's
    disagree.
    """


skills_app = App(
    name=SkillsCommand.group,
    help="Build the Claude Code plugin's files from the playbook.",
)
"""
The ``skills`` command group.
"""


@skills_app.command(name=SkillsCommand.BUILD)
def build(*, check: bool = False) -> SkillsExitCode:
    """
    Write the current directory's plugin hook registrations and skill instructions
    from its playbook, and report every skill the plugin and the playbook disagree on,
    and every skill or part whose steps do not fit the skill it builds on.

    :param check: Only report which generated files are out of date, writing nothing.
    """
    project_root = Path.cwd()
    plugin = PluginFiles.from_playbook(
        PluginRoot(project_root / BasstlerRepositoryLocation.PLUGIN),
        PlaybookFile(project_root).read(),
    )
    exit_code = SkillsExitCode.SUCCESS
    problems = [
        *(
            f"The plugin ships the skill {skill_name}, which no Skill in the playbook "
            "declares; declare it in its distribution's contribution or remove it."
            for skill_name in plugin.undeclared_skill_names
        ),
        *(
            f"The playbook declares the skill {skill.skill_name}, but "
            f"{skill.instructions_path(plugin.plugin_root)} does not exist."
            for skill in plugin.missing_skills
        ),
        *(
            f"The skill {skill.skill_name} names step "
            f"{', '.join(str(step) for step in sorted(steps))} of "
            f"{skill.root_skill.skill_name}, which has no such step."
            for skill, steps in plugin.unknown_extended_steps.items()
        ),
        *(
            f"The skill {skill.skill_name} extends {skill.base_skill.skill_name}, so "
            f"every section of its body adds to a step: rewrite {heading!r} as "
            f"'{MarkdownMarkup.SECTION_MARKER}{StepHeading.ADDITION}<n>: ...'."
            for skill, headings in plugin.non_additive_headings.items()
            for heading in headings
        ),
        *(
            f"The skill {skill.skill_name} declares a step more than once; give each "
            "of its numbered steps a different step."
            for skill in plugin.skills_repeating_a_step
        ),
        *(
            f"The skill {skill.skill_name} declares {len(skill.steps)} steps, but its "
            "body is not divided into that many numbered steps counted from 1."
            for skill in plugin.skills_misnumbering_their_steps
        ),
        *(
            f"The skill {skill.skill_name} mixes in {part.__name__}, which adds to a "
            f"step {skill.root_skill.skill_name} lacks."
            for skill, parts in plugin.parts_at_missing_steps.items()
            for part in parts
        ),
        *(
            f"{part.__name__} adds to no step, so no skill links it: name the steps "
            "its document adds to in its extended_steps."
            for part in plugin.parts_adding_to_no_step
        ),
        *(
            f"{part.document_path(plugin.plugin_root)} does not hold one section per "
            f"step {part.__name__} adds to, headed "
            f"{', '.join(repr(step.value) for step in part.extended_steps)}."
            for part in plugin.missectioned_parts
        ),
    ]
    for problem in problems:
        logger.error(problem)
        exit_code = SkillsExitCode.CHANGES_NEEDED
    for stale in plugin.stale_files:
        exit_code = SkillsExitCode.CHANGES_NEEDED
        if check:
            logger.error(
                f"{stale.path} is out of date; run `{SkillsCommand.BUILD.invocation}`."
            )
            continue
        stale.write()
        logger.info(f"Wrote {stale.path}")
    return exit_code
