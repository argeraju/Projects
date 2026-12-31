# AI-Powered SQL Assistant

A small text-to-SQL demo built with FastAPI, GroqCloud, SQLAlchemy, SQLite,
SQLGlot, and Streamlit. The sample sales database contains customers,
products, orders, and order items.

## Safety and behavior

- Reads table and column metadata dynamically from the local database.
- Uses GroqCloud function calling to generate one SQLite query and a simple
  explanation.
- Parses SQL with SQLGlot and accepts only a single `SELECT` query that
  references known database tables.
- Adds or clamps a visible 500-row limit before presenting generated SQL.
- Requires explicit user approval before execution, and validates the SQL
  again on the API execution endpoint.
- Opens execution connections with SQLite `mode=ro` and `query_only=ON`.
- Rejects DDL, DML, PRAGMA, multiple statements, and access to unknown tables.

This is a local learning example, not a substitute for application-level
authorization or isolation in a multi-user production service.

## Setup

Use Python 3.10 or later:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env
```

Set `GROQ_API_KEY` in `.env`. The endpoint and model default to
`https://api.groq.com/openai/v1` and `openai/gpt-oss-120b`, matching the
Customer Support AI Agent project. The database path defaults to
`data/sales.db`; override it with `SQL_ASSISTANT_DATABASE_PATH` if needed. The
sample database is created and seeded on API startup. Never commit real credentials.

## Run

From the project directory, start the API:

```powershell
python -m uvicorn app.api:app --reload
```

In another terminal, launch the Streamlit interface:

```powershell
.\.venv\Scripts\Activate.ps1
python -m streamlit run streamlit_app.py
```

Use the Streamlit URL printed in the terminal. The REST API documentation is
available at `http://localhost:8000/docs`.

## API

- `GET /health`
- `GET /schema`
- `POST /query/generate` with `{"question": "Which products sold most?"}`
- `POST /query/execute` with `{"sql": "SELECT ...", "approved": true}`

The execute endpoint rejects requests without explicit approval and independently
validates every SQL statement.

## Tests

```powershell
python -m pytest
```
