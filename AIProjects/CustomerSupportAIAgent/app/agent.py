import json
import logging
from typing import Any

from openai import OpenAI

from app import config
from app.tools import dispatch_tool

logger = logging.getLogger(__name__)
MAX_TOOL_ROUNDS = 5

TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "get_customer_details",
            "description": "Retrieve a customer's name and email by customer ID.",
            "parameters": {
                "type": "object",
                "properties": {"customer_id": {"type": "string"}},
                "required": ["customer_id"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_products",
            "description": "Search the product catalog by name or description.",
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_support_ticket",
            "description": "Propose a support ticket. The user must confirm before it is created.",
            "parameters": {
                "type": "object",
                "properties": {
                    "customer_id": {"type": "string"},
                    "issue": {"type": "string"},
                },
                "required": ["customer_id", "issue"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_ticket_status",
            "description": "Retrieve status and details for a support ticket by ticket ID.",
            "parameters": {
                "type": "object",
                "properties": {"ticket_id": {"type": "string"}},
                "required": ["ticket_id"],
                "additionalProperties": False,
            },
        },
    },
]


class AgentConfigurationError(RuntimeError):
    pass


class AgentResponseError(RuntimeError):
    pass


class SupportAgent:
    def __init__(self, client: Any = None, db_path: str | None = None):
        self.db_path = db_path
        self.model = config.GROQ_MODEL
        if client is None:
            required = {
                "GROQ_API_KEY": config.GROQ_API_KEY,
                "GROQ_MODEL": self.model,
            }
            missing = [name for name, value in required.items() if not value]
            if missing:
                raise AgentConfigurationError(
                    "Groq is not configured. Set: " + ", ".join(missing)
                )
            client = OpenAI(
                base_url=config.GROQ_API_BASE_URL,
                api_key=config.GROQ_API_KEY,
            )
        self.client = client

    def respond(
        self,
        user_message: str,
        pending_ticket: dict[str, Any] | None = None,
        conversation_history: list[dict[str, str]] | None = None,
    ) -> dict[str, Any]:
        confirmation = user_message.strip().lower()
        if pending_ticket and confirmation in {
            "yes",
            "y",
            "confirm",
            "confirmed",
            "create it",
            "go ahead",
            "please create it",
        }:
            try:
                ticket = dispatch_tool(
                    "create_support_ticket",
                    pending_ticket,
                    self.db_path,
                )
            except (ValueError, TypeError) as error:
                return {
                    "answer": str(error),
                    "tool_results": [{"tool": "create_support_ticket", "result": {"error": str(error)}}],
                    "pending_ticket": None,
                }
            return {
                "answer": f"Ticket {ticket['ticket_id']} was created.",
                "tool_results": [{"tool": "create_support_ticket", "result": ticket}],
                "pending_ticket": None,
            }

        if pending_ticket and confirmation in {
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

        messages = [
            {
                "role": "system",
                "content": (
                    "You are a customer support assistant. Always use the conversation "
                    "history as context. Never ask for a customer ID or issue again if "
                    "it already appears in an earlier user or assistant message. "
                    "Extract CUST-1001-style IDs and the issue description from context "
                    "before asking a clarifying question. Use tools for customer, "
                    "product, and ticket data. If CUST-1001 is mentioned, call "
                    "get_customer_details without asking the user to repeat it. "
                    "For headset issues, preserve the issue as a concise support ticket "
                    "description such as 'Headset is not working'. Never claim a ticket "
                    "was created until the user explicitly confirms it."
                ),
            },
        ]
        if conversation_history:
            for item in conversation_history[-20:]:
                role = item.get("role")
                content = item.get("content")
                if role in {"user", "assistant"} and isinstance(content, str):
                    messages.append({"role": role, "content": content})
        messages.append({"role": "user", "content": user_message})
        tool_results: list[dict[str, Any]] = []

        for _ in range(MAX_TOOL_ROUNDS):
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                tools=TOOL_DEFINITIONS,
                tool_choice="auto",
            )
            if isinstance(response, str):
                raise AgentResponseError(
                    "The configured model endpoint returned plain text instead of "
                    "the expected chat-completion response. Check that it is an "
                    "active OpenAI-compatible chat-completions endpoint."
                )

            message = response.choices[0].message
            if not message.tool_calls:
                return {
                    "answer": message.content or "I couldn't generate a response.",
                    "tool_results": tool_results,
                    "pending_ticket": None,
                }

            messages.append(message.model_dump(exclude_none=True))
            for tool_call in message.tool_calls:
                name = tool_call.function.name
                arguments = json.loads(tool_call.function.arguments)
                if name == "create_support_ticket":
                    logger.info("Ticket creation awaits user confirmation")
                    return {
                        "answer": "Please review and confirm this support ticket.",
                        "tool_results": tool_results,
                        "pending_ticket": arguments,
                    }

                try:
                    result = dispatch_tool(name, arguments, self.db_path)
                except (ValueError, TypeError) as error:
                    logger.warning("Tool %s rejected its arguments: %s", name, error)
                    result = {"error": str(error)}
                except Exception:
                    logger.exception("Tool %s failed", name)
                    result = {"error": "The requested support tool failed."}

                logger.info("Executed support tool: %s", name)
                tool_results.append({"tool": name, "result": result})
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": json.dumps(result),
                    }
                )

        logger.error("Agent reached the maximum tool-call rounds")
        return {
            "answer": "I couldn't complete the request after several tool calls.",
            "tool_results": tool_results,
            "pending_ticket": None,
        }
