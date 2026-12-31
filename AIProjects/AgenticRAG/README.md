# Agentic RAG Document Assistant

A local document-question-answering application built with FastAPI, LangChain,
ChromaDB, Azure OpenAI, Streamlit, and RAGAS. Upload PDF and DOCX files, index
their text as chunks, ask grounded questions, inspect source references, and
evaluate an answer against an expected answer.

## Features

- Extract text from PDF and Word (`.docx`) files.
- Configure chunk size, overlap, and retrieval count through environment variables.
- Generate and persist embeddings in a local ChromaDB directory.
- Answer questions from retrieved excerpts and cite them with numbered references.
- Return an explicit abstention when no chunks are retrieved; the model is also
  instructed not to guess when retrieved excerpts do not support an answer.
- Evaluate a response with RAGAS faithfulness, answer relevancy, context
  precision, and context recall metrics.
- Keep document uploads and the vector database under local `data/`.

## Setup

Use Python 3.10 or later. From this project directory:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env
```

Set your Azure OpenAI endpoint and key, plus the names of chat and embedding
deployments available in your Azure resource. `AZURE_OPENAI_API_VERSION` defaults
to `2024-10-21`. The app does not need credentials for `/health`, but document
indexing, question answering, and evaluation do.

Optional settings:

| Variable | Default | Description |
| --- | --- | --- |
| `RAG_DATA_DIR` | `data` | Local upload and ChromaDB root |
| `RAG_CHUNK_SIZE` | `1000` | Maximum chunk length |
| `RAG_CHUNK_OVERLAP` | `150` | Text overlap between chunks |
| `RAG_RETRIEVAL_K` | `4` | Number of chunks retrieved per question |

Keep `.env` private; `.env.example` contains placeholders only.

## Run

Start the API in one PowerShell terminal:

```powershell
python -m uvicorn app.api:app --reload
```

Start the Streamlit UI in another terminal in the same project directory:

```powershell
.\.venv\Scripts\Activate.ps1
python -m streamlit run streamlit_app.py
```

The API docs are at `http://localhost:8000/docs`; Streamlit prints its URL,
normally `http://localhost:8501`. Set `RAG_API_URL` if the UI should connect to
an API at a different URL.

## API

- `GET /health`
- `POST /documents` — multipart upload with field name `file` (`.pdf` or `.docx`)
- `POST /ask` — `{"question": "What does the policy say?"}`
- `POST /evaluate` — question, generated answer, retrieved `contexts`, and an
  expected `reference` answer

The `/ask` response includes the answer, retrieved context strings, and
references containing each document name and (for PDFs) page number. The
evaluation endpoint requires a reference answer because RAGAS context precision
and recall are reference-based.

## Tests

```powershell
python -m pytest
```
