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
    SkillPartSection,
    ProcedureStep,
    Skill,
    SkillInstructions,
    SkillPart,
    StepHeadingGroup,
)
from basstler.plugin_root import PluginRoot
from basstler.text_file import TextFile

from .components import (
    CheckCIStatusSkill,
    DeclaredSkill,
    ExtensionOfExtensionSkill,
    ExtensionOfReviewedExtensionSkill,
    ExtensionSkill,
    FaultyPartsExtensionSkill,
    MisplacedExtensionSkill,
    MissectionedPart,
    PlanningReviewPart,
    ProcedureSkill,
    ReplacingExtensionSkill,
    ReviewedExtensionSkill,
    ReviewPart,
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
The dataset plugin of :class:`ProcedureSkill`, the skills extending it and their parts.
"""


@pytest.mark.parametrize(
    ("skill", "base_skill"),
    [
        (DeclaredSkill, None),
        (ProcedureSkill, None),
        (ExtensionSkill, ProcedureSkill),
        (ExtensionOfExtensionSkill, ExtensionSkill),
        (ReviewedExtensionSkill, ProcedureSkill),
    ],
)
def test_a_skill_extends_the_nearest_concrete_skill_it_subclasses(
    skill: type[Skill], base_skill: type[Skill] | None
):
    assert skill.base_skill is base_skill


@pytest.mark.parametrize(
    ("skill", "root_skill"),
    [
        (ProcedureSkill, ProcedureSkill),
        (ExtensionSkill, ProcedureSkill),
        (ExtensionOfExtensionSkill, ProcedureSkill),
    ],
)
def test_the_root_of_a_skill_is_the_end_of_the_chain_it_extends(
    skill: type[Skill], root_skill: type[Skill]
):
    assert skill.root_skill is root_skill


def test_an_extension_allows_its_bases_tools_and_then_its_own():
    assert ExtensionSkill.allowed_tools == (
        *ProcedureSkill.allowed_tools,
        *ExtensionSkill.added_tools,
    )


def test_an_extension_adding_no_tool_allows_exactly_its_bases():
    assert MisplacedExtensionSkill.allowed_tools == ProcedureSkill.allowed_tools


def test_a_skill_allows_the_tools_its_parts_require():
    assert ReviewedExtensionSkill.allowed_tools == (
        *ProcedureSkill.allowed_tools,
        *ReviewPart.required_tools,
    )


@pytest.mark.parametrize(
    ("skill", "parts"),
    [
        (ProcedureSkill, ()),
        (ReviewedExtensionSkill, (ReviewPart,)),
        (ExtensionOfReviewedExtensionSkill, ()),
        (FaultyPartsExtensionSkill, (PlanningReviewPart, MissectionedPart)),
    ],
)
def test_a_skill_mixes_in_the_parts_its_base_does_not(
    skill: type[Skill], parts: tuple[type[SkillPart], ...]
):
    assert skill.parts == parts


def test_a_part_is_named_after_its_class():
    assert ReviewPart.document_path(EXTENDING_PLUGIN) == (
        EXTENDING_PLUGIN.path_of(PluginSkillLocation.SKILLS) / "review.md"
    )


def test_a_parts_sections_are_its_documents_level_two_headings():
    assert ReviewPart.document_sections(EXTENDING_PLUGIN) == (
        ProcedureStep.CARRYING_OUT,
    )


@pytest.mark.parametrize(
    "skill",
    [ExtensionSkill, ReviewedExtensionSkill, ExtensionOfReviewedExtensionSkill],
)
def test_the_instructions_of_an_extension_are_the_datasets(skill: type[Skill]):
    """
    The dataset's ``SKILL.md`` links the base below the title, then each part at the
    number its step has in the root skill.
    """
    instructions = SkillInstructions(EXTENDING_PLUGIN, skill())

    assert instructions.text == TextFile(instructions.path).read()


def test_a_part_is_placed_at_its_step_of_the_root():
    assert SkillInstructions(
        EXTENDING_PLUGIN, ReviewedExtensionSkill()
    ).part_sections == (
        SkillPartSection(ReviewPart, ProcedureStep.CARRYING_OUT, ProcedureSkill),
    )


def test_a_part_section_is_numbered_by_its_place_among_the_root_steps():
    part_section = SkillPartSection(
        ReviewPart, ProcedureStep.CARRYING_OUT, ProcedureSkill
    )

    assert part_section.step_number == (
        ProcedureSkill.steps.index(ProcedureStep.CARRYING_OUT) + 1
    )


def test_a_part_at_a_step_the_root_lacks_is_not_placed():
    """
    :class:`PlanningReviewPart` adds to planning, a step :class:`ProcedureSkill` lacks;
    :class:`MissectionedPart` adds to carrying the work out.
    """
    part_sections = SkillInstructions(
        EXTENDING_PLUGIN, FaultyPartsExtensionSkill()
    ).part_sections

    assert [part_section.part for part_section in part_sections] == [MissectionedPart]


@pytest.mark.parametrize(
    "skill", [ExtensionSkill, ReviewedExtensionSkill, FaultyPartsExtensionSkill]
)
def test_the_body_of_an_extension_leaves_out_the_generated_lines(skill: type[Skill]):
    """
    Read back, the body starts at the extension's first section, so a build does not
    repeat the generated lines linking the base and the parts.
    """
    body = SkillInstructions(EXTENDING_PLUGIN, skill()).body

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
        ("## Instead of step 4: a plan", None),
        ("## 1. Gather", None),
        ("## At step one: the item", None),
        ("## At step 1 the item", None),
    ],
)
def test_an_extension_heading_names_the_root_step_it_adds_to(
    heading: str, step_number: int | None
):
    match = SkillInstructions.extended_step_number_pattern.search(heading)

    assert (int(match[StepHeadingGroup.STEP_NUMBER]) if match else None) == step_number


def test_the_steps_of_a_skill_are_its_numbered_headings():
    assert SkillInstructions(EXTENDING_PLUGIN, ProcedureSkill()).step_numbers == {1, 2}


def test_the_steps_an_extension_adds_to_are_named_by_its_headings():
    assert SkillInstructions(
        EXTENDING_PLUGIN, ExtensionSkill()
    ).extended_step_numbers == {1}


def test_a_section_replacing_a_step_is_not_additive():
    assert SkillInstructions(
        EXTENDING_PLUGIN, ReplacingExtensionSkill()
    ).non_additive_headings == ("## Instead of step 2: a plan",)
