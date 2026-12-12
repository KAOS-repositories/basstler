"""
Paths more than one suite reads: the repository, the dataset, skills and notes.
"""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path

from basstler.locations import PackageLocation, PathEnumeration, ProjectLocation


class RepositoryLocation(PathEnumeration):
    """
    This repository's own parts the suites read: the plugin the hooks and skills ship
    in, and the workflows.

    Found from the package's source tree rather than through
    :class:`basstler.locations.PluginLocation`, so a plugin root set in the environment
    running the suite cannot point the tests at another copy.
    """

    ROOT = PackageLocation.SOURCE_TREE.value
    """
    The repository root.
    """

    TESTS = ROOT / "tests"
    """
    This test suite.
    """

    SCRIPTS = ROOT / "scripts"
    """
    The development scripts, such as the docstring formatter the pre-commit hook runs.
    """

    MARKETPLACE = ROOT / ".claude-plugin" / "marketplace.json"
    """
    The marketplace that lists the plugin and says where it is served from.
    """

    PLUGIN = ROOT / "plugin"
    """
    The Claude Code plugin: its manifest, hooks and skills.
    """

    PLUGIN_MANIFEST = PLUGIN / ".claude-plugin" / "plugin.json"
    """
    The plugin's manifest, the one place the release's version is written.
    """

    HOOKS = PLUGIN / "hooks"
    """
    The shell entry points under test.
    """

    WORKFLOWS = ROOT / ".github" / "workflows"
    """
    The repository's Actions workflows.
    """

    RELEASE_WORKFLOW = WORKFLOWS / "release.yml"
    """
    The workflow that tags a merge commit as a release.
    """

    PUBLISH_WORKFLOW = WORKFLOWS / "publish.yml"
    """
    The workflow that publishes a release's distributions to PyPI.
    """

    TESTS_WORKFLOW = WORKFLOWS / "tests.yml"
    """
    The workflow that lints and tests every pull request and every push to main.
    """

    PLAN_SITE_BUILD_WORKFLOW = WORKFLOWS / "plan-site-build.yml"
    """
    The reusable workflow that builds the plan site and deploys a changed one.
    """

    WINDOWS_SETUP_WORKFLOW = WORKFLOWS / "windows-setup.yml"
    """
    The workflow that runs the personal-notes setup on Windows for a pull request
    changing what the setup runs.
    """

    WINDOWS_TESTS_WORKFLOW = WORKFLOWS / "windows-tests.yml"
    """
    The workflow that runs the suite on Windows, all of it for every push to main.
    """

    WINDOWS_PULL_REQUEST_TESTS_WORKFLOW = WORKFLOWS / "windows-pull-request-tests.yml"
    """
    The workflow that runs on Windows the tests a pull request's changes can affect.
    """

    MAIN_FAILURE_WORKFLOW = WORKFLOWS / "main-failure.yml"
    """
    The workflow that records each run of the tests on main in its failure issue.
    """


class DatasetLocation(PathEnumeration):
    """
    This suite's own test data, next to the tests that read it.
    """

    DIRECTORY = Path(__file__).parents[1] / "dataset"
    """
    The dataset directory itself.
    """

    NOTES_CITING_RETIRED_NAMES = (
        DIRECTORY / "document-references" / "notes-citing-retired-names.md"
    )
    """
    Personal notes written against an older release: moved modules, a source file
    that moved with one, a retired skill and a module that never existed.
    """

    NOTES_CITING_SHIPPED_NAMES = (
        DIRECTORY / "document-references" / "notes-citing-shipped-names.md"
    )
    """
    Personal notes citing only what this release ships, beside names that merely look
    like the package's: a branch, a file under the git directory, another skill.
    """

    WORKFLOW_NAMING_THE_REPOSITORY = (
        DIRECTORY / "package-contract" / "names-the-repository.yml"
    )
    """
    A workflow that names this repository and the package but runs none of its modules.
    """

    WORKFLOW_RUNNING_THE_PACKAGE = (
        DIRECTORY / "package-contract" / "runs-the-package.yml"
    )
    """
    A workflow that runs the package's own entry point.
    """

    REPOSITORIES_WITH_PLANS_FIRST_PAGE = (
        DIRECTORY / "local-site" / "repositories-first-page.json"
    )
    """
    GitHub's first page of the viewer's repositories: one with plans, one without.
    """

    REPOSITORIES_WITH_PLANS_LAST_PAGE = (
        DIRECTORY / "local-site" / "repositories-last-page.json"
    )
    """
    GitHub's last page of the viewer's repositories: one with plans.
    """

    VIEWER_ORGANIZATIONS = DIRECTORY / "local-site" / "viewer-organizations.json"
    """
    GitHub's one page of the organizations the viewer is a member of.
    """

    ORGANIZATION_REPOSITORIES = (
        DIRECTORY / "local-site" / "organization-repositories.json"
    )
    """
    GitHub's one page of an organization's repositories: one with plans, one without.
    """

    ORGANIZATION_REFUSED = DIRECTORY / "local-site" / "organization-refused.json"
    """
    GitHub's answer listing an organization that restricts the viewer's credential.
    """

    SCHEDULED_TASK_RUNNING = DIRECTORY / "local-site" / "scheduled-task-running.csv"
    """
    The Task Scheduler's answer to a query of every property of a task that runs now.
    """

    SCHEDULED_TASK_READY = DIRECTORY / "local-site" / "scheduled-task-ready.csv"
    """
    The Task Scheduler's answer to a query of every property of a task whose last run
    ended.
    """

    CONSOLE_PROGRAM_EXITING = DIRECTORY / "local-site" / "console_program_exiting.py"
    """
    A console program writing to both its standard streams, then exiting with the code
    its first argument names.
    """

    BOOTSTRAP_PLAN = DIRECTORY / "bootstrap-plan.yaml"
    """
    The item-bootstrap fixture plan: two items, a folded note, blank lines between
    items.
    """

    FLUSH_SEQUENCES_PLAN = DIRECTORY / "flush-sequences-plan.yaml"
    """
    :attr:`BOOTSTRAP_PLAN` with every sequence written flush with its key instead of
    indented under it.
    """

    SHARED_IDENTIFIER_PLAN = DIRECTORY / "shared-identifier-plan.yaml"
    """
    A plan whose only wave, track and item all carry the id ``experiment``.
    """

    BOOTSTRAP_ROADMAP = DIRECTORY / "bootstrap-roadmap.md"
    """
    The item-bootstrap fixture plan's roadmap.
    """

    MERGE_NEW_ITEM = DIRECTORY / "merge-new-item.yaml"
    """
    One item block, indented like :attr:`BOOTSTRAP_PLAN`'s items, that one writer adds.
    """

    ROADMAP_WITH_SESSION_RULE = DIRECTORY / "bootstrap-roadmap-session-rule.md"
    """
    :attr:`BOOTSTRAP_ROADMAP` with a rule the saving session added.
    """

    ROADMAP_WITH_CONCURRENT_RULE = DIRECTORY / "bootstrap-roadmap-concurrent-rule.md"
    """
    :attr:`BOOTSTRAP_ROADMAP` with a different rule another writer added meanwhile.
    """

    CONCURRENT_WRITER_HOOK = DIRECTORY / "concurrent-writer-pre-push.sh"
    """
    A pre-push hook that pushes another writer's commit to the notes branch ahead of
    the push it runs for.
    """

    REJECTING_PRE_COMMIT_HOOK = DIRECTORY / "rejecting-pre-commit.sh"
    """
    A pre-commit hook that rejects every commit, as a project's checks do on a branch
    that does not carry their configuration.
    """

    RECORDING_GH = DIRECTORY / "recording-gh.sh"
    """
    A ``gh`` that records each call's arguments, ``GH_TOKEN`` and standard input, and
    fails a workflow run when ``GH_WORKFLOW_RUN_STATUS`` is non-zero.
    """

    PROTECTED_MAIN_HOOK = DIRECTORY / "refuse-main-pre-receive.sh"
    """
    A pre-receive hook that refuses every push updating ``main``, as a protected default
    branch does.
    """

    WORKFLOW_SCOPE_REFUSING_HOOK = DIRECTORY / "refuse-workflow-scope-pre-receive.sh"
    """
    A pre-receive hook that refuses every push as GitHub refuses a token without the
    ``workflow`` scope.
    """

    PUSH_REFUSED_WITHOUT_CREDENTIAL = DIRECTORY / "push-refusals" / "no-credential.txt"
    """
    What git prints when it has no credential to push to GitHub over HTTPS.
    """

    PUSH_DECLINED = DIRECTORY / "push-refusals" / "declined.txt"
    """
    What git prints when a push is declined for a reason it does not name.
    """

    PULL_REQUEST_DATA_KEYED_BY_NUMBER = DIRECTORY / "pr-data-keyed-by-number.json"
    """
    A ``pr_data.json`` missing its repository level: one pull request keyed by its
    number alone.
    """

    PLAN_SITE_RUNS_SUCCEEDED = DIRECTORY / "plan-site-runs-succeeded.json"
    """
    A site repository's run listing whose latest plan-site run succeeded.
    """

    PLAN_SITE_DISPATCH_RUNS_SUCCEEDED = (
        DIRECTORY / "plan-site-dispatch-runs-succeeded.json"
    )
    """
    A notes repository's run listing whose latest dispatch run succeeded.
    """

    PLAN_SITE_DISPATCH_RUNS_FAILED = DIRECTORY / "plan-site-dispatch-runs-failed.json"
    """
    A notes repository's run listing whose latest dispatch run failed after an earlier
    one succeeded.
    """

    PLAN_SITE_DISPATCH_RUNS_NEVER_SUCCEEDED = (
        DIRECTORY / "plan-site-dispatch-runs-never-succeeded.json"
    )
    """
    A notes repository's run listing in which no dispatch run succeeded.
    """

    PLAN_SITE_TOKEN_STORED_BEFORE_FAILURE = (
        DIRECTORY / "plan-site-token-stored-before-failure.json"
    )
    """
    A notes repository's token secret, set before its recorded failed dispatch run.
    """

    PLAN_SITE_TOKEN_STORED_AFTER_FAILURE = (
        DIRECTORY / "plan-site-token-stored-after-failure.json"
    )
    """
    A notes repository's token secret, set after its recorded failed dispatch run.
    """

    PLAN_SITE_READ_TOKEN_STORED = DIRECTORY / "plan-site-read-token-stored.json"
    """
    A site repository's notes token secret, as stored.
    """

    WORKFLOW_RUNS_NONE = DIRECTORY / "workflow-runs-none.json"
    """
    A run listing with no runs at all.
    """

    REPOSITORY_FORK = DIRECTORY / "repository-fork.json"
    """
    A repository's REST response for a fork.
    """

    REPOSITORY_NOT_FORK = DIRECTORY / "repository-not-fork.json"
    """
    A repository's REST response for a public repository that is not a fork.
    """

    SESSION_PROXY_REFUSAL = DIRECTORY / "session-proxy-refusal.json"
    """
    What a Claude Code cloud session's proxy answers, in GitHub's place, for a
    repository not attached to the session.
    """

    REPOSITORY_PRIVATE = DIRECTORY / "repository-private.json"
    """
    A repository's REST response for a private repository that is not a fork.
    """

    REPOSITORY_TRUNK_DEFAULT_BRANCH = DIRECTORY / "repository-trunk-default-branch.json"
    """
    A repository's REST response for one whose default branch is not ``main``.
    """

    TRANSCRIPT_REVIEW_RUN = DIRECTORY / "session-transcript" / "review-run.jsonl"
    """
    A session transcript, as Claude Code writes it, that pushed its work and ran
    ``/code-review medium --fix 143``.
    """

    TRANSCRIPT_REVIEW_NOT_RUN = (
        DIRECTORY / "session-transcript" / "review-not-run.jsonl"
    )
    """
    A session transcript that pushed its work and ran other skills, a review of another
    pull request among them, but not the review of pull request 143.
    """

    MAIN_FAILURE_OPEN_ISSUE = DIRECTORY / "main-failure" / "open-issue.json"
    """
    The open issue reporting main's failing tests, as the issues API lists it.
    """

    MAIN_FAILURE_OPENED_ISSUE = DIRECTORY / "main-failure" / "opened-issue.json"
    """
    The issue reporting main's failing tests, as GitHub answers its opening.
    """

    PLAN_TRACKING_OPENED_ISSUE = DIRECTORY / "plan-tracking" / "opened-issue.json"
    """
    A plan's tracking issue, as GitHub answers its opening.
    """

    PLAN_TRACKING_OPEN_ISSUES = DIRECTORY / "plan-tracking" / "open-issues.json"
    """
    The open tracking issues of two plans, as the issues API lists them: one of
    ``another-plan`` and one of ``test-plan``.
    """

    MAIN_FAILURE_RUN_JOBS = DIRECTORY / "main-failure" / "failed-run-jobs.json"
    """
    The jobs of a failed run of the tests: one failed, one timed out, two passed.
    """

    SESSION_PULL_REQUEST = DIRECTORY / "session-pull-request.json"
    """
    The REST response for an open pull request opened from the branch a session works on.
    """

    TURN_AWAITING_SUBAGENT = (
        DIRECTORY / "stop-hook-input" / "awaiting-background-review.json"
    )
    """
    The input of a ``Stop`` hook whose turn ends while a code review runs in the
    background.
    """

    TURN_AWAITING_NO_SUBAGENT = DIRECTORY / "stop-hook-input" / "nothing-running.json"
    """
    The input of a ``Stop`` hook whose turn ends with only a shell command running.
    """

    MERGE_WORKFLOW_PULL_REQUEST = DIRECTORY / "merge-workflow-pull-request.json"
    """
    The REST response for the pull request proposing the plan site's merge workflow.
    """

    STALE_MERGE_WORKFLOW = DIRECTORY / "plan-site-merge-workflow-closed-only.yml"
    """
    The plan site's merge workflow as an earlier release wrote it, starting the build
    only when a pull request closes.
    """

    PULL_REQUEST_REFUSED = DIRECTORY / "pull-request-refused.json"
    """
    GitHub's answer refusing to open a pull request for a token without the right.
    """

    PROMOTION_SUMMARIES = DIRECTORY / "promotion-summaries.json"
    """
    What a session writes for the upstream pull requests of the two-branch stack: points
    and a title for the parent, nothing for the child.
    """

    DESCRIPTION_WITH_PROMOTION_PROSE = DIRECTORY / "description-with-promotion-prose.md"
    """
    A fork pull request description whose own prose has a heading starting like the
    promotion heading, followed by a sentence and a code fence.
    """

    PLAN_WITH_LANDED_ITEMS = DIRECTORY / "plan-with-landed-items.yaml"
    """
    A plan with a tracking issue and three items: one landed, one in progress that
    depends on it, and one not started that depends on both.
    """

    PLAN_ALL_LANDED = DIRECTORY / "plan-all-landed.yaml"
    """
    A plan every item of which has landed.
    """

    ROADMAP_OF_STANDING_RULES = DIRECTORY / "roadmap-of-standing-rules.md"
    """
    A roadmap in the shape the limits accept, whose last entry wraps onto a second line.
    """

    ROADMAP_WITH_DATED_SECTION = DIRECTORY / "roadmap-with-dated-section.md"
    """
    A roadmap a session appended a dated section to.
    """

    PULL_REQUESTS_BY_BRANCH = DIRECTORY / "pull-requests-by-branch.json"
    """
    A recorded pull request listing, one pull request for each
    :class:`ProgressBranch` that has one.
    """

    HANDOVER = DIRECTORY / "handover"
    """
    A plan handover: two plans, one depending on the other's item, the progress notes
    of their items' branches and the repository's rules, laid out as
    :class:`basstler.plan.locations.PlanHandoverLocation` names them.
    """

    UNRELATED_PROGRESS_NOTE = DIRECTORY / "handover-notes" / "unrelated-branch.md"
    """
    The progress note of a branch no plan of :attr:`HANDOVER` tracks.
    """

    PLANS = DIRECTORY / "plans"
    """
    A plans directory the cross-plan reference tests resolve against: one subdirectory
    per fixture plan.
    """

    DEFERRED_DEPENDENCY_PLANS = DIRECTORY / "deferred-dependency-plans"
    """
    A plans directory whose two plans each defer an item that items of both plans
    depend on.
    """

    BASH_PATH_SCRIPT = DIRECTORY / "bash-path.sh"
    """
    Prints a path as the bash running it writes it.
    """

    STUBS = DIRECTORY / "stubs"
    """
    Executables copied onto a scratch ``PATH`` to stand in for a real ``gh``, ``curl`` or
    hook script.
    """

    DISPATCH_CHECK_NEEDS_SETUP_STUB = STUBS / "dispatch_check_needs_setup.py"
    """
    A module standing in for :mod:`basstler.plan_site.dispatch_check`, reporting a
    dispatch that needs setup.
    """

    DISPATCH_CHECK_WITH_OTHER_REPOSITORY_STUB = (
        STUBS / "dispatch_check_with_other_repository.py"
    )
    """
    A module standing in for :mod:`basstler.plan_site.dispatch_check`, reporting a
    dispatch that starts the build and a second repository that does not.
    """

    BUILD_START_STUB = STUBS / "build_start_prints_its_name.py"
    """
    A module standing in for :mod:`basstler.plan_site.build_start`, printing its name.
    """

    GIT_IDENTITY_OF_A_COLLEAGUE_STUB = STUBS / "git_identity_of_a_colleague.py"
    """
    A module standing in for :mod:`basstler.personal_notes.git_identity`, printing the
    identity path of a colleague who does not own the notes repository.
    """

    BUILD_START_NEEDS_ACCESS_STUB = STUBS / "build_start_needs_access.py"
    """
    A module standing in for :mod:`basstler.plan_site.build_start`, saying this session
    cannot start the build yet.
    """

    BUILD_START_NEEDS_ACCESS_WINDOWS_LINES_STUB = (
        STUBS / "build_start_needs_access_windows_lines.py"
    )
    """
    :attr:`BUILD_START_NEEDS_ACCESS_STUB` with its lines ending in a carriage return and
    a line feed, as Python writes them on Windows.
    """

    BUILD_START_HAS_ACCESS_STUB = STUBS / "build_start_has_access.py"
    """
    A module standing in for :mod:`basstler.plan_site.build_start`, saying nothing: the
    session can start the build.
    """

    FAILING_CHECK_SETUP_STUB = STUBS / "check_setup_fails.sh"
    """
    A script standing in for check-setup.sh, failing before it prints a report.
    """

    INTERPRETER_LOGGING_ITS_RUNS_STUB = STUBS / "interpreter_logging_its_runs.sh"
    """
    A script standing in for the package environment's interpreter, logging each run
    before handing it on.
    """

    MERGE_WORKFLOW_REFRESH_STUB = STUBS / "merge_workflow_refresh_from_environment.py"
    """
    A module standing in for :mod:`basstler.plan_site.merge_workflow_refresh`'s command,
    printing what the environment says.
    """

    LOCAL_COMMANDS_STUB = STUBS / "local_commands_from_environment.py"
    """
    A module standing in for :mod:`basstler.plan_site.local_commands`' commands,
    printing what the environment says.
    """

    MERGE_WORKFLOW_REFRESH_OUTPUT = DIRECTORY / "merge-workflow-refresh-output.txt"
    """
    What the real command prints once it proposed the current merge workflow.
    """

    PULL_REQUEST_SOURCE_RECORDING = STUBS / "pull_request_source_from_recording.py"
    """
    A module standing in for the empty :mod:`basstler.github` package module, so a pull
    request source built from the environment reads pull requests from a recording.
    """

    IN_PROGRESS_ITEM_MERGED = DIRECTORY / "pull-requests-in-progress-item-merged.json"
    """
    A recording in which the in-progress item of :attr:`PLAN_WITH_LANDED_ITEMS` has merged.
    """

    NOTES_ACCESS_STUB = STUBS / "notes_access_prints_its_name.py"
    """
    A module standing in for :mod:`basstler.personal_notes.access`, printing its name as
    the missing access.
    """

    NOTES_ACCESS_REACHED_STUB = STUBS / "notes_access_has_access.py"
    """
    A module standing in for :mod:`basstler.personal_notes.access`, saying nothing: the
    session reaches the notes repository.
    """

    REVIEW_TRIAGE = DIRECTORY / "review-triage"
    """
    The file versions, descriptions and pull request the review triage is tested on.
    """

    UPSTREAM_REVIEW_RESPONSES = DIRECTORY / "upstream-review-responses"
    """
    The recorded GraphQL responses the upstream review reader is replayed against.
    """

    ISSUES_UPDATED_SINCE = DIRECTORY / "review-comments" / "issues_updated_since.json"
    """
    The issues and pull requests the recorded upstream lists as updated since its last
    review-comment collection, as ``gh api --slurp`` pages them.
    """

    BRIEF_PLAN = DIRECTORY / "brief-plan.yaml"
    """
    A plan whose one item depends on a merged item, a draft item and an item of
    another plan.
    """

    BRIEF_ROADMAP = DIRECTORY / "brief-roadmap.md"
    """
    The standing rules of :attr:`BRIEF_PLAN`, one of them wrapped across two lines.
    """

    UNREADABLE_ITEM_SOURCES = DIRECTORY / "item-sources" / "unreadable-sources.yaml"
    """
    Entries of an item's ``sources`` that are no CSL item of a web page, each under what
    is wrong with it.
    """

    PLAN_CITING_SOURCES = DIRECTORY / "item-sources" / "plan-citing-sources.yaml"
    """
    A plan whose first item lists CSL items as its sources, each opening with ``- id:``
    as an item does.
    """

    REPOSITORY_RULES = DIRECTORY / "repository-rules.yaml"
    """
    A repository's plan rules file holding two rules.
    """

    REPOSITORY_RULES_IMPORT = DIRECTORY / "repository-rules-import.yaml"
    """
    Rules to import into :attr:`REPOSITORY_RULES`: one rewording a rule it holds, one
    new.
    """

    REPOSITORY_RULES_DUPLICATE_IDENTIFIER = (
        DIRECTORY / "repository-rules-duplicate-identifier.yaml"
    )
    """
    A rules file in which two rules share an id.
    """

    SITE_PLANS = DIRECTORY / "site-plans"
    """
    A ``plans`` directory as the notes branch carries it: two valid plans, one whose
    manifest fails validation, and the generated directory that holds no plan.
    """

    SITE_PLANS_OLD_EXPERIMENT = DIRECTORY / "site-plans-old-experiment"
    """
    A ``plans`` directory holding a plan whose item writes ``experiment: true``, and a
    valid plan whose item depends on that item.
    """

    SITE_PRIVATE_PLANS = DIRECTORY / "site-private-plans"
    """
    A ``plans`` directory holding one plan that only a private repository keeps.
    """

    ACTIONS_BUDGET = DIRECTORY / "actions-budget"
    """
    A budget manifest and one small workflow per rule it holds a workflow to.
    """

    ACTIONS_BUDGET_WORKFLOWS = ACTIONS_BUDGET / "workflows"
    """
    The workflows the dataset's manifest declares, each breaking the rule its name says.
    """

    INSTALLED_DISTRIBUTIONS = DIRECTORY / "installed-distributions"
    """
    A directory that reads as installed distributions once it is on ``sys.path``, holding one
    whose name is spelled with every separator a distribution name may use.
    """

    UNINSTALLED_PROJECT = DIRECTORY / "uninstalled-project" / "pyproject.toml"
    """
    The metadata of a project no environment has installed, declaring no dependencies.
    """

    PARTLY_INSTALLED_PROJECT = DIRECTORY / "partly-installed-project" / "pyproject.toml"
    """
    A project declaring one dependency that is installed, then one that cannot be.
    """

    PLAN = DIRECTORY / "plan.yaml"
    """
    A minimal plan the plan site builds.
    """

    PLAN_WITH_UNDECLARED_FOCUS = DIRECTORY / "plan-with-undeclared-focus.yaml"
    """
    :attr:`PLAN`, serving a focus area no policy of the dataset declares.
    """

    ROADMAP = DIRECTORY / "roadmap.md"
    """
    The roadmap saved beside :attr:`PLAN`.
    """

    PLAN_WITH_UNKNOWN_STATUS = DIRECTORY / "plan-with-unknown-status.yaml"
    """
    The same plan, its item's status one the schema does not define.
    """

    STACK_CONFIGURATION = DIRECTORY / "stack-configuration"
    """
    Shipped defaults and a project's own stack settings, for layering one over the other.
    """

    SCRATCH_FORK_STACK_CONFIGURATION = STACK_CONFIGURATION / "scratch-fork.toml"
    """
    The stack settings a scratch fork checkout commits, naming the upstream its tests
    stand up.
    """

    COMMITTED_DEFAULT_STACK_CONFIGURATION = (
        STACK_CONFIGURATION / "committed-default.toml"
    )
    """
    A project's committed settings naming every default, beneath a personal-notes
    override.
    """

    SET_UP_CHECKOUT = DIRECTORY / "set-up-checkout"
    """
    A committed tree of everything ``check-setup.sh`` requires of the basstler checkout a
    plugin runs from, copied over a scratch checkout rather than written out file by file.

    Its plugin files stand in for the real ones: the ``tooling_files`` check tests only that
    each path exists, so nothing there is ever run.
    """

    SET_UP_PROJECT = DIRECTORY / "set-up-project"
    """
    A committed tree of everything ``check-setup.sh`` requires of a set-up project, copied
    over a scratch project root.
    """


class RecordedCommitChecks(PathEnumeration):
    """
    The check-run listings and combined statuses the API answers for one commit, as
    recorded.
    """

    DIRECTORY = DatasetLocation.DIRECTORY / "commit-checks"
    """
    The directory holding them.
    """

    ONE_CHECK_RUN_FAILING = DIRECTORY / "check-runs-one-failing.json"
    """
    Three check runs: ``pytest`` failed, ``lint`` passed, ``docs`` is still running.
    """

    ONE_CHECK_RUN_RUNNING = DIRECTORY / "check-runs-one-running.json"
    """
    Two check runs: ``pytest`` is queued and ``lint`` passed.
    """

    EVERY_CHECK_RUN_FINISHED = DIRECTORY / "check-runs-all-finished.json"
    """
    Three finished check runs, ending in success, skipped and neutral.
    """

    NO_CHECK_RUNS = DIRECTORY / "check-runs-none.json"
    """
    A listing with no check runs in it.
    """

    NO_STATUSES = DIRECTORY / "status-none.json"
    """
    A combined status no integration reported to.
    """

    ONE_STATUS_ERRORING = DIRECTORY / "status-one-erroring.json"
    """
    Two statuses: ``legacy-ci`` errored and ``coverage`` succeeded.
    """


class RecordedRankedWorkAnswer(PathEnumeration):
    """
    What GitHub answers the reads the ranking of what to work on next needs, as recorded.
    """

    DIRECTORY = DatasetLocation.DIRECTORY / "ranked-work"
    """
    The directory holding them.
    """

    OPEN_PULL_REQUEST_THREADS_FIRST_PAGE = (
        DIRECTORY / "open-pull-request-threads-first-page.json"
    )
    """
    The first page of a repository's open pull requests: #11, two of whose three review
    threads are not resolved.
    """

    OPEN_PULL_REQUEST_THREADS_LAST_PAGE = (
        DIRECTORY / "open-pull-request-threads-last-page.json"
    )
    """
    The last page: #12, whose one review thread is resolved.
    """

    OPEN_PULL_REQUEST_THREADS_REFUSED = (
        DIRECTORY / "open-pull-request-threads-refused.json"
    )
    """
    GraphQL refusing the listing of a repository's open pull requests.
    """

    OPEN_ISSUES = DIRECTORY / "open-issues.json"
    """
    A repository's open issues: #31 and #32 someone else opened, #32 assigned; #33 the
    owner opened; #34 a pull request.
    """

    AUTHENTICATED_ACCOUNT = DIRECTORY / "authenticated-account.json"
    """
    The account the credential belongs to: the owner who opened #33 and is assigned #32.
    """


class SkillDirectory(PathEnumeration):
    """
    The skills the suites read, relative to the plugin root.

    Claude Code finds a skill by its path, so the path *is* the interface, and the package
    does not name it.
    """

    DIRECTORY = Path("skills")
    """
    The directory holding every skill.
    """

    STACKED_PULL_REQUEST_MAINTENANCE = DIRECTORY / "stacked-pr-maintenance"
    """
    The maintenance pass's own instructions.
    """

    PLAN_CREATE = DIRECTORY / "plan-create"
    """
    The skill that creates a plan, beside the schema reference and the worked example.
    """

    PLAN_ITEM_KICKOFF = DIRECTORY / "plan-item-kickoff"
    """
    The instructions a kickoff run follows.
    """

    PLAN_ITEM_RESOLVE = DIRECTORY / "plan-item-resolve"
    """
    The instructions a plan item's resolve run adds to :attr:`PULL_REQUEST_RESOLVE`.
    """

    PULL_REQUEST_RESOLVE = DIRECTORY / "pull-request-resolve"
    """
    The instructions a resolve run follows.
    """

    UPSTREAM_REVIEWS = DIRECTORY / "upstream-reviews"
    """
    The instructions for reading a branch's upstream review threads.
    """

    SETUP_PERSONAL_NOTES = DIRECTORY / "setup-personal-notes"
    """
    The one-time setup, which works through check-setup.sh's rows.
    """

    RUNNING_COMMANDS_DOCUMENT = DIRECTORY / "running-commands.md"
    """
    How every skill runs its commands, which each skill's instructions link.
    """

    PULL_REQUEST_RULES_DOCUMENT = DIRECTORY / "pull-request-rules.md"
    """
    The rules a skill acting on pull requests links, so they hold only while it runs.
    """

    MANIFEST_STALENESS_DOCUMENT = PLAN_CREATE / "manifest-staleness.md"
    """
    The rule every skill that writes plan data cites: when to write the manifest.
    """

    @classmethod
    def skills(cls) -> tuple[SkillDirectory, ...]:
        """
        :return: Every member that is a skill's own directory.
        """
        return tuple(
            member
            for member in cls
            if member.parent == cls.DIRECTORY.value and not member.suffix
        )


class SkillFile(StrEnum):
    """
    The files every skill directory carries.
    """

    INSTRUCTIONS = "SKILL.md"
    """
    The instructions Claude Code loads the skill from.
    """


class PersonalNotesPath(PathEnumeration):
    """
    The files the shell hooks read from the personal-notes branch or write into a clone,
    relative to the project root, that the package itself does not name.
    """

    LOCAL_INSTRUCTIONS = Path("CLAUDE.local.md")
    """
    The clone's private instructions, which the session start writes and save-plan.sh
    reads a plan out of.
    """

    PULL_REQUEST_PROGRESS = ProjectLocation.PERSONAL_NOTES / "pr-progress"
    """
    The directory holding each pull request branch's progress notes, by branch name.
    """

    SETTINGS_ON_NOTES_BRANCH = ProjectLocation.PERSONAL_NOTES / "settings.local.json"
    """
    The Claude Code settings the branch carries.
    """

    LOCAL_SETTINGS = ProjectLocation.CLAUDE_CODE_DIRECTORY / "settings.local.json"
    """
    Where those settings are synced to in the clone - the file Claude Code itself reads,
    and writes its own permission grants into.
    """

    BRANCH_INDEX = ProjectLocation.PLAN_BRANCH_INDEX
    """
    The generated reverse index mapping an item's branch to the plan tracking it.
    """


class AddressSnippet(PathEnumeration):
    """
    Python sources the address check reads.
    """

    DIRECTORY = DatasetLocation.DIRECTORY / "address-building"
    """
    The directory holding them.
    """

    HAND_BUILT = DIRECTORY / "hand-built-addresses.py"
    """
    A REST path and a page each appended to a repository's address by hand.
    """

    FROM_THEIR_CLASS = DIRECTORY / "addresses-from-their-class.py"
    """
    An address the repository builds, and a repository's name in a sentence.
    """


class PatternSnippet(PathEnumeration):
    """
    Python sources the pattern check reads.
    """

    DIRECTORY = DatasetLocation.DIRECTORY / "regular-expressions"
    """
    The directory holding them.
    """

    HAND_WRITTEN = DIRECTORY / "hand-written-patterns.py"
    """
    A pattern compiled from text, and one passed as text to a function imported by name.
    """

    FROM_NAMED_PARTS = DIRECTORY / "patterns-from-named-parts.py"
    """
    A pattern built from a named part, annotated with the pattern type of ``re``.
    """

    ALIASED_MODULE = DIRECTORY / "aliased-module.py"
    """
    A pattern text passed to a function of ``re``, through the module's other name.
    """

    ALIASED_FUNCTION = DIRECTORY / "function-imported-under-another-name.py"
    """
    A pattern compiled by a function imported from ``re`` under another name.
    """

    SAME_NAMES = DIRECTORY / "functions-of-the-same-names.py"
    """
    Functions named as the ones of ``re``, and the builtin ``compile``, none of which
    take a pattern.
    """


class ProseSnippet(PathEnumeration):
    """
    Python sources the prose length check measures.
    """

    DIRECTORY = DatasetLocation.DIRECTORY / "prose-length"
    """
    The directory holding them.
    """

    OVERLONG_MODULE_DOCSTRING = DIRECTORY / "overlong-module-docstring.py"
    """
    A module docstring of five prose lines.
    """

    FIELDS_AND_LITERAL_BLOCKS = DIRECTORY / "fields-and-literal-blocks.py"
    """
    A function docstring of two prose lines, a literal block and a field list.
    """

    DOCSTRING_EXAMPLES = DIRECTORY / "docstring-examples.py"
    """
    A module whose docstring holds a summary and two examples, one with output.
    """

    OVERLONG_ATTRIBUTE_DOCSTRING = DIRECTORY / "overlong-attribute-docstring.py"
    """
    A class whose attribute docstring holds five prose lines.
    """

    COMMENT_BLOCKS = DIRECTORY / "comment-blocks.py"
    """
    A section header above a three-line comment block, a trailing comment, and a
    four-line comment block.
    """


class DocstringSnippet(PathEnumeration):
    """
    Python sources the missing docstring check reads.
    """

    DIRECTORY = DatasetLocation.DIRECTORY / "missing-docstrings"
    """
    The directory holding them.
    """

    UNDOCUMENTED_DEFINITIONS = DIRECTORY / "undocumented-definitions.py"
    """
    A documented module whose class leaves a field, an override of an implemented
    method and a new method undocumented, and implements an abstract method without a
    docstring.
    """

    UNIMPORTABLE_DEFINITIONS = DIRECTORY / "unimportable-definitions.py"
    """
    A documented module that raises on import, leaving a method and a function
    undocumented.
    """

    NO_MODULE_DOCSTRING = DIRECTORY / "no-module-docstring.py"
    """
    A module without a docstring holding one documented function.
    """

    DOCUMENTED_MODULE = DIRECTORY / "documented-module.py"
    """
    A module breaking no rule a checker enforces.
    """


class RuleSectionsFile(PathEnumeration):
    """
    The sections the ``AGENTS.md`` generation tests render, and what they render to.
    """

    DIRECTORY = DatasetLocation.DIRECTORY / "code_rules"
    """
    The directory holding them.
    """

    EXPECTED_TEXT = DIRECTORY / "rule-sections.md"
    """
    The text of the sections in ``rule_sections.py``, with placeholders for the module's
    path and the commands' invocations.
    """


class GitHubCommandLinePostSnippet(PathEnumeration):
    """
    Source files the check for posts through GitHub's command line reads.
    """

    DIRECTORY = DatasetLocation.DIRECTORY / "github-command-line-post"
    """
    The directory holding them.
    """

    POSTING_COMMANDS = DIRECTORY / "posting-commands.py"
    """
    Command lines commenting, opening an issue and reviewing, marked as violations.
    """

    READING_COMMANDS = DIRECTORY / "reading-commands.py"
    """
    Command lines that read issues and pull requests, and the words of a subcommand out
    of order.
    """


class BashByNameSnippet(PathEnumeration):
    """
    Source files the check for bash started by its name reads.
    """

    DIRECTORY = DatasetLocation.DIRECTORY / "bash-by-name"
    """
    The directory holding them.
    """

    SUBPROCESS_CALL = DIRECTORY / "subprocess-call.py"
    """
    A :mod:`subprocess` call running bash by its name, marked as a violation.
    """

    RETURNED_COMMAND = DIRECTORY / "returned-command.py"
    """
    A function returning a command line that runs bash by its name, marked as a
    violation.
    """

    LOCATED_BASH = DIRECTORY / "located-bash.py"
    """
    A run of the located bash, and a tuple of names starting with bash that is no
    command.
    """

    IMPORTED_SUBPROCESS = DIRECTORY / "imported-subprocess.py"
    """
    Two calls running bash by its name through :mod:`subprocess` imported under other
    names, marked as violations.
    """


class CodeModificationSnippet(PathEnumeration):
    """
    Source files the code modification tests change.
    """

    DIRECTORY = DatasetLocation.DIRECTORY / "code-modification"
    """
    The directory holding them.
    """

    TWO_CALLS = DIRECTORY / "two-calls.py"
    """
    A call of :func:`abs` and a call of :func:`round`.
    """

    TWO_CALLS_FIRST_RENAMED = DIRECTORY / "two-calls-first-renamed.py"
    """
    :attr:`TWO_CALLS` with :func:`float` called in place of :func:`abs`.
    """

    BODY = DIRECTORY / "body.py.txt"
    """
    A module of a docstring, an assignment with a string below it, two statements on one
    line and a compound statement.
    """

    IMPORTS = DIRECTORY / "imports.py.txt"
    """
    A module that imports :mod:`os` and calls nothing from it but :data:`os.name`.
    """

    IMPORTS_WITH_TEXT_FILE = DIRECTORY / "imports-with-text-file.py.txt"
    """
    :attr:`IMPORTS` with :class:`~basstler.text_file.TextFile` imported after
    :mod:`os`.
    """

    IMPORTS_OF_TEXT_FILE_MODULE = DIRECTORY / "imports-of-text-file-module.py.txt"
    """
    A module that imports :data:`~basstler.text_file.UTF_8` and nothing else from
    :mod:`basstler.text_file`.
    """

    IMPORTS_OF_TEXT_FILE_MODULE_MERGED = (
        DIRECTORY / "imports-of-text-file-module-merged.py.txt"
    )
    """
    :attr:`IMPORTS_OF_TEXT_FILE_MODULE` with :class:`~basstler.text_file.TextFile`
    imported in the same statement.
    """

    NESTED_AND_ADJACENT_CALLS = DIRECTORY / "nested-and-adjacent-calls.py"
    """
    A call of :func:`round` inside a call of :func:`abs`, and a call of :func:`len`
    next to them.
    """

    PRINT_CALL = DIRECTORY / "print-call.py"
    """
    One call of :func:`print`.
    """

    CALLED_NAMES = DIRECTORY / "called-names.py"
    """
    Calls of a name, an attribute, a subscript and the result of another call.
    """

    EXPRESSIONS = DIRECTORY / "expressions.py"
    """
    A tuple of constants followed by a variable and a formatted string.
    """

    CALL_ARGUMENTS = DIRECTORY / "call-arguments.py"
    """
    Calls without arguments, with one argument, and with a trailing comma.
    """

    CALL_ARGUMENTS_WITH_CHECK = DIRECTORY / "call-arguments-with-check.py"
    """
    :attr:`CALL_ARGUMENTS` with ``check=True`` passed to every call.
    """


class TextFileSnippet(PathEnumeration):
    """
    Text files the UTF-8 text file tests read.
    """

    DIRECTORY = DatasetLocation.DIRECTORY / "text-file"
    """
    The directory holding them.
    """

    NON_ASCII = DIRECTORY / "non-ascii.txt"
    """
    One line of text no single-byte code page encodes.
    """


class RelocationTree(PathEnumeration):
    """
    Source trees the module relocation tests move modules in.
    """

    DIRECTORY = CodeModificationSnippet.DIRECTORY / "relocation"
    """
    The directory holding them.
    """

    BEFORE = DIRECTORY / "before"
    """
    A package whose tests import a helper of the package and a sibling of their own.
    """

    HELPER_MOVED = DIRECTORY / "after-helper-moved"
    """
    :attr:`BEFORE` with the helper moved to ``support/shared``.
    """

    TESTS_MOVED = DIRECTORY / "after-tests-moved"
    """
    :attr:`BEFORE` with the tests moved to ``elsewhere/tests``.
    """

    DOTTED_IMPORT = DIRECTORY / "before-dotted-import"
    """
    A module importing a helper by its dotted name, without an alias.
    """


class RuleFixExample(PathEnumeration):
    """
    The examples every fix is tested on.
    """

    DIRECTORY = DatasetLocation.DIRECTORY / "rule-fixes"
    """
    A directory for each fixable checker, named after its class, holding one directory
    per example with a :class:`RuleFixExampleFile` of each kind.
    """


class RuleFixExampleFile(StrEnum):
    """
    The files of one example of a fix.
    """

    BEFORE = "before.py"
    """
    The code breaking the rule.
    """

    AFTER = "after.py"
    """
    The same code once fixed, exactly as the fix writes it.
    """


class PlaybookSnippet(PathEnumeration):
    """
    Projects' playbook modules and a plugin built from a playbook.
    """

    DIRECTORY = DatasetLocation.DIRECTORY / "playbook"
    """
    The snippets' directory.
    """

    DECLARED = DIRECTORY / "declared"
    """
    A project whose playbook module declares a playbook of basstler-core alone.
    """

    EMPTY = DIRECTORY / "empty"
    """
    A project whose playbook module declares a playbook with no components.
    """

    FEATURE_HINTS = DIRECTORY / "feature-hints"
    """
    A project whose playbook module declares two feature hints and nothing else.
    """

    UNDECLARED = DIRECTORY / "undeclared"
    """
    A project whose playbook module assigns something other than a playbook.
    """

    MAXIMUM_REVIEW = DIRECTORY / "maximum-review"
    """
    A project whose playbook module declares only a kickoff review that may run at
    maximum effort.
    """

    PLUGIN = DIRECTORY / "plugin"
    """
    A plugin shipping a declared skill's instructions, a skill nothing
    declares, a directory that is no skill, and the hook registrations of a
    session-start hook and a shell-tool hook.
    """

    STALE_PLUGIN = DIRECTORY / "stale-plugin"
    """
    A plugin whose declared skill's instructions carry an outdated frontmatter and
    title above the body of :attr:`PLUGIN`'s.
    """

    BODY_ONLY_PLUGIN = DIRECTORY / "body-only-plugin"
    """
    A plugin whose declared skill's instructions hold only the body of :attr:`PLUGIN`'s,
    as a new skill's do before its first build.
    """

    EXTENDING_PLUGIN = DIRECTORY / "extending-plugin"
    """
    A plugin shipping a skill divided into two steps, the skills extending it and the
    documents of the parts they mix in.
    """


class TextFileUsageSnippet(PathEnumeration):
    """
    Source files the check for text read or written without a text file reads.
    """

    DIRECTORY = DatasetLocation.DIRECTORY / "text-file-usage"
    """
    The directory holding them.
    """

    PATH_TEXT_CALLS = DIRECTORY / "path-text-calls.py"
    """
    Four reads and writes of a path's text, one per line from line 10: each as UTF-8
    and in the locale encoding.
    """

    KEPT_CALLS = DIRECTORY / "kept-calls.py"
    """
    Reads and writes a text file cannot do: another encoding, error handling and
    newline translation, and a read of bytes.
    """


class LocaleEncodingSnippet(PathEnumeration):
    """
    Source files the check for text read or written in the locale encoding reads.
    """

    DIRECTORY = DatasetLocation.DIRECTORY / "locale-encoding"
    """
    The directory holding them.
    """

    LOCALE_TEXT = DIRECTORY / "locale-text.py"
    """
    Every kind of text read or written in the locale encoding, one per marked line.
    """

    UTF_8_TEXT = DIRECTORY / "utf-8-text.py"
    """
    Text read and written as UTF-8, bytes read and written without an encoding, and a
    request opened, which is no file.
    """

    OTHER_CALLS = DIRECTORY / "other-calls.py"
    """
    A function and a method that are not :func:`open`, given a file name and a binary
    mode.
    """

    IMPORTED_SUBPROCESS = DIRECTORY / "imported-subprocess.py"
    """
    Two calls decoding output in the locale encoding through :mod:`subprocess` imported
    under other names, marked as violations.
    """


class TreeRemovalSnippet(PathEnumeration):
    """
    Source files the check for directories removed with :func:`shutil.rmtree` reads.
    """

    DIRECTORY = DatasetLocation.DIRECTORY / "tree-removal"
    """
    The directory holding them.
    """

    SHUTIL_RMTREE = DIRECTORY / "shutil-rmtree.py"
    """
    Two calls to :func:`shutil.rmtree`, marked as violations.
    """

    IMPORTED_RMTREE = DIRECTORY / "imported-rmtree.py"
    """
    Three calls to :func:`shutil.rmtree` through an aliased module and through names
    imported from it, marked as violations.
    """

    OTHER_RMTREE = DIRECTORY / "other-rmtree.py"
    """
    A function and a method named ``rmtree`` that are not :func:`shutil.rmtree`.
    """


class HomeVariableSnippet(PathEnumeration):
    """
    Source files the check for tests that set ``HOME`` reads.
    """

    DIRECTORY = DatasetLocation.DIRECTORY / "home-variable"
    """
    The directory holding them.
    """

    SETS_HOME = DIRECTORY / "sets-home.py"
    """
    Two calls setting ``HOME`` through ``setenv``, marked as violations.
    """

    OTHER_VARIABLES = DIRECTORY / "other-variables.py"
    """
    Calls setting other variables, and one naming its variable only at runtime.
    """


class PackageBoundarySnippet(PathEnumeration):
    """
    A workspace of two distributions the package boundary check reads.
    """

    DIRECTORY = DatasetLocation.DIRECTORY / "package-boundaries"
    """
    The workspace's root.
    """

    LOWER_DISTRIBUTION = DIRECTORY / "packages" / "low"
    """
    The lower distribution's directory.
    """

    LISTED_IMPORT = (
        DIRECTORY / "packages" / "high" / "src" / "basstler" / "high" / "caller.py"
    )
    """
    The higher distribution importing the lower one it lists, in both import forms.
    """

    UNLISTED_IMPORT = LOWER_DISTRIBUTION / "src" / "basstler" / "low" / "upward.py"
    """
    The lower distribution importing the higher one.
    """


class ThirdPartyImportSnippet(PathEnumeration):
    """
    A workspace of two distributions, the lower one requiring ``pydantic``, whose
    modules import libraries.
    """

    DIRECTORY = DatasetLocation.DIRECTORY / "third-party-imports"
    """
    The workspace's root.
    """

    LOWER_MODULES = DIRECTORY / "packages" / "low" / "src" / "basstler" / "low"
    """
    The lower distribution's part of ``basstler``.
    """

    LISTED = LOWER_MODULES / "listed_library.py"
    """
    Imports ``pydantic``, which the distribution lists.
    """

    REQUIRED = LOWER_MODULES / "required_library.py"
    """
    Imports ``annotated_types``, which ``pydantic`` requires.
    """

    UNREQUIRED = LOWER_MODULES / "unrequired_library.py"
    """
    Imports ``libcst``, which nothing the distribution lists leads to.
    """

    UNINSTALLED = LOWER_MODULES / "uninstalled_library.py"
    """
    Imports a library installed nowhere.
    """

    STANDARD = LOWER_MODULES / "standard_library.py"
    """
    Imports only the standard library.
    """

    INHERITED = (
        DIRECTORY / "packages" / "high" / "src" / "basstler" / "high"
    ) / "inherited_library.py"
    """
    The higher distribution importing ``pydantic``, which the lower one it lists
    requires.
    """


class BlockStyleYamlSnippet(PathEnumeration):
    """
    Documents written as YAML in block style.
    """

    DIRECTORY = DatasetLocation.DIRECTORY / "block-style-yaml"
    """
    The documents' directory.
    """

    ORDER = DIRECTORY / "order.yaml"
    """
    An order, its keys out of alphabetical order, its title outside ASCII and its
    description folded.
    """


class SourceCommentSnippet(PathEnumeration):
    """
    Sources whose comments are read.
    """

    DIRECTORY = DatasetLocation.DIRECTORY / "source-comments"
    """
    The snippets' directory.
    """

    COMMENTS_OF_EACH_KIND = DIRECTORY / "comments_of_each_kind.py"
    """
    A section header, prose of two lines, a tool directive and prose after code.
    """


class FlowsSnippet(PathEnumeration):
    """
    A toy shop whose ordering is written as a flow, and the flow files extracted from
    its examples.
    """

    DIRECTORY = DatasetLocation.DIRECTORY / "flows"
    """
    The flows dataset's root.
    """

    TOY_SHOP = DIRECTORY / "toy-shop"
    """
    The toy shop's project root.
    """

    TOY_SHOP_SOURCES = TOY_SHOP / "src"
    """
    The toy shop's only source root.
    """

    TOY_SHOP_TESTS = TOY_SHOP / "tests"
    """
    The toy shop's examples that replace its parts with stand-ins.
    """

    ORDERING = TOY_SHOP_SOURCES / "toy_shop" / "ordering.py"
    """
    The ordering flow, its use case and the parts it calls.
    """

    STOCKTAKING = TOY_SHOP_SOURCES / "toy_shop" / "stocktaking.py"
    """
    A flow counting a shelf more than once, through trivial and repeated calls.
    """

    MISSHAPEN_FLOW = DIRECTORY / "misshapen_flow.py"
    """
    A flow whose run calls one of its ports directly, beside its steps.
    """

    GUARDED_FLOW = DIRECTORY / "guarded_flow.py"
    """
    A flow whose run guards its steps with a try and a with statement.
    """

    COMMENTED_CALLS = DIRECTORY / "commented_calls.py"
    """
    Calls commented after a multi-line string, for a tool, and with a capital.
    """

    INHERITED_RUN = DIRECTORY / "inherited_run.py"
    """
    A flow that takes its run from the flow it extends.
    """

    DECIDED_CALLS = DIRECTORY / "decided_calls.py"
    """
    Calls decided by comments ending a line, above a statement and inside one.
    """

    LAZILY_IMPORTED = DIRECTORY / "lazily_imported.py"
    """
    A module defining a class, imported while a run is recorded.
    """

    RETURN_TEXTS_SOURCES = DIRECTORY / "return-texts" / "src"
    """
    The only source root of a questionnaire whose answers point to their questions.
    """

    ANSWERS = RETURN_TEXTS_SOURCES / "questionnaire" / "answers.py"
    """
    Answers whose returns point to a question, run long or hold references.
    """

    BRANCHES = DIRECTORY / "branches.py"
    """
    A function deciding in every way a branch can be written.
    """

    DERIVED_EXAMPLES = DIRECTORY / "derived_examples.py"
    """
    Flow examples sharing a base example, beside a class that is no example.
    """

    REPEATED_EXAMPLE_NAMES = DIRECTORY / "repeated-example-names"
    """
    A flow example in one file and a report in another, their classes named alike.
    """

    WITHOUT_FLOW_EXAMPLES = DIRECTORY / "without-flow-examples"
    """
    A project defining no flow example, whose only test cannot be collected.
    """

    INCOMPLETE_KIOSK = DIRECTORY / "kiosk" / "incomplete"
    """
    A project whose flow leaves a call undecided, an ``if`` undescribed and a branch
    no test runs.
    """

    COMPLETE_KIOSK = DIRECTORY / "kiosk" / "complete"
    """
    The same project, its call decided, its ``if`` described and both branches tested.
    """

    KIOSK_SELLING = Path("src") / "kiosk" / "selling.py"
    """
    The kiosk's flow, relative to either copy of the project.
    """

    KIOSK_SOURCES = Path("src")
    """
    The kiosk's only source root, relative to either copy of the project.
    """

    KIOSK_TESTS = Path("tests")
    """
    The kiosk's tests, relative to either copy of the project.
    """

    EXPECTED_FLOW_FILES = DIRECTORY / "expected"
    """
    The flow file each example's extraction writes, in a directory named after it.
    """


class DownstreamRequirementSnippet(PathEnumeration):
    """
    A workspace whose distributions' metadata require distributions that require
    basstler.
    """

    DIRECTORY = DatasetLocation.DIRECTORY / "downstream-requirements"
    """
    The workspace's root.
    """

    WORKSPACE_METADATA = DIRECTORY / "pyproject.toml"
    """
    The workspace's own metadata, declaring no distribution, requiring one in a
    dependency group.
    """

    SIBLING_PINS = DIRECTORY / "packages" / "pinned" / "pyproject.toml"
    """
    A distribution requiring one through the sibling-pins hook, beside
    ``krrood-core``.
    """

    PROJECT_DEPENDENCIES = DIRECTORY / "packages" / "stated" / "pyproject.toml"
    """
    A distribution requiring one in ``[project]``, spelled in another case and with
    other separators.
    """


class PriorityPolicyFile(PathEnumeration):
    """
    Priority policy files: valid ones, and one breaking each rule the policy holds to.
    """

    DIRECTORY = DatasetLocation.DIRECTORY / "priority-policy"
    """
    The policy files' directory.
    """

    EVERY_SECTION = DIRECTORY / "priorities.yaml"
    """
    A policy setting every section.
    """

    REQUIRED_SECTIONS = DIRECTORY / "required-sections.yaml"
    """
    A policy setting only the sections every policy needs.
    """

    RANKING = DIRECTORY / "ranking.yaml"
    """
    A policy giving daily slots to every task source the ranking has and to one it
    lacks, with three size buckets and one focus area.
    """

    REPEATED_KIND = DIRECTORY / "repeated-kind.yaml"
    """
    A kind order naming one kind twice and leaving another out.
    """

    REPEATED_SLOT_SOURCE = DIRECTORY / "repeated-slot-source.yaml"
    """
    A daily queue giving one source slots in two entries.
    """

    SHARES_OVER_WHOLE = DIRECTORY / "shares-over-whole.yaml"
    """
    Weekly targets asking for more than all of a week's points.
    """

    SIZE_BUCKETS_OUT_OF_ORDER = DIRECTORY / "size-buckets-out-of-order.yaml"
    """
    A size bucket ending below the one before it, its points rising.
    """

    SIZE_WITHOUT_BUCKET = DIRECTORY / "size-without-bucket.yaml"
    """
    Size buckets that all end, leaving the largest changes without one.
    """

    SIZE_POINTS_NOT_RISING = DIRECTORY / "size-points-not-rising.yaml"
    """
    A size bucket counting no more points than the one before it.
    """

    TOPIC_WITHOUT_MATCH = DIRECTORY / "topic-without-match.yaml"
    """
    A topic whose work matcher names nothing it matches.
    """

    UNDECLARED_FOCUS_AREA = DIRECTORY / "undeclared-focus-area.yaml"
    """
    A weekly target on a focus area the policy does not declare.
    """

    TOPIC_IN_UNDECLARED_FOCUS_AREA = DIRECTORY / "topic-in-undeclared-focus-area.yaml"
    """
    A topic in a focus area the policy does not declare.
    """

    UNKNOWN_KEY = DIRECTORY / "unknown-key.yaml"
    """
    A policy with a key no section reads.
    """

    MALFORMED_REPOSITORY = DIRECTORY / "malformed-repository.yaml"
    """
    A writing project naming its repository without its owner.
    """
