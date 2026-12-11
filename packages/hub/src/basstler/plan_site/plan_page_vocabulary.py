"""
The names a plan page's templates and scripts spell its attributes, states and labels
with.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from basstler.plan_site.cards import (
    DraftRecheckAttribute,
    ExperimentLabel,
    LiveStateAttribute,
    PlanTimeAttribute,
    PromotionAttribute,
    RefreshSource,
)
from basstler.plan.handover_options import PlanHandoverOption
from basstler.plan_site.chip_tone import ChipTone
from basstler.plan_site.site_vocabulary import LiveStateVocabulary
from basstler.stack.promotability import PromotionBlocker

# %% the vocabulary


@dataclass(frozen=True)
class PlanPageVocabulary(LiveStateVocabulary):
    """
    The enumerations a plan page's HTML and its script share, so the page the build
    writes and the page the browser updates use the same attributes, states and labels.
    """

    chip_tone: type[ChipTone] = field(default=ChipTone, init=False)
    """
    The class each chip's colour comes from.
    """

    draft_recheck_attribute: type[DraftRecheckAttribute] = field(
        default=DraftRecheckAttribute, init=False
    )
    """
    The attributes that mark a dependency chip whose draft pull request the script re-
    checks.
    """

    experiment_label: type[ExperimentLabel] = field(default=ExperimentLabel, init=False)
    """
    What a card or the masthead reads for its part in an experiment.
    """

    live_state_attribute: type[LiveStateAttribute] = field(
        default=LiveStateAttribute, init=False
    )
    """
    The attributes that mark the cards, chips and counts the script updates.
    """

    plan_time_attribute: type[PlanTimeAttribute] = field(
        default=PlanTimeAttribute, init=False
    )
    """
    The attributes that mark the page's dates.
    """

    refresh_source: type[RefreshSource] = field(default=RefreshSource, init=False)
    """
    Where the page's refresh time came from.
    """

    promotion_attribute: type[PromotionAttribute] = field(
        default=PromotionAttribute, init=False
    )
    """
    The attributes that mark a Contribute button the script re-evaluates.
    """

    promotion_blocker: type[PromotionBlocker] = field(
        default=PromotionBlocker, init=False
    )
    """
    The reasons a pull request may not be promoted, which the script words its button
    with.
    """

    handover_option: type[PlanHandoverOption] = field(
        default=PlanHandoverOption, init=False
    )
    """
    The options the handover button fills with the receiver typed beside it.
    """
