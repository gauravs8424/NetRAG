"""Application configuration loaded from environment and .env."""

from dataclasses import dataclass
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


@dataclass(frozen=True)
class Settings:
    db_path: Path = Path(os.getenv("NETRAG_DB_PATH", str(ROOT / "data" / "netrag.sqlite3")))
    top_k: int = int(os.getenv("NETRAG_TOP_K", "5"))
    min_score: float = float(os.getenv("NETRAG_MIN_SCORE", "0"))
    llm_base_url: str = os.getenv("LLM_BASE_URL", "").rstrip("/")
    llm_model: str = os.getenv("LLM_MODEL", "")
    llm_api_key: str = os.getenv("LLM_API_KEY", "")


settings = Settings()
