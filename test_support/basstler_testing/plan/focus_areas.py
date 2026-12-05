"""
Focus areas a playbook under test declares.
"""

from __future__ import annotations

from dataclasses import dataclass

from basstler.plan.validation_configuration import ValidationConfiguration
from basstler.plan.work_classification import FocusArea

# %% areas a playbook declares


@dataclass(frozen=True)
class DeclaredArea(FocusArea):
    """
    An area the playbook under test declares.
    """


@dataclass(frozen=True)
class OtherDeclaredArea(FocusArea):
    """
    A second area the playbook under test declares.
    """


DECLARED_AREAS = ValidationConfiguration(
    focus_areas=(DeclaredArea(), OtherDeclaredArea())
)
"""
The validation of a playbook declaring :class:`DeclaredArea` and
:class:`OtherDeclaredArea`.
"""
