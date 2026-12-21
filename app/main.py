"""NetRAG HTTP API and static application."""

from contextlib import asynccontextmanager
from pathlib import Path
import re

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.answer import answer_question
from app.config import settings
from app.ingest import MAX_UPLOAD_BYTES, parse_document, sha256
from app.store import add_document, delete_document, initialize, list_documents, search

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


@asynccontextmanager
async def lifespan(_: FastAPI):
    initialize()
    yield


app = FastAPI(title="NetRAG", description="Grounded Q&A for network engineering documentation", version="0.1.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    top_k: int | None = Field(default=None, ge=1, le=10)


@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
def health():
    return {"status": "ok", "answer_mode": "generated" if settings.llm_base_url and settings.llm_model else "evidence_summary"}


@app.get("/api/documents")
def documents():
    return {"documents": list_documents()}


@app.post("/api/documents")
async def upload_document(file: UploadFile = File(...)):
    filename = Path(file.filename or "upload").name
    if not re.fullmatch(r"[\w .()\-]{1,180}", filename, flags=re.UNICODE):
        raise HTTPException(400, "Filename contains unsupported characters.")
    data = await file.read(MAX_UPLOAD_BYTES + 1)
    try:
        chunks = parse_document(filename, data)
        result = add_document(filename, sha256(data), chunks)
        return result
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.delete("/api/documents/{document_id}")
def remove_document(document_id: int):
    if not delete_document(document_id):
        raise HTTPException(404, "Document not found.")
    return {"deleted": True}


@app.post("/api/ask")
def ask(request: AskRequest):
    sources = search(request.question.strip(), request.top_k or settings.top_k)
    try:
        answer, mode = answer_question(request.question.strip(), sources)
    except RuntimeError as exc:
        raise HTTPException(502, str(exc)) from exc
    return {"answer": answer, "mode": mode, "sources": sources}
