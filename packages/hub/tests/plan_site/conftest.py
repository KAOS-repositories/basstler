"""
Fixtures shared by the plan site suites: the dataset's plans built into a site.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from basstler.github.pull_request_state import PullRequestRecord
from basstler.github.repository import PullRequestReference
from basstler.github.states import RestPullRequestState
from basstler.github.tooling_labels import GitHubLabel
from basstler.plan_site.__main__ import RepositorySite
from basstler.plan_site.hub import NotesBranch, SiteAddress
from basstler.shell_configuration import PersonalNotesSetting
from basstler_testing.constants.paths import DatasetLocation
from basstler_testing.constants.site import SiteSampleText
from basstler_testing.executable_stubs import ExecutableStubDirectory
from basstler_testing.plan_site.notes_remote import publish_notes
from basstler_testing.recorded_pull_requests import RecordedPullRequestSource

from .test_build_site import (
    FIRST_PLAN,
    MERGED_PULL_REQUEST,
    NOTES_REPOSITORY,
    OPEN_PULL_REQUEST,
    PLAN_REPOSITORY,
)

# %% recorded pull request state


@pytest.fixture
def home_directory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """
    :return: A directory :meth:`Path.home` answers with on every system; setting
        ``HOME`` does not move it on Windows, which reads ``USERPROFILE``.
    """
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    return tmp_path


@pytest.fixture
def systemctl_log(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """
    :return: Where the stub ``systemctl`` first on ``PATH`` records its calls.
    """
    stubs = ExecutableStubDirectory.create(tmp_path)
    stubs.install("systemctl")
    monkeypatch.setenv("PATH", stubs.ahead_of_inherited_path())
    log = tmp_path / "systemctl.log"
    monkeypatch.setenv("STUB_SYSTEMCTL_LOG", str(log))
    return log


@pytest.fixture
def schtasks_log(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """
    :return: Where the stubs ``schtasks`` and ``powershell`` first on ``PATH`` record
        their calls, in the order they were called.
    """
    stubs = ExecutableStubDirectory.create(tmp_path)
    stubs.install("schtasks")
    stubs.install("powershell")
    monkeypatch.setenv("PATH", stubs.ahead_of_inherited_path())
    log = tmp_path / "schtasks.log"
    monkeypatch.setenv("STUB_SCHTASKS_LOG", str(log))
    monkeypatch.setenv("STUB_POWERSHELL_LOG", str(log))
    return log


@pytest.fixture
def pull_request_source() -> RecordedPullRequestSource:
    """
    The live state of the first plan's pull requests, all but one of which exist.
    """
    return RecordedPullRequestSource(
        records={
            MERGED_PULL_REQUEST: PullRequestRecord(
                state=RestPullRequestState.CLOSED, labels=[GitHubLabel.MERGED.value]
            ),
            OPEN_PULL_REQUEST: PullRequestRecord(
                state=RestPullRequestState.OPEN, draft=True
            ),
        },
        issue_urls={
            PullRequestReference(
                PLAN_REPOSITORY, FIRST_PLAN.tracking_issue
            ): PLAN_REPOSITORY.issue_url(FIRST_PLAN.tracking_issue)
        },
    )


@pytest.fixture
def dataset_remotes(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """
    A directory standing in for GitHub, where the notes repository's notes branch holds
    the dataset's plans.
    """
    remotes = tmp_path_factory.mktemp("remotes")
    publish_notes(
        remotes,
        NOTES_REPOSITORY,
        {
            path.relative_to(DatasetLocation.SITE_PLANS.value): path.read_text(
                encoding="utf-8"
            )
            for path in DatasetLocation.SITE_PLANS.value.rglob("*")
            if path.is_file()
        },
    )
    return remotes


@pytest.fixture
def dataset_notes(
    dataset_remotes: Path, tmp_path_factory: pytest.TempPathFactory
) -> NotesBranch:
    """
    The notes branch :func:`dataset_remotes` published, fetched.
    """
    return NotesBranch.fetch(
        NOTES_REPOSITORY,
        PersonalNotesSetting.BRANCH.default,
        str(dataset_remotes),
        tmp_path_factory.mktemp("scratch"),
    )


@pytest.fixture
def site(
    pull_request_source: RecordedPullRequestSource, dataset_notes: NotesBranch
) -> RepositorySite:
    """
    A site over the dataset's plans directory.
    """
    return RepositorySite(
        address=SiteAddress(SiteSampleText.SITE_URL),
        pull_request_source=pull_request_source,
        notes=dataset_notes,
    )
