import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


class AzureConfigurationError(ValueError):
    """Raised when required Azure OpenAI settings are missing."""


@dataclass(frozen=True)
class Settings:
    azure_endpoint: str | None
    azure_api_key: str | None
    chat_deployment: str | None
    azure_api_version: str

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
            azure_api_key=os.getenv("AZURE_OPENAI_API_KEY"),
            chat_deployment=os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT"),
            azure_api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2024-10-21"),
        )

    def require_azure_configuration(self) -> None:
        missing = [
            name
            for name, value in (
                ("AZURE_OPENAI_ENDPOINT", self.azure_endpoint),
                ("AZURE_OPENAI_API_KEY", self.azure_api_key),
                ("AZURE_OPENAI_CHAT_DEPLOYMENT", self.chat_deployment),
            )
            if not value
        ]
        if missing:
            raise AzureConfigurationError(
                "Set the required Azure OpenAI settings: " + ", ".join(missing)
            )
