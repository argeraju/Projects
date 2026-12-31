import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _load_environment(project_root: Path) -> None:
    env_file = project_root / ".env.dev"
    if not env_file.is_file():
        env_file = project_root / ".env"
    load_dotenv(env_file)


_load_environment(PROJECT_ROOT)


class GroqConfigurationError(ValueError):
    """Raised when required Groq settings are missing."""


@dataclass(frozen=True)
class Settings:
    groq_api_key: str | None
    groq_api_base_url: str
    groq_model: str

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            groq_api_key=os.getenv("GROQ_API_KEY"),
            groq_api_base_url=os.getenv(
                "GROQ_API_BASE_URL",
                "https://api.groq.com/openai/v1",
            ),
            groq_model=os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"),
        )

    def require_groq_configuration(self) -> None:
        missing = [
            name
            for name, value in (
                ("GROQ_API_KEY", self.groq_api_key),
                ("GROQ_MODEL", self.groq_model),
            )
            if not value
        ]
        if missing:
            raise GroqConfigurationError(
                "Set the required Groq settings: " + ", ".join(missing)
            )
