# Customer Support AI Agent

A small customer-support assistant built with FastAPI, the MCP Python SDK,
Groq, SQLite, and Streamlit. The seeded database contains mock
customers, products, and support tickets.

## Features

- Search customer details, products, and ticket status with natural language.
- Expose the four support operations as MCP tools.
- Display tool execution results in the chat interface.
- Require an explicit user confirmation before creating a support ticket.
- Provide REST endpoints for health, customer, product, ticket, and chat requests.

The MCP server and agent share the same Python tool handlers. This keeps local
development simple while making the tools independently available over the MCP
server's standard input/output transport.

## Setup

Use Python 3.10 or later.

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env.dev
notepad .env.dev
```

Replace the `GROQ_API_KEY` placeholder in `.env.dev` with your own Groq API
key. This is the only required variable, and only for `/chat`. `GROQ_MODEL`
and `GROQ_API_BASE_URL` are optional; they default to `openai/gpt-oss-120b`
and `https://api.groq.com/openai/v1`. `SUPPORT_DB_PATH` is also optional and
defaults to `data/support.db`. The API loads `.env.dev` preferentially and
falls back to `.env` if `.env.dev` is absent. `.env.example` contains
placeholders only; never put real credentials in it or commit `.env.dev`.
The API remains usable for direct customer, product, and ticket lookups
without model credentials.

## Run

Run these commands from the project directory with the virtual environment
activated. If you have not installed dependencies or configured `.env` yet,
complete the steps in [Setup](#setup) first.

In the first PowerShell terminal, start the REST API:

```powershell
python -m uvicorn app.api:app --reload
```

Using `python -m` avoids stale Windows command launchers if the virtual
environment was moved or copied from another directory.

The API is available at `http://localhost:8000`; its interactive docs are at
`http://localhost:8000/docs`.

Open a second PowerShell terminal in the project directory. Virtual environment
activation applies only to the terminal where it was run, so activate it there
as well, then launch the chat UI:

```powershell
.\.venv\Scripts\Activate.ps1
python -m streamlit run streamlit_app.py
```

Open the Streamlit URL printed in the terminal (normally
`http://localhost:8501`). Keep both terminals running while using the app; press
`Ctrl+C` in each terminal to stop its server.

The SQLite database is initialized and seeded on API startup. By default it is
created at `data/support.db`; override this with `SUPPORT_DB_PATH`.

Run the MCP server separately when connecting an MCP client:

```powershell
python -m app.mcp_server
```

It uses the MCP SDK's standard input/output transport. The exposed tools are
`get_customer_details(customer_id)`, `search_products(query)`,
`create_support_ticket(customer_id, issue)`, and
`get_ticket_status(ticket_id)`.

## REST endpoints

- `GET /health`
- `GET /customers/{customer_id}`
- `GET /products/search?query=...`
- `GET /tickets/{ticket_id}`
- `POST /chat` with `{"message": "..."}`
- `POST /tickets` with `{"customer_id": "...", "issue": "...", "confirm": true}`

## Tests

```powershell
python -m pytest
```
