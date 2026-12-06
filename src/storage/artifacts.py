"""Deterministic PNG and JSON metadata artifact persistence."""

import hashlib
import json
from pathlib import Path
from PIL import Image

from src.core.schemas import (
    MetricsReport,
    PanelSceneGraph,
    QuestionTask,
    ValidationReport,
)


class ArtifactStore:
    """Manages reproducible disk storage for generated images and scene metadata."""

    def __init__(self, batches_dir: Path) -> None:
        self.batches_dir = Path(batches_dir)
        self.batches_dir.mkdir(parents=True, exist_ok=True)

    def batch_dir(self, batch_id: str) -> Path:
        root = self.batches_dir / batch_id
        (root / "images").mkdir(parents=True, exist_ok=True)
        (root / "metadata").mkdir(parents=True, exist_ok=True)
        (root / "questions").mkdir(parents=True, exist_ok=True)
        (root / "validation").mkdir(parents=True, exist_ok=True)
        (root / "evaluations").mkdir(parents=True, exist_ok=True)
        return root

    def save_panel(
        self,
        batch_id: str,
        scene: PanelSceneGraph,
        image: Image.Image,
    ) -> tuple[Path, Path]:
        """Save PNG image and canonical JSON metadata for a generated panel."""
        root = self.batch_dir(batch_id)
        img_path = root / "images" / f"{scene.task_id}.png"
        meta_path = root / "metadata" / f"{scene.task_id}.json"

        # Deterministic PNG save (optimize=False, fixed compress_level)
        image.save(img_path, format="PNG", compress_level=6)

        # Canonical sorted JSON for bit-for-bit reproducibility
        payload = scene.model_dump(mode="json")
        meta_path.write_text(
            json.dumps(payload, indent=2, sort_keys=True),
            encoding="utf-8",
        )
        return img_path, meta_path

    def load_scene(self, meta_path: Path) -> PanelSceneGraph:
        data = json.loads(Path(meta_path).read_text(encoding="utf-8"))
        return PanelSceneGraph.model_validate(data)

    def save_questions(
        self, batch_id: str, scene_task_id: str, questions: list[QuestionTask]
    ) -> Path:
        """Save generated QuestionTask list with canonical sorted JSON."""
        root = self.batch_dir(batch_id)
        q_path = root / "questions" / f"{scene_task_id}_questions.json"
        payload = [q.model_dump(mode="json") for q in questions]
        q_path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
        return q_path

    def load_questions(self, q_path: Path) -> list[QuestionTask]:
        data = json.loads(Path(q_path).read_text(encoding="utf-8"))
        return [QuestionTask.model_validate(item) for item in data]

    def save_validation_report(self, batch_id: str, report: ValidationReport) -> Path:
        """Save ValidationReport JSON deterministically."""
        root = self.batch_dir(batch_id)
        v_path = root / "validation" / f"{report.task_id}_validation.json"
        v_path.write_text(
            json.dumps(report.model_dump(mode="json"), indent=2, sort_keys=True),
            encoding="utf-8",
        )
        return v_path

    def load_validation_report(self, v_path: Path) -> ValidationReport:
        data = json.loads(Path(v_path).read_text(encoding="utf-8"))
        return ValidationReport.model_validate(data)

    def save_evaluation_report(self, batch_id: str, report: MetricsReport) -> Path:
        """Save MetricsReport JSON deterministically."""
        root = self.batch_dir(batch_id)
        e_path = root / "evaluations" / f"{report.run_id}_metrics.json"
        e_path.write_text(
            json.dumps(report.model_dump(mode="json"), indent=2, sort_keys=True),
            encoding="utf-8",
        )
        return e_path

    def load_evaluation_report(self, e_path: Path) -> MetricsReport:
        data = json.loads(Path(e_path).read_text(encoding="utf-8"))
        return MetricsReport.model_validate(data)

    @staticmethod
    def sha256_file(path: Path) -> str:
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()
