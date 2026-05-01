from functools import lru_cache
from pathlib import Path
import os
from pydantic import BaseModel


class Settings(BaseModel):
    base_dir: Path = Path(__file__).resolve().parents[1]
    database_url: str = os.getenv(
        "DATABASE_URL",
        "postgresql+psycopg://docintake:docintake@localhost:5432/docintake",
    )
    data_dir: Path = Path(
        os.getenv("DATA_DIR", str((Path(__file__).resolve().parents[1] / "data")))
    )
    log_dir: Path = Path(
        os.getenv("LOG_DIR", str((Path(__file__).resolve().parents[1] / "logs")))
    )
    auto_ingest_on_startup: bool = os.getenv("AUTO_INGEST_ON_STARTUP", "true").strip().lower() in {
        "1",
        "true",
        "yes",
    }

    def model_post_init(self, __context) -> None:  # type: ignore[override]
        # Make dirs absolute so path resolution is stable regardless of CWD.
        self.base_dir = Path(self.base_dir).expanduser().resolve()
        self.data_dir = Path(self.data_dir).expanduser().resolve()
        self.log_dir = Path(self.log_dir).expanduser().resolve()


@lru_cache
def get_settings() -> Settings:
    return Settings()
