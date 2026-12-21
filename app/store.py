"""SQLite-backed document library and BM25 retrieval."""

from collections import Counter
from datetime import datetime, timezone
import math
import re
import sqlite3
from pathlib import Path

from app.config import settings
from app.ingest import Chunk

TOKEN_RE = re.compile(r"[a-zA-Z0-9_./:-]+")


def _connect() -> sqlite3.Connection:
    settings.db_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(settings.db_path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys=ON")
    return connection


def initialize() -> None:
    with _connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS documents (
            id INTEGER PRIMARY KEY,
            filename TEXT NOT NULL,
            sha256 TEXT NOT NULL UNIQUE,
            created_at TEXT NOT NULL,
            chunk_count INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS chunks (
            id INTEGER PRIMARY KEY,
            document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
            ordinal INTEGER NOT NULL,
            section TEXT NOT NULL,
            page INTEGER,
            content TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS chunks_document_id ON chunks(document_id);
        """)


def add_document(filename: str, digest: str, chunks: list[Chunk]) -> dict:
    with _connect() as db:
        existing = db.execute("SELECT id, filename, chunk_count FROM documents WHERE sha256=?", (digest,)).fetchone()
        if existing:
            return {"id": existing["id"], "filename": existing["filename"], "chunks": existing["chunk_count"], "duplicate": True}
        cursor = db.execute(
            "INSERT INTO documents(filename, sha256, created_at, chunk_count) VALUES (?, ?, ?, ?)",
            (filename, digest, datetime.now(timezone.utc).isoformat(), len(chunks)),
        )
        document_id = cursor.lastrowid
        db.executemany(
            "INSERT INTO chunks(document_id, ordinal, section, page, content) VALUES (?, ?, ?, ?, ?)",
            [(document_id, i, c.section, c.page, c.content) for i, c in enumerate(chunks)],
        )
        return {"id": document_id, "filename": filename, "chunks": len(chunks), "duplicate": False}


def list_documents() -> list[dict]:
    with _connect() as db:
        return [dict(row) for row in db.execute("SELECT id, filename, created_at, chunk_count FROM documents ORDER BY created_at DESC")]


def delete_document(document_id: int) -> bool:
    with _connect() as db:
        cursor = db.execute("DELETE FROM documents WHERE id=?", (document_id,))
        return cursor.rowcount > 0


def search(query: str, limit: int = 5) -> list[dict]:
    terms = [t.lower() for t in TOKEN_RE.findall(query)]
    if not terms:
        return []
    with _connect() as db:
        rows = db.execute("""
            SELECT c.id, c.document_id, d.filename, c.ordinal, c.section, c.page, c.content
            FROM chunks c JOIN documents d ON d.id=c.document_id
        """).fetchall()
    if not rows:
        return []
    tokenized = [[t.lower() for t in TOKEN_RE.findall(row["content"])] for row in rows]
    n = len(rows)
    avgdl = sum(map(len, tokenized)) / n or 1
    dfs = Counter(term for tokens in tokenized for term in set(tokens))
    scores = []
    for row, tokens in zip(rows, tokenized):
        counts = Counter(tokens)
        dl = len(tokens) or 1
        score = 0.0
        for term in terms:
            tf = counts[term]
            if not tf:
                continue
            idf = math.log(1 + (n - dfs[term] + 0.5) / (dfs[term] + 0.5))
            score += idf * (tf * 2.2) / (tf + 1.2 * (0.25 + 0.75 * dl / avgdl))
        # Reward a full phrase and exact technical tokens without changing the BM25 base.
        content_lower = row["content"].lower()
        if query.lower() in content_lower:
            score += 1.5
        scores.append((score, row))
    scores.sort(key=lambda item: item[0], reverse=True)
    return [
        {"id": row["id"], "document_id": row["document_id"], "filename": row["filename"],
         "ordinal": row["ordinal"], "section": row["section"], "page": row["page"],
         "content": row["content"], "score": round(score, 4)}
        for score, row in scores[:limit] if score > settings.min_score
    ]
