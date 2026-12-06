"""Abstract base interfaces for extensible synthetic visual benchmark families."""

from abc import ABC, abstractmethod
from PIL import Image
from pydantic import BaseModel


class BaseSceneGenerator(ABC):
    """Abstract base class for domain-specific synthetic scene generators.

    Additional image families (e.g., adversarial charts, spatial floorplans)
    can subclass this interface and plug into the same validation, evaluation,
    and dashboard pipeline.
    """

    domain_name: str = "base"

    @abstractmethod
    def generate(self, config: BaseModel, task_id: str) -> tuple[Image.Image, BaseModel]:
        """Generate a rendered PIL Image and its structured ground-truth scene graph."""
        raise NotImplementedError
