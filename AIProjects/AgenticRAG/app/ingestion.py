from pathlib import Path

from app.config import Settings

SUPPORTED_EXTENSIONS = {".pdf", ".docx"}


class DocumentProcessingError(ValueError):
    pass


def load_and_split_document(
    file_path: Path,
    original_filename: str,
    document_id: str,
    settings: Settings,
):
    extension = file_path.suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        raise DocumentProcessingError("Only PDF and DOCX documents are supported.")

    from langchain_community.document_loaders import Docx2txtLoader, PyPDFLoader
    from langchain_text_splitters import RecursiveCharacterTextSplitter

    loader = PyPDFLoader(str(file_path)) if extension == ".pdf" else Docx2txtLoader(str(file_path))
    try:
        pages = loader.load()
    except (OSError, ValueError, KeyError) as error:
        raise DocumentProcessingError(f"Could not read {original_filename}: {error}") from error

    if not pages or not any(page.page_content.strip() for page in pages):
        raise DocumentProcessingError(f"No readable text was found in {original_filename}.")

    for page in pages:
        page.metadata["source"] = original_filename
        page.metadata["document_id"] = document_id

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
        add_start_index=True,
    )
    chunks = splitter.split_documents(pages)
    if not chunks:
        raise DocumentProcessingError(f"No text chunks were created for {original_filename}.")
    return chunks
