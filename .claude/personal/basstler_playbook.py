"""
The notes owner's own playbook: their focus areas and the distributions only they use,
added after the project's playbook in every clone that approved this version.

Read it with ``basstler playbook show-personal`` and approve it with
``basstler playbook approve-personal <blob-id>``; see docs/personal-playbook.md.
"""

from __future__ import annotations

from dataclasses import dataclass

from basstler.plan.work_classification import FocusArea
from basstler.playbook.playbook import Playbook
from basstler.recommender.contribution import RecommenderContribution


@dataclass(frozen=True)
class PhdArea(FocusArea):
    """
    Work toward the PhD: the thesis, its reading and the research code behind it.
    """


BASSTLER_PLAYBOOK = Playbook((PhdArea(), *RecommenderContribution.playbook_components))
"""
The components the owner adds to the project's playbook.
"""
