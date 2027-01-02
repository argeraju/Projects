import logging
import time
from uuid import uuid4

from fastapi import FastAPI, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from app.config import AzureConfigurationError, GroqConfigurationError, Settings
from app.evaluation import evaluate_answer
from app.ingestion import DocumentProcessingError, SUPPORTED_EXTENSIONS
from app.rag import answer_question, ingest_document

logging.basicConfig(level=logging.INFO)
app = FastAPI(title="Agentic RAG Document Assistant")


@app.middleware("http")
async def add_request_context(request, call_next):
    request_id = request.headers.get("x-request-id") or str(uuid4())
    started = time.perf_counter()
    response = await call_next(request)
    response.headers["x-request-id"] = request_id
    logging.getLogger("app.request").info(
        "request completed method=%s path=%s status=%s latency_ms=%.2f request_id=%s",
        request.method,
        request.url.path,
        response.status_code,
        (time.perf_counter() - started) * 1000,
        request_id,
    )
    return response


class QuestionRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)


class EvaluationRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    answer: str = Field(min_length=1, max_length=10000)
    contexts: list[str] = Field(min_length=1)
    reference: str = Field(min_length=1, max_length=10000)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/documents")
async def upload_document(file: UploadFile = File(...)) -> dict[str, object]:
    original_filename = file.filename or ""
    extension = (
        "." + original_filename.rsplit(".", 1)[-1].lower()
        if "." in original_filename
        else ""
    )
    if extension not in SUPPORTED_EXTENSIONS:
        raise HTTPException(status_code=415, detail="Only PDF and DOCX documents are supported.")

    try:
        settings = Settings.from_env()
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    document_id = str(uuid4())
    stored_path = settings.upload_dir / f"{document_id}{extension}"
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded document is empty.")

    stored_path.write_bytes(content)
    ingestion_succeeded = False
    try:
        chunk_count = await run_in_threadpool(
            ingest_document, stored_path, original_filename, document_id, settings
        )
    except DocumentProcessingError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except AzureConfigurationError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    else:
        ingestion_succeeded = True
    finally:
        if not ingestion_succeeded:
            stored_path.unlink(missing_ok=True)

    return {
        "document_id": document_id,
        "filename": original_filename,
        "chunks_indexed": chunk_count,
    }


@app.post("/ask")
def ask_question(request: QuestionRequest) -> dict[str, object]:
    try:
        return answer_question(request.question, Settings.from_env())
    except GroqConfigurationError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    except AzureConfigurationError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@app.post("/evaluate")
def evaluate(request: EvaluationRequest) -> dict[str, object]:
    try:
        scores = evaluate_answer(
            request.question,
            request.answer,
            request.contexts,
            request.reference,
            Settings.from_env(),
        )
    except AzureConfigurationError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    except GroqConfigurationError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    return {"scores": scores}
