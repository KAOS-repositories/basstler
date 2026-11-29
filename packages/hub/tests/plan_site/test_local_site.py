"""
Tests for keeping the locally served site's build current.
"""

from __future__ import annotations

import os
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from basstler.plan_site.local_site import LocalSite, RecordedBuild, SiteBuild
from basstler.text_file import TextFile

# %% a build writing a page


@dataclass
class NumberedBuild(SiteBuild):
    """
    Writes a page naming how many builds ran, or fails with :attr:`failure`.
    """

    failure: str | None = None
    """
    Why the next builds fail, ``None`` when they succeed.
    """

    runs: int = 0
    """
    How many builds ran.
    """

    def build(self, output: Path) -> str | None:
        self.runs += 1
        if self.failure is not None:
            return self.failure
        output.mkdir(parents=True)
        TextFile(output / "index.html").write(f"build {self.runs}")
        return None


@dataclass
class SettableClock:
    """
    A clock a test moves.
    """

    now: datetime = field(default_factory=lambda: datetime(2026, 11, 28, tzinfo=UTC))
    """
    The time it reads.
    """

    def __call__(self) -> datetime:
        """
        Answer :attr:`now`.
        """
        return self.now


@dataclass
class HeldRebuilds:
    """
    Holds each background rebuild until the test runs it.
    """

    held: list[Callable[[], None]] = field(default_factory=list)
    """
    The rebuilds started and not yet run, oldest first.
    """

    def __call__(self, rebuild: Callable[[], None]) -> None:
        """
        Hold *rebuild*.
        """
        self.held.append(rebuild)

    def run(self) -> None:
        """
        Run every held rebuild, oldest first.
        """
        while self.held:
            self.held.pop(0)()


def run_at_once(rebuild: Callable[[], None]) -> None:
    """
    Run *rebuild* before returning, as if the background finished at once.
    """
    rebuild()


def page_of(site: LocalSite) -> str:
    """
    Answer the text of *site*'s current page.
    """
    return TextFile(site.current / "index.html").read()


@pytest.fixture
def numbered_build() -> NumberedBuild:
    """
    A build that succeeds and numbers its pages.
    """
    return NumberedBuild()


@pytest.fixture
def clock() -> SettableClock:
    """
    A clock standing still until the test moves it.
    """
    return SettableClock()


@pytest.fixture
def local_site(
    numbered_build: NumberedBuild, clock: SettableClock, tmp_path: Path
) -> LocalSite:
    """
    A site built by :func:`numbered_build` and timed by :func:`clock`.
    """
    return LocalSite(numbered_build, tmp_path, clock=clock, start_rebuild=run_at_once)


@pytest.fixture
def held_rebuilds() -> HeldRebuilds:
    """
    Background rebuilds held until the test runs them.
    """
    return HeldRebuilds()


@pytest.fixture
def held_site(
    numbered_build: NumberedBuild,
    clock: SettableClock,
    held_rebuilds: HeldRebuilds,
    tmp_path: Path,
) -> LocalSite:
    """
    A site whose background rebuilds wait for :func:`held_rebuilds` to run them.
    """
    return LocalSite(numbered_build, tmp_path, clock=clock, start_rebuild=held_rebuilds)


# %% staleness


def test_the_first_view_builds_the_site(local_site: LocalSite):
    """
    A site never built is built when first viewed.
    """
    local_site.refresh_if_stale()

    assert page_of(local_site) == "build 1"


def test_a_view_within_the_staleness_default_serves_the_same_build(
    local_site: LocalSite, numbered_build: NumberedBuild, clock: SettableClock
):
    """
    A view no later than :attr:`LocalSite.stale_after` builds nothing.
    """
    local_site.refresh_if_stale()
    clock.now += local_site.stale_after
    local_site.refresh_if_stale()

    assert numbered_build.runs == 1


def test_a_view_past_the_staleness_default_rebuilds(
    local_site: LocalSite, clock: SettableClock
):
    """
    A view after :attr:`LocalSite.stale_after` builds anew.
    """
    local_site.refresh_if_stale()
    clock.now += local_site.stale_after + timedelta(seconds=1)
    local_site.refresh_if_stale()

    assert page_of(local_site) == "build 2"


def test_a_refresh_rebuilds_a_fresh_site(local_site: LocalSite):
    """
    A refresh builds anew however recent the build is.
    """
    local_site.refresh_if_stale()
    local_site.refresh()

    assert page_of(local_site) == "build 2"


# %% rebuilding in the background


def test_the_first_view_waits_for_the_first_build(
    held_site: LocalSite, held_rebuilds: HeldRebuilds
):
    """
    With nothing built yet there is nothing to serve, so the first view builds at once.
    """
    held_site.refresh_if_stale()

    assert (page_of(held_site), held_rebuilds.held) == ("build 1", [])


def test_a_stale_view_serves_the_current_build_while_it_rebuilds(
    held_site: LocalSite, held_rebuilds: HeldRebuilds, clock: SettableClock
):
    """
    A view past :attr:`LocalSite.stale_after` is answered from the current build, and
    the new build replaces it once it is done.
    """
    held_site.refresh_if_stale()
    clock.now += held_site.stale_after + timedelta(seconds=1)

    held_site.refresh_if_stale()
    served_while_rebuilding = (page_of(held_site), held_site.rebuilding)
    held_rebuilds.run()

    assert served_while_rebuilding == ("build 1", True)
    assert (page_of(held_site), held_site.rebuilding) == ("build 2", False)


def test_a_refresh_while_rebuilding_starts_no_second_rebuild(
    held_site: LocalSite, held_rebuilds: HeldRebuilds
):
    """
    Views and Refresh presses arriving during a rebuild wait for that one.
    """
    held_site.refresh_if_stale()

    held_site.refresh_in_background()
    held_site.refresh_in_background()

    assert len(held_rebuilds.held) == 1


# %% a failed build


def test_a_failed_build_keeps_the_last_site_and_says_why(
    local_site: LocalSite, numbered_build: NumberedBuild, clock: SettableClock
):
    """
    A failed build keeps serving the last build, with its time, and records why.
    """
    local_site.refresh()
    built_at = clock.now
    clock.now += timedelta(hours=1)
    numbered_build.failure = "GitHub is unreachable"

    local_site.refresh()

    assert (page_of(local_site), local_site.failure, local_site.built_at) == (
        "build 1",
        "GitHub is unreachable",
        built_at,
    )


def test_a_view_after_a_failed_build_waits_to_go_stale_before_building_again(
    local_site: LocalSite, numbered_build: NumberedBuild
):
    """
    A failed build counts as an attempt, so views do not retry it at once.
    """
    numbered_build.failure = "no"

    local_site.refresh_if_stale()
    local_site.refresh_if_stale()

    assert numbered_build.runs == 1


def test_a_successful_build_clears_the_failure(
    local_site: LocalSite, numbered_build: NumberedBuild
):
    """
    A build that succeeds after a failure clears the failure.
    """
    numbered_build.failure = "no"
    local_site.refresh()
    numbered_build.failure = None

    local_site.refresh()

    assert local_site.failure is None


# %% the directories


def test_only_the_current_and_the_previous_build_are_kept(local_site: LocalSite):
    """
    Older builds are removed; the previous one stays for requests still reading it.
    """
    local_site.refresh()
    first = local_site.current
    local_site.refresh()
    second = local_site.current
    local_site.refresh()

    assert (first.exists(), second.exists(), local_site.current.exists()) == (
        False,
        True,
        True,
    )


# %% the build an earlier server left


def test_a_new_server_serves_the_build_an_earlier_one_left(
    local_site: LocalSite,
    numbered_build: NumberedBuild,
    clock: SettableClock,
    tmp_path: Path,
):
    """
    A server started after a restart serves the last build at once, with its time.
    """
    local_site.refresh()
    built_at = clock.now
    clock.now += timedelta(hours=8)
    restarted = LocalSite(numbered_build, tmp_path, clock=clock)

    restarted.resume()

    assert (page_of(restarted), restarted.built_at) == ("build 1", built_at)


def test_building_after_resuming_keeps_the_resumed_build_for_requests_reading_it(
    local_site: LocalSite,
    numbered_build: NumberedBuild,
    clock: SettableClock,
    tmp_path: Path,
):
    """
    The first build of a resumed server goes into a directory of its own.
    """
    local_site.refresh()
    restarted = LocalSite(numbered_build, tmp_path, clock=clock)
    restarted.resume()
    resumed = restarted.current

    restarted.refresh()

    assert (page_of(restarted), resumed.exists()) == ("build 2", True)


def test_a_build_left_unfinished_is_removed_and_not_served(
    numbered_build: NumberedBuild, tmp_path: Path
):
    """
    A build an earlier server never finished is no site to serve.
    """
    unfinished = tmp_path / "build-7"
    unfinished.mkdir()
    site = LocalSite(numbered_build, tmp_path)

    site.resume()

    assert (site.current, unfinished.exists()) == (None, False)


# %% starting


def test_starting_builds_in_the_background(
    held_site: LocalSite, held_rebuilds: HeldRebuilds
):
    """
    A server builds as soon as it starts, without waiting for a view.
    """
    held_site.start()

    assert (held_site.rebuilding, len(held_rebuilds.held)) == (True, 1)


def test_a_first_view_during_the_starting_build_waits_for_it(
    held_site: LocalSite, held_rebuilds: HeldRebuilds, numbered_build: NumberedBuild
):
    """
    With nothing built yet, a view waits for the build starting began instead of
    building a second time.
    """
    held_site.start()
    view = threading.Thread(target=held_site.refresh_if_stale)
    view.start()
    view.join(timeout=0.2)
    waited = view.is_alive()

    held_rebuilds.run()
    view.join(timeout=5)

    assert (waited, view.is_alive(), numbered_build.runs) == (True, False, 1)
    assert page_of(held_site) == "build 1"


@dataclass
class HeldBuild(SiteBuild):
    """
    Writes a page once the test lets it go on, so a test can view while it builds.
    """

    started: threading.Event = field(default_factory=threading.Event)
    """
    Set once a build began.
    """

    released: threading.Event = field(default_factory=threading.Event)
    """
    Set by the test to let the build finish.
    """

    def build(self, output: Path) -> str | None:
        self.started.set()
        self.released.wait()
        output.mkdir(parents=True)
        TextFile(output / "index.html").write("build 1")
        return None


def test_a_first_view_while_the_starting_build_runs_waits_for_it(tmp_path: Path):
    """
    A view after the starting build began, with nothing built yet, waits for that build
    instead of answering that nothing is built.
    """
    build = HeldBuild()
    site = LocalSite(build, tmp_path)
    site.start()
    build.started.wait(timeout=5)
    view = threading.Thread(target=site.refresh_if_stale)
    view.start()
    view.join(timeout=0.2)
    waited = view.is_alive()

    build.released.set()
    view.join(timeout=5)

    assert (waited, view.is_alive(), page_of(site)) == (True, False, "build 1")


# %% a build that raises


@dataclass
class RaisingBuild(SiteBuild):
    """
    Raises :attr:`error` from its first build, as a full disk does, and succeeds after.
    """

    error: OSError = field(default_factory=lambda: OSError("No space left on device"))
    """
    What the first build raises.
    """

    runs: int = 0
    """
    How many builds ran.
    """

    def build(self, output: Path) -> str | None:
        self.runs += 1
        if self.runs == 1:
            raise self.error
        output.mkdir(parents=True)
        TextFile(output / "index.html").write(f"build {self.runs}")
        return None


def test_a_rebuild_that_raises_says_why_and_lets_the_next_refresh_rebuild(
    tmp_path: Path,
):
    """
    A rebuild ended by an error leaves the site able to rebuild, and says what ended
    it.
    """
    build = RaisingBuild()
    site = LocalSite(build, tmp_path, start_rebuild=run_at_once)
    with pytest.raises(OSError):
        site.refresh_in_background()
    failure, rebuilding, idle = site.failure, site.rebuilding, site.idle.is_set()

    site.refresh_in_background()

    assert (failure, rebuilding, idle) == (str(build.error), False, True)
    assert page_of(site) == "build 2"


# %% the record


def test_an_interrupted_record_write_leaves_the_earlier_record(
    local_site: LocalSite, monkeypatch: pytest.MonkeyPatch
):
    """
    A record write cut short, as by a power loss, leaves the earlier record readable.
    """
    local_site.refresh()
    recorded = RecordedBuild.read(local_site.directory)

    def interrupted(*_: object) -> None:
        """
        Stop before the new record replaces the earlier one.
        """
        raise OSError("interrupted")

    monkeypatch.setattr(os, "replace", interrupted)
    with pytest.raises(OSError):
        local_site.refresh()

    assert RecordedBuild.read(local_site.directory) == recorded
