"""
The fixtures the plan tests share: the plan handover the handover tests hand over, and
the plans the goal and owner's-step tests read.
"""

from __future__ import annotations

from basstler_testing.plan.done_check_fixtures import owner_step_repository
from basstler_testing.plan.goal_path_fixtures import goal_plan_directory
from basstler_testing.plan.handover import dataset_handover
from basstler_testing.plan.owner_steps_fixtures import owner_step_plan_directory

# %% the fixtures pytest finds here

__all__ = [
    "dataset_handover",
    "goal_plan_directory",
    "owner_step_plan_directory",
    "owner_step_repository",
]
