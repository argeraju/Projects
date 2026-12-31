import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent

_env_file = PROJECT_ROOT / ".env"
if _env_file.is_file():
    load_dotenv(_env_file)


class AzureConfigurationError(ValueError):
    pass


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    chunk_size: int
    chunk_overlap: int
    retrieval_k: int
    azure_endpoint: str | None
    azure_api_key: str | None
    azure_api_version: str
    chat_deployment: str | None
    embedding_deployment: str | None

    @classmethod
    def from_env(cls) -> "Settings":
        chunk_size = int(os.getenv("RAG_CHUNK_SIZE", "1000"))
        chunk_overlap = int(os.getenv("RAG_CHUNK_OVERLAP", "150"))
        retrieval_k = int(os.getenv("RAG_RETRIEVAL_K", "4"))
        if chunk_size < 1:
            raise ValueError("RAG_CHUNK_SIZE must be greater than zero.")
        if chunk_overlap < 0 or chunk_overlap >= chunk_size:
            raise ValueError("RAG_CHUNK_OVERLAP must be non-negative and smaller than RAG_CHUNK_SIZE.")
        if retrieval_k < 1:
            raise ValueError("RAG_RETRIEVAL_K must be greater than zero.")

        data_dir = Path(os.getenv("RAG_DATA_DIR", str(PROJECT_ROOT / "data")))
        if not data_dir.is_absolute():
            data_dir = PROJECT_ROOT / data_dir

        return cls(
            data_dir=data_dir,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            retrieval_k=retrieval_k,
            azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
            azure_api_key=os.getenv("AZURE_OPENAI_API_KEY"),
            azure_api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2024-10-21"),
            chat_deployment=os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT"),
            embedding_deployment=os.getenv("AZURE_OPENAI_EMBEDDING_DEPLOYMENT"),
        )

    @property
    def upload_dir(self) -> Path:
        return self.data_dir / "uploads"

    @property
    def chroma_dir(self) -> Path:
        return self.data_dir / "chroma"

    def require_azure_configuration(self) -> None:
        missing = [
            name
            for name, value in (
                ("AZURE_OPENAI_ENDPOINT", self.azure_endpoint),
                ("AZURE_OPENAI_API_KEY", self.azure_api_key),
                ("AZURE_OPENAI_CHAT_DEPLOYMENT", self.chat_deployment),
                ("AZURE_OPENAI_EMBEDDING_DEPLOYMENT", self.embedding_deployment),
            )
            if not value
        ]
        if missing:
            raise AzureConfigurationError(
                "Set the required Azure OpenAI settings: " + ", ".join(missing)
            )
