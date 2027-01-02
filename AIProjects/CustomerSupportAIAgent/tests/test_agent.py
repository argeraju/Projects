from types import SimpleNamespace

from app.agent import AgentConfigurationError, AgentResponseError, SupportAgent
from app import config
from app.database import database_connection, initialize_database


class FakeClient:
    def __init__(self, tool_name, arguments):
        tool_call = SimpleNamespace(
            id="call-1",
            function=SimpleNamespace(name=tool_name, arguments=arguments),
        )
        message = SimpleNamespace(
            content=None,
            tool_calls=[tool_call],
            model_dump=lambda exclude_none=True: {"role": "assistant", "tool_calls": []},
        )
        self.chat = SimpleNamespace(
            completions=SimpleNamespace(
                create=lambda **kwargs: SimpleNamespace(
                    choices=[SimpleNamespace(message=message)]
                )
            )
        )


def test_agent_returns_ticket_proposal_without_creating_ticket(tmp_path):
    db_path = tmp_path / "agent.db"
    initialize_database(db_path)
    agent = SupportAgent(
        client=FakeClient(
            "create_support_ticket",
            '{"customer_id":"CUST-1001","issue":"Cannot sign in"}',
        ),
        db_path=str(db_path),
    )

    response = agent.respond("Please open a ticket because I cannot sign in.")

    with database_connection(db_path) as connection:
        ticket_count = connection.execute("SELECT COUNT(*) FROM tickets").fetchone()[0]
    assert response["pending_ticket"] == {
        "customer_id": "CUST-1001",
        "issue": "Cannot sign in",
    }
    assert ticket_count == 2


def test_agent_creates_ticket_after_explicit_confirmation(tmp_path):
    db_path = tmp_path / "agent.db"
    initialize_database(db_path)
    agent = SupportAgent(client=FakeClient("unused", "{}"), db_path=str(db_path))
    pending_ticket = {
        "customer_id": "CUST-1001",
        "issue": "Headset is not working",
    }

    response = agent.respond("yes", pending_ticket=pending_ticket)

    assert response["pending_ticket"] is None
    assert "was created" in response["answer"]
    assert response["tool_results"][0]["result"]["status"] == "open"


def test_agent_prompt_includes_conversation_context(monkeypatch):
    captured = {}

    def create(**kwargs):
        captured.update(kwargs)
        message = SimpleNamespace(
            content="I have CUST-1001 and will open the headset ticket.",
            tool_calls=[],
            model_dump=lambda exclude_none=True: {"role": "assistant", "content": "done"},
        )
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])

    client = SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=create))
    )
    agent = SupportAgent(client=client)

    agent.respond(
        "The headset is not working",
        conversation_history=[
            {"role": "user", "content": "CUST-1001 is my customer ID"},
            {"role": "assistant", "content": "I found your account."},
        ],
    )

    messages = captured["messages"]
    assert messages[1]["content"] == "CUST-1001 is my customer ID"
    assert messages[2]["content"] == "I found your account."
    assert "Never ask for a customer ID" in messages[0]["content"]


def test_agent_rejects_plain_text_instead_of_chat_completion():
    client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(create=lambda **kwargs: "  Hello there.  ")
        )
    )
    agent = SupportAgent(client=client)

    try:
        agent.respond("Hi")
    except AgentResponseError as error:
        assert "expected chat-completion response" in str(error)
    else:
        raise AssertionError("Agent should reject plain-text endpoint responses")


def test_agent_requires_groq_api_key(monkeypatch):
    monkeypatch.setattr(config, "GROQ_API_KEY", None)

    try:
        SupportAgent()
    except AgentConfigurationError as error:
        assert "GROQ_API_KEY" in str(error)
    else:
        raise AssertionError("SupportAgent should require GROQ_API_KEY")


def test_agent_configures_groq_openai_client(monkeypatch):
    client_marker = object()
    client_options = {}

    def create_client(**kwargs):
        client_options.update(kwargs)
        return client_marker

    monkeypatch.setattr(config, "GROQ_API_KEY", "test-key")
    monkeypatch.setattr("app.agent.OpenAI", create_client)

    agent = SupportAgent()

    assert agent.client is client_marker
    assert client_options == {
        "base_url": config.GROQ_API_BASE_URL,
        "api_key": "test-key",
        "timeout": 60.0,
        "max_retries": 2,
    }
