"""
Tests for :mod:`basstler.playbook.personal_playbook`: running the personal playbook a
clone approved, and adding its components to the project's playbook.
"""

from __future__ import annotations

import logging

import pytest
from basstler_testing.constants.paths import PlaybookSnippet
from basstler_testing.personal_playbook import PersonalPlaybookClone

from basstler.locations import ProjectLocation
from basstler.playbook.commands import PlaybookCommand
from basstler.playbook.core_contribution import CoreContribution
from basstler.playbook.exceptions import (
    PersonalPlaybookNotFetched,
    PlaybookNotDeclared,
)
from basstler.playbook.personal_playbook import (
    CheckoutPlaybook,
    PersonalPlaybook,
    PlaybookGitConfigKey,
)
from basstler.playbook.personal_playbook_command import (
    PersonalPlaybookExitCode,
    approve_personal,
    show_personal,
)
from basstler.playbook.playbook import DefaultPlaybook, Playbook, PlaybookFile
from basstler.text_file import TextFile

HINTS_MODULE = PlaybookSnippet.FEATURE_HINTS / ProjectLocation.PLAYBOOK
"""
The personal playbook most tests publish: two feature hints.
"""

HINTS = PlaybookFile(PlaybookSnippet.FEATURE_HINTS).read().components
"""
The components :data:`HINTS_MODULE` declares.
"""


@pytest.fixture
def clone(tmp_path) -> PersonalPlaybookClone:
    """
    A clone with no fetched personal-notes branch yet.
    """
    return PersonalPlaybookClone.create(tmp_path / "clone")


# %% which module runs


def test_a_clone_that_approved_nothing_runs_no_personal_playbook(clone):
    """
    Another contributor sharing the notes branch never runs the owner's module.
    """
    clone.publish(HINTS_MODULE)

    assert PersonalPlaybook(clone.root).components() == ()


def test_an_approved_personal_playbook_gives_its_components(clone):
    PersonalPlaybook(clone.root).approve(clone.publish(HINTS_MODULE))

    assert PersonalPlaybook(clone.root).components() == HINTS


def test_a_personal_playbook_changed_since_its_approval_is_not_run(clone):
    """
    A push to the notes branch cannot run code the clone's owner has not seen.
    """
    PersonalPlaybook(clone.root).approve(clone.publish(HINTS_MODULE))
    clone.publish(PlaybookSnippet.DECLARED / ProjectLocation.PLAYBOOK)

    assert PersonalPlaybook(clone.root).components() == ()


def test_a_changed_personal_playbook_warns_with_the_command_showing_it(clone, caplog):
    PersonalPlaybook(clone.root).approve(clone.publish(HINTS_MODULE))
    clone.publish(PlaybookSnippet.DECLARED / ProjectLocation.PLAYBOOK)

    with caplog.at_level(logging.WARNING):
        PersonalPlaybook(clone.root).components()

    (warning,) = caplog.records
    assert PlaybookCommand.SHOW_PERSONAL.invocation in warning.getMessage()


def test_a_clone_without_the_fetched_notes_branch_runs_no_personal_playbook(
    clone, tmp_path
):
    """
    An approval recorded before the fetched branch went away runs nothing.
    """
    approved_elsewhere = PersonalPlaybookClone.create(tmp_path / "elsewhere")
    blob_id = approved_elsewhere.publish(HINTS_MODULE)
    clone.git("config", PlaybookGitConfigKey.APPROVED_PERSONAL_PLAYBOOK, blob_id)

    assert PersonalPlaybook(clone.root).components() == ()


def test_an_approved_personal_playbook_declaring_no_playbook_is_refused(clone):
    PersonalPlaybook(clone.root).approve(
        clone.publish(PlaybookSnippet.UNDECLARED / ProjectLocation.PLAYBOOK)
    )

    with pytest.raises(PlaybookNotDeclared):
        PersonalPlaybook(clone.root).components()


# %% approving


def test_approving_refuses_a_blob_other_than_the_fetched_module(clone):
    """
    Only the module the clone fetched, whose source the owner can be shown, is approved.
    """
    clone.publish(HINTS_MODULE)
    other_blob_id = clone.git(
        "hash-object", str(PlaybookSnippet.DECLARED / ProjectLocation.PLAYBOOK)
    )

    with pytest.raises(PersonalPlaybookNotFetched):
        PersonalPlaybook(clone.root).approve(other_blob_id)


def test_approving_records_the_fetched_module(clone):
    blob_id = clone.publish(HINTS_MODULE)

    PersonalPlaybook(clone.root).approve(blob_id)

    assert PersonalPlaybook(clone.root).approved_blob_id() == blob_id


# %% the checkout's playbook


def test_the_checkout_adds_personal_components_after_the_projects(clone):
    clone.declare_project_playbook(PlaybookSnippet.DECLARED / ProjectLocation.PLAYBOOK)
    PersonalPlaybook(clone.root).approve(clone.publish(HINTS_MODULE))

    assert CheckoutPlaybook(clone.root).read() == Playbook(
        (*CoreContribution.playbook_components, *HINTS)
    )


def test_a_checkout_with_no_playbook_of_its_own_runs_the_default_playbook(clone):
    assert CheckoutPlaybook(clone.root).read() == DefaultPlaybook()


@pytest.mark.parametrize(
    ("declares_project_playbook", "approves_personal_playbook", "runs_default"),
    [(False, False, True), (True, False, False), (False, True, False)],
    ids=["neither", "project-module", "approved-personal-module"],
)
def test_a_checkout_runs_the_default_playbook_only_when_it_declares_nothing(
    clone, declares_project_playbook, approves_personal_playbook, runs_default
):
    if declares_project_playbook:
        clone.declare_project_playbook(HINTS_MODULE)
    if approves_personal_playbook:
        PersonalPlaybook(clone.root).approve(clone.publish(HINTS_MODULE))

    assert CheckoutPlaybook(clone.root).runs_default_playbook is runs_default


# %% the commands


def test_show_personal_prints_the_fetched_blob_id_and_source(
    clone, monkeypatch, capsys
):
    blob_id = clone.publish(HINTS_MODULE)
    monkeypatch.chdir(clone.root)

    status = show_personal()

    assert (status, capsys.readouterr().out) == (
        PersonalPlaybookExitCode.SUCCESS,
        f"{blob_id}\n{TextFile(HINTS_MODULE).read()}",
    )


def test_show_personal_without_a_fetched_module_fails_for_that(clone, monkeypatch):
    monkeypatch.chdir(clone.root)

    assert show_personal() == PersonalPlaybookExitCode.NO_PERSONAL_PLAYBOOK


def test_approve_personal_approves_the_given_blob(clone, monkeypatch):
    blob_id = clone.publish(HINTS_MODULE)
    monkeypatch.chdir(clone.root)

    status = approve_personal(blob_id)

    assert (status, PersonalPlaybook(clone.root).approved_blob_id()) == (
        PersonalPlaybookExitCode.SUCCESS,
        blob_id,
    )


def test_show_personal_prints_the_source_exactly_as_stored(clone, monkeypatch, capsys):
    """
    Leading blank lines are kept, so the owner reads the very blob they approve.
    """
    module = clone.root / "padded_playbook.py"
    TextFile(module).write("\n\n" + TextFile(HINTS_MODULE).read())
    blob_id = clone.publish(module)
    monkeypatch.chdir(clone.root)

    show_personal()

    assert capsys.readouterr().out == f"{blob_id}\n{TextFile(module).read()}"
