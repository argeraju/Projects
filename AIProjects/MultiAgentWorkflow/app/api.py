import logging
import time
from uuid import uuid4

from fastapi import FastAPI, File, HTTPException, UploadFile

from app.config import GroqConfigurationError
from app.models import AnalysisRun
from app.workflow import WorkflowExecutionError, analyze_document

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="LangGraph Multi-Agent Document Workflow")
MAX_DOCUMENT_BYTES = 1_000_000
MAX_DOCUMENT_CHARACTERS = 100_000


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


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/analyze", response_model=AnalysisRun)
async def analyze(file: UploadFile = File(...)) -> AnalysisRun:
    filename = file.filename or ""
    if not filename.lower().endswith(".txt"):
        raise HTTPException(status_code=415, detail="Only plain text (.txt) files are supported.")

    content = await file.read(MAX_DOCUMENT_BYTES + 1)
    if len(content) > MAX_DOCUMENT_BYTES:
        raise HTTPException(status_code=413, detail="The document exceeds the 1 MB upload limit.")
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded document is empty.")
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise HTTPException(status_code=422, detail="The document must be valid UTF-8 text.") from error
    if len(text) > MAX_DOCUMENT_CHARACTERS:
        raise HTTPException(
            status_code=413,
            detail=f"The document exceeds the {MAX_DOCUMENT_CHARACTERS:,}-character limit.",
        )
    if not text.strip():
        raise HTTPException(status_code=400, detail="The uploaded document has no readable text.")

    try:
        return analyze_document(text)
    except GroqConfigurationError as error:
        logger.error("%s", error)
        raise HTTPException(status_code=503, detail=str(error)) from error
    except WorkflowExecutionError as error:
        logger.error("Document analysis failed: %s", error)
        raise HTTPException(status_code=502, detail=str(error)) from error
