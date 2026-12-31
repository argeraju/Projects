# AI Code Review Assistant

A lightweight code-review app for Python and C# files, built with FastAPI,
GroqCloud structured outputs, Pydantic, and Streamlit. It reports actionable
bugs, code-quality issues, security concerns, performance improvements, and
suggested unit tests, with Markdown export.

Uploaded source is treated as untrusted text and is **never executed**. Reviews
are AI-generated suggestions, not a substitute for human review. Findings
include a confidence label; speculative security concerns must not be presented
as confirmed vulnerabilities.

## Setup

Use Python 3.10 or later. From this directory:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env
```

Set `GROQ_API_KEY` in `.env`. The endpoint and model default to
`https://api.groq.com/openai/v1` and `openai/gpt-oss-120b`, matching the
Customer Support AI Agent project. Keep `.env` private; `.env.example` contains
placeholders only.

## Run

Start the API in one PowerShell terminal:

```powershell
python -m uvicorn app.api:app --reload
```

Start the Streamlit UI in a second terminal from this directory:

```powershell
.\.venv\Scripts\Activate.ps1
python -m streamlit run streamlit_app.py
```

The API docs are at `http://localhost:8000/docs`; Streamlit prints its URL,
normally `http://localhost:8501`. Set `CODE_REVIEW_API_URL` to use a different
API URL.

## API

- `GET /health`
- `POST /review` — multipart upload with field name `file` (`.py` or `.cs`)

Uploads are limited to 1 MB and must be UTF-8 text. The response contains a
structured report and its Markdown rendering. Findings include category,
severity, confidence, filename, optional one-based line number, explanation,
and suggested improvement.

## Tests

```powershell
python -m pytest
```
