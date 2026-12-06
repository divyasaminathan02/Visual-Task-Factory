"""Global configuration and path defaults for IndustrialVisionBench."""

from pathlib import Path
from pydantic import BaseModel, Field


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
BATCHES_DIR = DATA_DIR / "batches"
DB_PATH = DATA_DIR / "vtf.db"


class AppConfig(BaseModel):
    """Application-wide configuration."""

    data_dir: Path = Field(default=DATA_DIR)
    batches_dir: Path = Field(default=BATCHES_DIR)
    db_path: Path = Field(default=DB_PATH)
    default_image_width: int = 1024
    default_image_height: int = 768
    generator_version: str = "1.0.0"


DEFAULT_CONFIG = AppConfig()
