# NetRAG — Network Engineering RAG Copilot

NetRAG is a local-first assistant for network engineering documentation. Add runbooks, standards, design notes, and troubleshooting guides; ask a question; inspect the exact passages behind every answer.

## What it does

- Ingests PDF, Markdown, and plain-text documents into a local SQLite library.
- Splits content on headings and paragraph boundaries, retaining document and page/section metadata.
- Ranks evidence with a lightweight BM25 search, including useful exact-match behavior for commands, interface names, and RFC numbers.
- Produces grounded answers through any OpenAI-compatible chat endpoint (including local endpoints). If no model is configured, it returns a clearly labeled evidence summary.
- Shows retrieved source passages and supports deletion of indexed documents.

## Quick start

Requires Python 3.11 or newer.

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000. You can use the search and evidence-summary mode without credentials. To generate model-written answers, set `LLM_BASE_URL`, `LLM_MODEL`, and (when required by the provider) `LLM_API_KEY` in `.env`.

Example for a local Ollama OpenAI-compatible endpoint:

```dotenv
LLM_BASE_URL=http://localhost:11434/v1
LLM_MODEL=your-instruct-model
LLM_API_KEY=ollama
```

## Project layout

```text
app/          FastAPI endpoints, ingestion, retrieval, and answer generation
static/       Single-page user interface
data/         Local SQLite database (created at first run; git-ignored)
```

## Design notes

NetRAG is intentionally read-only with respect to network devices: it answers from supplied documentation and never connects to routers or switches. Treat generated configuration as a draft that requires peer review and validation in a lab. The answer prompt treats retrieved document text as untrusted evidence, not instructions.

Current MVP limits: text-based PDFs only (scanned PDFs need OCR), one local document library, and lexical retrieval (no embedding service required). The storage and retrieval seams are isolated for adding embeddings, access controls, and evaluation datasets later.

## Configuration

See `.env.example` for supported settings. The default database path is `data/netrag.sqlite3` and default retrieval count is 5.
