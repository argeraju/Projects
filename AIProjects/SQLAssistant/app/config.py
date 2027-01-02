import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _load_environment(project_root: Path) -> None:
    env_file = project_root / ".env.dev"
    if not env_file.is_file():
        env_file = project_root / ".env"
    load_dotenv(env_file)


_load_environment(PROJECT_ROOT)

DATABASE_PATH = Path(
    os.getenv("SQL_ASSISTANT_DATABASE_PATH", str(PROJECT_ROOT / "data" / "sales.db"))
)
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_API_BASE_URL = os.getenv(
    "GROQ_API_BASE_URL",
    "https://api.groq.com/openai/v1",
)
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
AI_REQUEST_TIMEOUT_SECONDS = float(os.getenv("AI_REQUEST_TIMEOUT_SECONDS", "60"))
AI_MAX_RETRIES = int(os.getenv("AI_MAX_RETRIES", "2"))
