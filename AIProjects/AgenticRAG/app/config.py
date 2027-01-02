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


class AzureConfigurationError(ValueError):
    pass


class GroqConfigurationError(ValueError):
    pass


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    chunk_size: int
    chunk_overlap: int
    retrieval_k: int
    groq_api_key: str | None
    groq_api_base_url: str
    groq_model: str
    azure_endpoint: str | None
    azure_api_key: str | None
    azure_api_version: str
    embedding_deployment: str | None
    request_timeout_seconds: float = 60.0
    max_retries: int = 2

    @classmethod
    def from_env(cls) -> "Settings":
        chunk_size = int(os.getenv("RAG_CHUNK_SIZE", "1000"))
        chunk_overlap = int(os.getenv("RAG_CHUNK_OVERLAP", "150"))
        retrieval_k = int(os.getenv("RAG_RETRIEVAL_K", "4"))
        request_timeout = float(os.getenv("AI_REQUEST_TIMEOUT_SECONDS", "60"))
        max_retries = int(os.getenv("AI_MAX_RETRIES", "2"))
        if chunk_size < 1:
            raise ValueError("RAG_CHUNK_SIZE must be greater than zero.")
        if chunk_overlap < 0 or chunk_overlap >= chunk_size:
            raise ValueError("RAG_CHUNK_OVERLAP must be non-negative and smaller than RAG_CHUNK_SIZE.")
        if retrieval_k < 1:
            raise ValueError("RAG_RETRIEVAL_K must be greater than zero.")
        if request_timeout < 1:
            raise ValueError("AI_REQUEST_TIMEOUT_SECONDS must be at least 1.")
        if max_retries < 0:
            raise ValueError("AI_MAX_RETRIES must be non-negative.")

        data_dir = Path(os.getenv("RAG_DATA_DIR", str(PROJECT_ROOT / "data")))
        if not data_dir.is_absolute():
            data_dir = PROJECT_ROOT / data_dir

        return cls(
            data_dir=data_dir,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            retrieval_k=retrieval_k,
            groq_api_key=os.getenv("GROQ_API_KEY"),
            groq_api_base_url=os.getenv(
                "GROQ_API_BASE_URL",
                "https://api.groq.com/openai/v1",
            ),
            groq_model=os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"),
            azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
            azure_api_key=os.getenv("AZURE_OPENAI_API_KEY"),
            azure_api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2024-10-21"),
            embedding_deployment=os.getenv("AZURE_OPENAI_EMBEDDING_DEPLOYMENT"),
            request_timeout_seconds=request_timeout,
            max_retries=max_retries,
        )

    @property
    def upload_dir(self) -> Path:
        return self.data_dir / "uploads"

    @property
    def chroma_dir(self) -> Path:
        return self.data_dir / "chroma"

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

    def require_embedding_configuration(self) -> None:
        missing = [
            name
            for name, value in (
                ("AZURE_OPENAI_ENDPOINT", self.azure_endpoint),
                ("AZURE_OPENAI_API_KEY", self.azure_api_key),
                ("AZURE_OPENAI_EMBEDDING_DEPLOYMENT", self.embedding_deployment),
            )
            if not value
        ]
        if missing:
            raise AzureConfigurationError(
                "Set the required Azure OpenAI embedding settings: " + ", ".join(missing)
            )
