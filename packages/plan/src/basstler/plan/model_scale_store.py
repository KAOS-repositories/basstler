"""
A person's model-scale setting as their personal-notes branch holds it.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import PurePosixPath

from basstler.class_property import classproperty
from basstler.locations import ProjectLocation
from basstler.plan.model_scale import ModelScaleSetting
from basstler.plan.notes_document import NotesDocumentStore


@dataclass(frozen=True)
class ModelScaleStore(NotesDocumentStore[ModelScaleSetting]):
    """
    Reads and writes one person's model-scale setting on their notes branch.
    """

    @classproperty
    def document_path(cls) -> PurePosixPath:
        return PurePosixPath(ProjectLocation.MODEL_SCALE)
