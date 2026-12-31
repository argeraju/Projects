# LangGraph Multi-Agent Document Workflow

A small document-analysis application using LangGraph, GroqCloud, FastAPI,
Pydantic, and Streamlit. Upload a UTF-8 `.txt` document and inspect results from
three sequential agents:

1. **Research** extracts relevant facts and source quotations.
2. **Analysis** organizes those facts into an overview, themes, and findings.
3. **Review** checks the overview and findings against the original text and
   flags unsupported claims.

The workflow state passes the source and each structured agent result forward.
The agents run sequentially so analysis can use the research output and review
can verify the completed summary. The review is a model-assisted check, not a
formal guarantee of factual correctness.

## Setup

Use Python 3.10 or later. From this project directory:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env
```

Set `GROQ_API_KEY` to your GroqCloud API key. The endpoint and model default to
`https://api.groq.com/openai/v1` and `openai/gpt-oss-120b`, matching the
Customer Support AI Agent project. Keep `.env` private; `.env.example` contains
placeholders only.

## Run

Start the API in one terminal:

```powershell
python -m uvicorn app.api:app --reload
```

Start the UI from this project directory in a second terminal:

```powershell
.\.venv\Scripts\Activate.ps1
python -m streamlit run streamlit_app.py
```

The API docs are available at `http://localhost:8000/docs`; Streamlit prints
its URL, normally `http://localhost:8501`. Set `MULTI_AGENT_API_URL` if the UI
should connect to a different API URL.

Uploads must be plain UTF-8 `.txt` files, no larger than 1 MB or 100,000
characters. Documents are processed in memory and are not persisted.

## API

- `GET /health`
- `POST /analyze` — multipart upload with field name `file` and a `.txt` file.

The response contains the `research`, `analysis`, and `review` structured
outputs. Missing Groq configuration returns HTTP 503; invalid uploads have
specific 4xx responses; model/workflow failures return HTTP 502.

## Tests

Tests use a fake structured chat model and do not call GroqCloud:

```powershell
python -m pytest
```
