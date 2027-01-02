import logging
import time
from contextlib import asynccontextmanager
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, StrictBool
from sqlalchemy.exc import SQLAlchemyError

from app.database import initialize_database, read_schema
from app.query_service import (
    AIConfigurationError,
    AIResponseError,
    execute_approved_query,
    generate_query,
)
from app.sql_security import QueryRejected

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    initialize_database()
    yield


app = FastAPI(title="AI SQL Assistant", lifespan=lifespan)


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


class GenerateRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)


class ExecuteRequest(BaseModel):
    sql: str = Field(min_length=1, max_length=10_000)
    approved: StrictBool


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/schema")
def schema() -> dict[str, Any]:
    return {"tables": read_schema()}


@app.post("/query/generate")
def query_generate(request: GenerateRequest) -> dict[str, str]:
    question = request.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="A natural-language question is required.")
    try:
        return generate_query(question)
    except AIConfigurationError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    except QueryRejected as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except AIResponseError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error


@app.post("/query/execute")
def query_execute(request: ExecuteRequest) -> dict[str, Any]:
    try:
        return execute_approved_query(request.sql, request.approved)
    except QueryRejected as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except SQLAlchemyError as error:
        logger.exception("Approved SQL query execution failed")
        raise HTTPException(
            status_code=400,
            detail="SQLite rejected the approved query.",
        ) from error
