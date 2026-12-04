"""
A stand-in for GitHub's REST API that says which repositories are private.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from basstler.github.repository import Repository

from basstler_testing.constants.paths import DatasetLocation
from basstler_testing.github.path_answering_client import PathAnsweringClient


# %% forks


@dataclass(frozen=True)
class ForkedRepository:
    """
    The repository a fork's resource names as its parent.
    """

    parent: Repository
    """
    The repository the fork was forked from.
    """

    parent_is_private: bool
    """
    Whether the fork's resource reports its parent as private.
    """

    def fork_resource(self) -> dict[str, Any]:
        """
        :return: A public fork's resource naming :attr:`parent` and its visibility.
        """
        resource = json.loads(
            DatasetLocation.REPOSITORY_FORK.read_text(encoding="utf-8")
        )
        resource["parent"] |= {
            "full_name": self.parent.full_name,
            "private": self.parent_is_private,
        }
        return resource


# %% repositories


def visibility_client(
    public: Iterable[Repository] = (),
    private: Iterable[Repository] = (),
    forks: Mapping[Repository, ForkedRepository] | None = None,
) -> PathAnsweringClient:
    """
    :param public: The repositories that anybody can read.
    :param private: The repositories only their members can read.
    :param forks: Public forks, each answered with the parent and its visibility.
    :return: A client that answers each of them with its resource, and refuses every
        other repository as not found.
    """
    public_resource = json.loads(
        DatasetLocation.REPOSITORY_NOT_FORK.read_text(encoding="utf-8")
    )
    private_resource = json.loads(
        DatasetLocation.REPOSITORY_PRIVATE.read_text(encoding="utf-8")
    )
    return PathAnsweringClient(
        answers={
            **{repository.api_path: public_resource for repository in public},
            **{repository.api_path: private_resource for repository in private},
            **{
                fork.api_path: parent.fork_resource()
                for fork, parent in (forks or {}).items()
            },
        }
    )
