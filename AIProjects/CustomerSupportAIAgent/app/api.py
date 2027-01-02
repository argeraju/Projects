import logging
import time
from contextlib import asynccontextmanager
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from app.agent import AgentConfigurationError, AgentResponseError, SupportAgent
from app.database import initialize_database
from app.tools import (
    get_customer_details,
    get_ticket_status,
    search_products,
    create_support_ticket,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    initialize_database()
    yield


app = FastAPI(title="Customer Support Agent", lifespan=lifespan)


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


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    pending_ticket: dict[str, Any] | None = None
    conversation_history: list[dict[str, str]] = Field(default_factory=list)


class TicketConfirmation(BaseModel):
    customer_id: str
    issue: str = Field(min_length=1, max_length=2000)
    confirm: bool


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/customers/{customer_id}")
def customer_details(customer_id: str) -> dict[str, Any]:
    try:
        return get_customer_details(customer_id)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@app.get("/products/search")
def product_search(query: str) -> list[dict[str, Any]]:
    try:
        return search_products(query)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@app.get("/tickets/{ticket_id}")
def ticket_status(ticket_id: str) -> dict[str, Any]:
    try:
        return get_ticket_status(ticket_id)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@app.post("/chat")
def chat(request: ChatRequest) -> dict[str, Any]:
    try:
        confirmation = request.message.strip().lower()
        affirmative = confirmation in {
            "yes",
            "y",
            "confirm",
            "confirmed",
            "create it",
            "go ahead",
            "please create it",
        }
        if request.pending_ticket and affirmative:
            ticket = create_support_ticket(
                request.pending_ticket["customer_id"],
                request.pending_ticket["issue"],
            )
            return {
                "answer": f"Ticket {ticket['ticket_id']} was created.",
                "tool_results": [
                    {"tool": "create_support_ticket", "result": ticket}
                ],
                "pending_ticket": None,
            }
        if request.pending_ticket and confirmation in {
            "no",
            "n",
            "cancel",
            "don't create it",
            "do not create it",
        }:
            return {
                "answer": "The support ticket was cancelled.",
                "tool_results": [],
                "pending_ticket": None,
            }
        return SupportAgent().respond(
            request.message,
            pending_ticket=request.pending_ticket,
            conversation_history=request.conversation_history,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except AgentConfigurationError as error:
        logger.error("%s", error)
        raise HTTPException(status_code=503, detail=str(error)) from error
    except AgentResponseError as error:
        logger.error("%s", error)
        raise HTTPException(status_code=502, detail=str(error)) from error
    except Exception as error:
        logger.exception("Chat request failed")
        raise HTTPException(status_code=502, detail="The AI service request failed.") from error


@app.post("/tickets")
def confirm_ticket(request: TicketConfirmation) -> dict[str, Any]:
    if not request.confirm:
        raise HTTPException(
            status_code=400,
            detail="Explicit confirmation is required to create a support ticket.",
        )
    try:
        ticket = create_support_ticket(request.customer_id, request.issue)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    logger.info("Support ticket created after explicit confirmation")
    return ticket
