"""Task consistency gate combining CV pixel verification with QuestionTask checks."""

from pathlib import Path
from typing import Optional

from src.core.schemas import (
    PanelSceneGraph,
    QuestionTask,
    ValidationConfig,
    ValidationReport,
)
from src.storage.artifacts import ArtifactStore
from src.storage.database import DatabaseManager
from src.validation.cv_verifier import VisualValidator


class TaskConsistencyGate:
    """Validates rendered scenes and filters out any inconsistent or unreadable tasks."""

    def __init__(
        self,
        validator: Optional[VisualValidator] = None,
        config: Optional[ValidationConfig] = None,
    ) -> None:
        self.validator = validator or VisualValidator(config=config)

    def validate_and_filter(
        self,
        image_path: Path,
        scene: PanelSceneGraph,
        questions: list[QuestionTask],
        batch_id: Optional[str] = None,
        db: Optional[DatabaseManager] = None,
        store: Optional[ArtifactStore] = None,
        metadata_path: Optional[Path] = None,
    ) -> tuple[ValidationReport, list[QuestionTask], list[QuestionTask]]:
        """Run CV verification, filter questions, and optionally persist reports & task validity."""
        report = self.validator.verify(image_path, scene)

        failed_elements: set[str] = set()
        for gm in report.gauge_measurements:
            if not gm.passed:
                failed_elements.add(gm.gauge_id)
        for lm in report.led_measurements:
            if not lm.passed:
                failed_elements.add(lm.led_id)
        for wm in report.warning_measurements:
            if not wm.passed:
                failed_elements.add(wm.warning_id)

        global_failed = not all(
            c.passed for c in report.checks if c.name in {"image_load", "global_contrast", "global_sharpness", "image_bounds", "bbox_collision"}
        )

        accepted: list[QuestionTask] = []
        rejected: list[QuestionTask] = []

        for q in questions:
            touches_failed = any(eid in failed_elements for eid in q.evidence.source_element_ids)
            is_valid = (not global_failed) and (not touches_failed) and report.passed
            if is_valid:
                accepted.append(q)
            else:
                rejected.append(q)

            if db is not None and batch_id is not None and metadata_path is not None:
                db.insert_question_task(
                    q,
                    image_path=str(image_path),
                    metadata_path=str(metadata_path),
                    batch_id=batch_id,
                    is_valid=is_valid,
                )

        if store is not None and batch_id is not None:
            store.save_validation_report(batch_id, report)

        if db is not None:
            db.insert_validation_report(report)

        return report, accepted, rejected
