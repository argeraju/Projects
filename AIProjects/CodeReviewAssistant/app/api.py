import logging
import time
from pathlib import PurePosixPath
from uuid import uuid4

from fastapi import FastAPI, File, HTTPException, UploadFile
from openai import OpenAIError
from starlette.concurrency import run_in_threadpool

from app.config import GroqConfigurationError, Settings
from app.models import ReviewResponse
from app.reviewer import ReviewExecutionError, render_markdown, review_code

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="AI Code Review Assistant")
SUPPORTED_EXTENSIONS = {".py", ".cs"}
MAX_UPLOAD_BYTES = 1_000_000
MAX_SOURCE_CHARACTERS = 100_000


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


@app.post("/review", response_model=ReviewResponse)
async def review_file(file: UploadFile = File(...)) -> ReviewResponse:
    original_filename = file.filename or ""
    filename = PurePosixPath(original_filename.replace("\\", "/")).name
    extension = PurePosixPath(filename).suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=415,
            detail="Only Python (.py) and C# (.cs) source files are supported.",
        )

    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="The source file exceeds the 1 MB limit.")
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded source file is empty.")

    try:
        source = content.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise HTTPException(
            status_code=422, detail="The source file must be valid UTF-8 text."
        ) from error
    if not source.strip():
        raise HTTPException(
            status_code=400, detail="The uploaded source file has no readable code."
        )
    if len(source) > MAX_SOURCE_CHARACTERS:
        raise HTTPException(
            status_code=413,
            detail=f"The source file exceeds the {MAX_SOURCE_CHARACTERS:,}-character limit.",
        )

    try:
        report = await run_in_threadpool(
            review_code, source, filename, Settings.from_env()
        )
    except GroqConfigurationError as error:
        logger.error("%s", error)
        raise HTTPException(status_code=503, detail=str(error)) from error
    except (ReviewExecutionError, OpenAIError) as error:
        logger.exception("Code review failed.")
        raise HTTPException(
            status_code=502, detail="The code review could not be completed."
        ) from error

    return ReviewResponse(report=report, markdown=render_markdown(report))
