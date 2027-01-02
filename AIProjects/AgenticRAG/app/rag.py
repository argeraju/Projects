from pathlib import Path
from typing import Any

from app.config import Settings
from app.ingestion import load_and_split_document
from app.prompts import RAG_SYSTEM_PROMPT

NO_ANSWER = "I couldn't find relevant information in the uploaded documents to answer that question."


def _get_embeddings(settings: Settings):
    settings.require_embedding_configuration()
    from langchain_openai import AzureOpenAIEmbeddings

    return AzureOpenAIEmbeddings(
        azure_deployment=settings.embedding_deployment,
        azure_endpoint=settings.azure_endpoint,
        api_key=settings.azure_api_key,
        api_version=settings.azure_api_version,
        max_retries=settings.max_retries,
    )


def get_vector_store(settings: Settings):
    from langchain_chroma import Chroma

    settings.chroma_dir.mkdir(parents=True, exist_ok=True)
    return Chroma(
        collection_name="uploaded_documents",
        embedding_function=_get_embeddings(settings),
        persist_directory=str(settings.chroma_dir),
    )


def get_chat_model(settings: Settings):
    settings.require_groq_configuration()
    from langchain_openai import ChatOpenAI

    return ChatOpenAI(
        model=settings.groq_model,
        base_url=settings.groq_api_base_url,
        api_key=settings.groq_api_key,
        temperature=0,
        request_timeout=settings.request_timeout_seconds,
        max_retries=settings.max_retries,
    )


def ingest_document(
    file_path: Path,
    original_filename: str,
    document_id: str,
    settings: Settings,
) -> int:
    chunks = load_and_split_document(file_path, original_filename, document_id, settings)
    ids = get_vector_store(settings).add_documents(chunks)
    return len(ids)


def answer_question(question: str, settings: Settings) -> dict[str, Any]:
    cleaned_question = question.strip()
    if not cleaned_question:
        raise ValueError("Question cannot be empty.")

    documents = get_vector_store(settings).similarity_search(
        cleaned_question,
        k=settings.retrieval_k,
    )
    if not documents:
        return {
            "question": cleaned_question,
            "answer": NO_ANSWER,
            "sources": [],
            "contexts": [],
        }

    sources = []
    contexts = []
    context_sections = []
    for index, document in enumerate(documents, start=1):
        metadata = document.metadata
        source = {
            "reference": index,
            "document": metadata.get("source", "Unknown document"),
            "page": metadata.get("page", None),
        }
        if source["page"] is not None:
            source["page"] = int(source["page"]) + 1
        sources.append(source)
        contexts.append(document.page_content)
        page_reference = f", page {source['page']}" if source["page"] is not None else ""
        context_sections.append(
            f"[{index}] {source['document']}{page_reference}\n{document.page_content}"
        )

    prompt = (
        RAG_SYSTEM_PROMPT
        + "\n\n"
        f"Document excerpts:\n{chr(10).join(context_sections)}\n\n"
        f"Question: {cleaned_question}\nAnswer:"
    )
    response = get_chat_model(settings).invoke(prompt)
    if not isinstance(response.content, str):
        raise RuntimeError("The chat model returned a non-text answer.")
    return {
        "question": cleaned_question,
        "answer": response.content,
        "sources": sources,
        "contexts": contexts,
    }
