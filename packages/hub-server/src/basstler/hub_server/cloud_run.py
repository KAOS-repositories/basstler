"""
Deploying an instance to Cloud Run, Google Cloud's host for containers that start on
request. The instance's private key and webhook secret are kept in Secret Manager, and
its image is pulled from the GitHub Container Registry through Artifact Registry, since
Cloud Run cannot pull from the GitHub Container Registry itself.
"""

from __future__ import annotations

import shutil
import subprocess
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from basstler.hub_server.environment import HubInstanceVariable
from basstler.hub_server.exceptions import (
    GoogleCloudCommandFailed,
    GoogleCloudNotInstalled,
    UnsupportedImageRegistry,
)

# %% vocabulary

GOOGLE_CLOUD_PROGRAM = "gcloud"
"""
The Google Cloud command line's program, through which every change to a project is
made.
"""

GITHUB_CONTAINER_REGISTRY = "ghcr.io"
"""
The host of the GitHub Container Registry, which the release publishes the image to.
"""

DEFAULT_COMPUTE_ACCOUNT_DOMAIN = "developer.gserviceaccount.com"
"""
The domain of a project's default compute account, the service account Cloud Run runs a
service as when it is given none. The account is named after the project's number.
"""

ARTIFACT_REGISTRY_DOCKER_HOST_SUFFIX = "docker.pkg.dev"
"""
What the host of a region's Artifact Registry container repositories ends with, after
the region's name, as in ``europe-west1-docker.pkg.dev``.
"""

SERVICE_ACCOUNT_MEMBER_PREFIX = "serviceAccount"
"""
The kind an access policy's member names a service account with, written before its
email address, as in ``serviceAccount:<email>``.
"""

SINGLE_INSTANCE = 1
"""
How many instances a deployment runs at most. Cloud Run starts more under load, but an
instance keeps its state in memory, so one is the most that can run until instances
share their state.
"""


class GoogleCloudCommand(StrEnum):
    """
    The words of the ``gcloud`` commands a deployment runs, such as the ``secrets`` and
    ``create`` of ``gcloud secrets create``.
    """

    SERVICES = "services"
    ENABLE = "enable"
    PROJECTS = "projects"
    SECRETS = "secrets"
    VERSIONS = "versions"
    ARTIFACTS = "artifacts"
    REPOSITORIES = "repositories"
    RUN = "run"
    DESCRIBE = "describe"
    CREATE = "create"
    ADD = "add"
    ADD_POLICY_BINDING = "add-iam-policy-binding"
    DEPLOY = "deploy"


class GoogleCloudFlag(StrEnum):
    """
    The ``gcloud`` flags a deployment passes, each written ``--flag=value``.
    """

    ACCOUNT = "--account"
    """
    The Google account a command acts as, in place of the one ``gcloud`` has active.
    """

    PROJECT = "--project"
    """
    The project a command changes. A project holds every resource, setting and bill of
    one deployment.
    """

    REGION = "--region"
    """
    The region a Cloud Run service runs in: the Google data centres, such as
    ``europe-west1``, that host it.
    """

    LOCATION = "--location"
    """
    The region an Artifact Registry repository keeps its images in.
    """

    FORMAT = "--format"
    """
    What a command prints of the resource it reads.
    """

    DATA_FILE = "--data-file"
    """
    The local file whose content a command stores as a secret's value.
    """

    REPLICATION_POLICY = "--replication-policy"
    """
    Where Secret Manager keeps copies of a secret.
    """

    MEMBER = "--member"
    """
    Who an access grant is for, written ``<kind>:<email>``.
    """

    ROLE = "--role"
    """
    What an access grant allows: a role is a named set of permissions.
    """

    REPOSITORY_FORMAT = "--repository-format"
    """
    What kind of packages an Artifact Registry repository holds.
    """

    MODE = "--mode"
    """
    Whether an Artifact Registry repository holds its own images or proxies another
    registry's.
    """

    REMOTE_DOCKER_REPOSITORY = "--remote-docker-repo"
    """
    The registry a proxying repository fetches images from.
    """

    IMAGE = "--image"
    """
    The container image a Cloud Run service runs.
    """

    SERVICE_ACCOUNT = "--service-account"
    """
    The service account a Cloud Run service runs as: an identity for a program rather
    than a person, whose permissions decide what the instance may read.
    """

    MAXIMUM_INSTANCES = "--max-instances"
    """
    The most instances Cloud Run runs of a service at once.
    """

    SET_ENVIRONMENT_VARIABLES = "--set-env-vars"
    """
    Environment variables a service's instances start with, readable by anyone who can
    see the service's settings.
    """

    SET_SECRETS = "--set-secrets"
    """
    Environment variables a service's instances start with, each read from a secret,
    so the value never appears in the service's settings.
    """

    ALLOW_UNAUTHENTICATED = "--allow-unauthenticated"
    """
    Lets anyone reach the service. Without it, Cloud Run refuses every request that
    carries no Google identity, which GitHub's deliveries never do.
    """

    QUIET = "--quiet"
    """
    Answers every question a command would ask with its default, so no command waits
    for someone to type.
    """

    def given(self, value: object) -> str:
        """
        :param value: The value the flag is given.
        :return: This flag and *value*, written ``--flag=value``.
        """
        return f"{self}={value}"


class GoogleCloudService(StrEnum):
    """
    The Google Cloud APIs a deployment uses. A new project has each of them turned off,
    and refuses every command that needs one until it is enabled.
    """

    CLOUD_RUN = "run.googleapis.com"
    """
    Runs the instance's container and gives it a public address.
    """

    SECRET_MANAGER = "secretmanager.googleapis.com"
    """
    Keeps the private key and webhook secret, which the instance reads at each start.
    """

    ARTIFACT_REGISTRY = "artifactregistry.googleapis.com"
    """
    Holds the repository that proxies the GitHub Container Registry.
    """


class GoogleCloudValue(StrEnum):
    """
    The fixed values a deployment gives ``gcloud`` flags.
    """

    PROJECT_NUMBER_FORMAT = "value(projectNumber)"
    """
    Prints only a project's number, which Google assigns beside the project's chosen ID.
    """

    AUTOMATIC_REPLICATION = "automatic"
    """
    Lets Secret Manager choose which regions keep copies of a secret.
    """

    SECRET_ACCESSOR_ROLE = "roles/secretmanager.secretAccessor"
    """
    Reads a secret's versions, all a running instance needs of it; it cannot change or
    delete them.
    """

    DOCKER_FORMAT = "docker"
    """
    An Artifact Registry repository holding container images.
    """

    REMOTE_REPOSITORY_MODE = "remote-repository"
    """
    An Artifact Registry repository that holds no images of its own: it fetches each
    from another registry on first pull, and keeps a copy.
    """

    LATEST_VERSION = "latest"
    """
    A secret's newest version. An instance resolves it at each start, so a new version
    reaches the service on its next start, without a deployment.
    """


# %% running gcloud


@dataclass(frozen=True)
class CommandResult:
    """
    What a finished command reported.
    """

    status: int
    """
    Its exit status.
    """

    output: str
    """
    What it wrote to standard output.
    """

    error: str
    """
    What it wrote to standard error.
    """


@dataclass(frozen=True)
class GoogleCloudCommandLine(ABC):
    """
    The ``gcloud`` command line a deployment runs its commands through.
    """

    google_account: str
    """
    The Google account every command runs as, which ``gcloud`` must be signed in to. Its
    permissions in the project decide which commands are refused.
    """

    @abstractmethod
    def run(self, arguments: tuple[str, ...]) -> CommandResult:
        """
        Run one ``gcloud`` command, whatever its exit status.

        :param arguments: The command's arguments, without the program.
        :return: What the command reported.
        """

    def output_of(self, arguments: tuple[str, ...]) -> str:
        """
        Run one ``gcloud`` command that has to succeed.

        :param arguments: The command's arguments, without the program.
        :return: What the command printed, without surrounding whitespace.
        :raises GoogleCloudCommandFailed: If the command fails.
        """
        arguments = self.add_account_flag(arguments)
        result = self.run(arguments)
        if result.status != 0:
            raise GoogleCloudCommandFailed(
                result.status, result.error, (GOOGLE_CLOUD_PROGRAM, *arguments)
            )
        return result.output.strip()

    def succeeds(self, arguments: tuple[str, ...]) -> bool:
        """
        Run one ``gcloud`` command whose failure is an answer, such as a lookup.

        :param arguments: The command's arguments, without the program.
        :return: Whether the command exits with success.
        """
        return self.run(self.add_account_flag(arguments)).status == 0

    def add_account_flag(self, arguments: tuple[str, ...]) -> tuple[str, ...]:
        """
        :param arguments: The command's arguments, without the program.
        :return: *arguments*, run as :attr:`google_account`.
        """
        return (*arguments, GoogleCloudFlag.ACCOUNT.given(self.google_account))


@dataclass(frozen=True)
class InstalledGoogleCloud(GoogleCloudCommandLine):
    """
    The ``gcloud`` installed on this machine.
    """

    def run(self, arguments: tuple[str, ...]) -> CommandResult:
        program = shutil.which(GOOGLE_CLOUD_PROGRAM)
        if program is None:
            raise GoogleCloudNotInstalled()
        completed = subprocess.run(
            (program, *arguments), capture_output=True, encoding="utf-8", check=False
        )
        return CommandResult(completed.returncode, completed.stdout, completed.stderr)


# %% what is deployed


@dataclass(frozen=True)
class GitHubContainerImage:
    """
    An image in the GitHub Container Registry.
    """

    path: str
    """
    The image's path within the registry, with its tag, as in
    ``<owner>/<repository>/basstler-hub-server:1.2.3``.
    """

    @classmethod
    def from_reference(cls, reference: str) -> GitHubContainerImage:
        """
        :param reference: A reference such as ``ghcr.io/<owner>/<repository>/<image>:<tag>``.
        :return: The image *reference* names.
        :raises UnsupportedImageRegistry: If the image is in another registry.
        """
        registry, separator, path = reference.partition("/")
        if registry != GITHUB_CONTAINER_REGISTRY or not separator:
            raise UnsupportedImageRegistry(reference, GITHUB_CONTAINER_REGISTRY)
        return cls(path)


@dataclass(frozen=True)
class SecretManagerSecret:
    """
    The Secret Manager secret holding one instance setting. A secret is a name with a
    list of versions: each value stored becomes its newest version, and the older ones
    are kept.
    """

    setting: HubInstanceVariable
    """
    The setting it holds, which the instance reads from the variable of that name.
    """

    file: Path | None = None
    """
    A local file whose content becomes the secret's newest version; none keeps the
    versions it has.
    """

    @property
    def secret_name(self) -> str:
        """
        The secret's name: the setting's variable in lower case, words joined by hyphens.
        """
        return self.setting.value.lower().replace("_", "-")


@dataclass(frozen=True)
class CloudRunDeployment:
    """
    One instance deployed as a Cloud Run service of a Google Cloud project. A service is
    a named container with a stable public address; Cloud Run starts an instance of it
    when a request arrives and stops it when none has come for a while.
    """

    project: str
    """
    The ID of the Google Cloud project the service runs in.
    """

    region: str
    """
    The region the service, and the repository proxying its image, are in.
    """

    service: str
    """
    The Cloud Run service's name, which its address starts with.
    """

    image: GitHubContainerImage
    """
    The image the service runs.
    """

    app_id: int
    """
    The numeric ID of the GitHub App the instance acts as.
    """

    secrets: tuple[SecretManagerSecret, ...]
    """
    The secrets the instance reads its private key and webhook secret from.
    """

    command_line: GoogleCloudCommandLine
    """
    The ``gcloud`` the deployment runs its commands through.
    """

    service_account: str | None = None
    """
    The service account the service runs as; none runs it as the project's default
    compute account.
    """

    proxy_repository: str = "ghcr"
    """
    The Artifact Registry repository that proxies the GitHub Container Registry, from
    which Cloud Run pulls the image.
    """

    def deploy(self) -> None:
        """
        Deploy the instance, creating or updating what it needs in the project. Each
        step keeps what already exists, so a deployment can be repeated to roll out a
        new image or new secret values.

        :raises GoogleCloudCommandFailed: If a ``gcloud`` command fails.
        """
        self.command_line.output_of(
            (
                GoogleCloudCommand.SERVICES,
                GoogleCloudCommand.ENABLE,
                *GoogleCloudService,
                GoogleCloudFlag.PROJECT.given(self.project),
            )
        )
        account = self.runtime_account()
        for secret in self.secrets:
            self.upload(secret)
            self.grant_access(secret, account)
        self.create_proxy_repository()
        self.command_line.output_of(self.deploy_arguments(account))

    def runtime_account(self) -> str:
        """
        The service account the running instance acts as in the project, which must be
        allowed to read the secrets.

        :return: :attr:`service_account`, else the project's default compute account.
        :raises GoogleCloudCommandFailed: If the project's number cannot be read.
        """
        if self.service_account is not None:
            return self.service_account
        number = self.command_line.output_of(
            (
                GoogleCloudCommand.PROJECTS,
                GoogleCloudCommand.DESCRIBE,
                self.project,
                GoogleCloudFlag.FORMAT.given(GoogleCloudValue.PROJECT_NUMBER_FORMAT),
            )
        )
        return f"{number}-compute@{DEFAULT_COMPUTE_ACCOUNT_DOMAIN}"

    def upload(self, secret: SecretManagerSecret) -> None:
        """
        Add the secret's file as its newest version, creating the secret if it has none.
        The local file is then no longer needed: the instance reads the value from
        Secret Manager.

        :param secret: The secret to upload; one without a file is left as it is.
        :raises GoogleCloudCommandFailed: If the upload is refused.
        """
        if secret.file is None:
            return
        project = GoogleCloudFlag.PROJECT.given(self.project)
        data = GoogleCloudFlag.DATA_FILE.given(secret.file)
        exists = self.command_line.succeeds(
            (
                GoogleCloudCommand.SECRETS,
                GoogleCloudCommand.DESCRIBE,
                secret.secret_name,
                project,
            )
        )
        if exists:
            self.command_line.output_of(
                (
                    GoogleCloudCommand.SECRETS,
                    GoogleCloudCommand.VERSIONS,
                    GoogleCloudCommand.ADD,
                    secret.secret_name,
                    project,
                    data,
                )
            )
            return
        self.command_line.output_of(
            (
                GoogleCloudCommand.SECRETS,
                GoogleCloudCommand.CREATE,
                secret.secret_name,
                project,
                data,
                GoogleCloudFlag.REPLICATION_POLICY.given(
                    GoogleCloudValue.AUTOMATIC_REPLICATION
                ),
            )
        )

    def grant_access(self, secret: SecretManagerSecret, account: str) -> None:
        """
        Let *account* read the secret's versions. A secret starts readable only by the
        project's administrators, so an instance without this grant cannot start.

        :param secret: The secret to share.
        :param account: The service account's email address.
        :raises GoogleCloudCommandFailed: If the grant is refused.
        """
        self.command_line.output_of(
            (
                GoogleCloudCommand.SECRETS,
                GoogleCloudCommand.ADD_POLICY_BINDING,
                secret.secret_name,
                GoogleCloudFlag.PROJECT.given(self.project),
                GoogleCloudFlag.MEMBER.given(
                    f"{SERVICE_ACCOUNT_MEMBER_PREFIX}:{account}"
                ),
                GoogleCloudFlag.ROLE.given(GoogleCloudValue.SECRET_ACCESSOR_ROLE),
            )
        )

    def create_proxy_repository(self) -> None:
        """
        Create the repository proxying the GitHub Container Registry, unless it exists.
        Cloud Run pulls images only from Google's own registries and a few others, which
        exclude the GitHub Container Registry.

        :raises GoogleCloudCommandFailed: If the repository cannot be created.
        """
        location = (
            GoogleCloudFlag.PROJECT.given(self.project),
            GoogleCloudFlag.LOCATION.given(self.region),
        )
        repository = (GoogleCloudCommand.ARTIFACTS, GoogleCloudCommand.REPOSITORIES)
        if self.command_line.succeeds(
            (*repository, GoogleCloudCommand.DESCRIBE, self.proxy_repository, *location)
        ):
            return
        self.command_line.output_of(
            (
                *repository,
                GoogleCloudCommand.CREATE,
                self.proxy_repository,
                *location,
                GoogleCloudFlag.REPOSITORY_FORMAT.given(GoogleCloudValue.DOCKER_FORMAT),
                GoogleCloudFlag.MODE.given(GoogleCloudValue.REMOTE_REPOSITORY_MODE),
                GoogleCloudFlag.REMOTE_DOCKER_REPOSITORY.given(
                    f"https://{GITHUB_CONTAINER_REGISTRY}"
                ),
            )
        )

    @property
    def proxied_image(self) -> str:
        """
        The image's address through the proxy repository, which Cloud Run can pull:
        ``<region>-docker.pkg.dev/<project>/<repository>/`` followed by the image's path.
        """
        return (
            f"{self.region}-{ARTIFACT_REGISTRY_DOCKER_HOST_SUFFIX}/{self.project}/"
            f"{self.proxy_repository}/"
            f"{self.image.path}"
        )

    def deploy_arguments(self, account: str) -> tuple[str, ...]:
        """
        The command that creates the service, or gives an existing one a new revision:
        Cloud Run keeps each deployment as a revision and sends requests to the newest.

        :param account: The service account's email address.
        :return: The command deploying the service, running as *account*.
        """
        secrets = ",".join(
            f"{secret.setting}={secret.secret_name}:{GoogleCloudValue.LATEST_VERSION}"
            for secret in self.secrets
        )
        return (
            GoogleCloudCommand.RUN,
            GoogleCloudCommand.DEPLOY,
            self.service,
            GoogleCloudFlag.PROJECT.given(self.project),
            GoogleCloudFlag.REGION.given(self.region),
            GoogleCloudFlag.IMAGE.given(self.proxied_image),
            GoogleCloudFlag.SERVICE_ACCOUNT.given(account),
            GoogleCloudFlag.MAXIMUM_INSTANCES.given(SINGLE_INSTANCE),
            GoogleCloudFlag.SET_ENVIRONMENT_VARIABLES.given(
                f"{HubInstanceVariable.APP_ID}={self.app_id}"
            ),
            GoogleCloudFlag.SET_SECRETS.given(secrets),
            GoogleCloudFlag.ALLOW_UNAUTHENTICATED,
            GoogleCloudFlag.QUIET,
        )
