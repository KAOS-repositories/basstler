"""
Tests for :mod:`basstler.playbook.skill`.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from basstler_testing.constants.paths import PlaybookSnippet

from basstler.locations import PluginSkillLocation, SkillLocation
from basstler.playbook.skill import (
    MarkdownMarkup,
    Skill,
    SkillInstructions,
    StepHeadingGroup,
)
from basstler.plugin_root import PluginRoot
from basstler.text_file import TextFile

from .components import (
    CheckCIStatusSkill,
    DeclaredSkill,
    ExtensionOfExtensionSkill,
    ExtensionSkill,
    ProcedureSkill,
)

DATASET_PLUGIN = PluginRoot(PlaybookSnippet.PLUGIN)
"""
The dataset plugin, which ships the instructions of :class:`DeclaredSkill`.
"""

# %% naming


def test_a_skill_is_named_and_titled_after_its_class_keeping_acronyms_whole():
    """
    ``CheckCIStatusSkill`` reads as ``check-ci-status``, titled ``Check CI status``.
    """
    assert (CheckCIStatusSkill.skill_name, CheckCIStatusSkill.title) == (
        "check-ci-status",
        "Check CI status",
    )


def test_a_skill_directory_is_named_after_the_skill():
    """
    A skill's directory under the plugin's skills carries its name.
    """
    assert DeclaredSkill().directory(DATASET_PLUGIN) == (
        DATASET_PLUGIN.path_of(PluginSkillLocation.SKILLS) / DeclaredSkill.skill_name
    )


# %% instructions


def test_the_instructions_put_the_frontmatter_and_title_above_the_body():
    """
    The generated ``SKILL.md`` is the dataset's, built from the class and its body.
    """
    instructions = SkillInstructions(DATASET_PLUGIN, DeclaredSkill())

    assert (
        instructions.text
        == TextFile(
            DeclaredSkill().directory(DATASET_PLUGIN) / SkillLocation.INSTRUCTIONS
        ).read()
    )


@pytest.mark.parametrize(
    "plugin_directory", [PlaybookSnippet.STALE_PLUGIN, PlaybookSnippet.BODY_ONLY_PLUGIN]
)
def test_the_instructions_keep_the_body_and_replace_what_is_generated(
    plugin_directory: Path,
):
    """
    Built from instructions whose frontmatter and title are outdated or absent, the text
    is the dataset plugin's: the class's frontmatter and title above the same body.
    """
    instructions = SkillInstructions(PluginRoot(plugin_directory), DeclaredSkill())

    assert instructions.text == SkillInstructions(DATASET_PLUGIN, DeclaredSkill()).text


# %% skills extending one another

EXTENDING_PLUGIN = PluginRoot(PlaybookSnippet.EXTENDING_PLUGIN)
"""
The dataset plugin of :class:`ProcedureSkill` and the skills extending it.
"""


@pytest.mark.parametrize(
    ("skill", "base_skill"),
    [
        (DeclaredSkill, None),
        (ProcedureSkill, None),
        (ExtensionSkill, ProcedureSkill),
        (ExtensionOfExtensionSkill, ExtensionSkill),
    ],
)
def test_a_skill_extends_the_nearest_concrete_skill_it_subclasses(
    skill: type[Skill], base_skill: type[Skill] | None
):
    assert skill.base_skill is base_skill


def test_the_instructions_of_an_extension_link_its_base_below_the_title():
    """
    The generated ``SKILL.md`` of :class:`ExtensionSkill` is the dataset's, which names
    and links :class:`ProcedureSkill` between its title and its body.
    """
    instructions = SkillInstructions(EXTENDING_PLUGIN, ExtensionSkill())

    assert (
        instructions.text
        == TextFile(
            ExtensionSkill().directory(EXTENDING_PLUGIN) / SkillLocation.INSTRUCTIONS
        ).read()
    )


def test_the_body_of_an_extension_leaves_out_the_line_linking_its_base():
    """
    Read back, the body starts at the extension's first section, so a build does not
    repeat the generated line.
    """
    body = SkillInstructions(EXTENDING_PLUGIN, ExtensionSkill()).body

    assert body.startswith(MarkdownMarkup.SECTION_MARKER)


@pytest.mark.parametrize(
    ("heading", "step_number"),
    [
        ("## 1. Gather", 1),
        ("## 12. Report", 12),
        ("## At step 1: the item", None),
        ("## Gather", None),
        ("### 1. Gather", None),
    ],
)
def test_a_numbered_heading_names_a_step(heading: str, step_number: int | None):
    match = SkillInstructions.step_number_pattern.search(heading)

    assert (int(match[StepHeadingGroup.STEP_NUMBER]) if match else None) == step_number


@pytest.mark.parametrize(
    ("heading", "step_number"),
    [
        ("## At step 1: the item", 1),
        ("## Instead of step 4: a plan", 4),
        ("## 1. Gather", None),
        ("## At step one: the item", None),
        ("## At step 1 the item", None),
    ],
)
def test_an_extension_heading_names_the_base_step_it_extends(
    heading: str, step_number: int | None
):
    match = SkillInstructions.extended_step_number_pattern.search(heading)

    assert (int(match[StepHeadingGroup.STEP_NUMBER]) if match else None) == step_number


def test_the_steps_of_a_skill_are_its_numbered_headings():
    assert SkillInstructions(EXTENDING_PLUGIN, ProcedureSkill()).step_numbers == {1, 2}


def test_the_steps_an_extension_extends_are_named_by_its_headings():
    assert SkillInstructions(
        EXTENDING_PLUGIN, ExtensionSkill()
    ).extended_step_numbers == {1, 2}
