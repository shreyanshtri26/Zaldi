"""Vector search stored in Postgres (pgvector), used instead of the FAISS files when ``DATABASE_URL`` is set.

Each store keeps its vectors in its own schema, so one store's embeddings can never leak into another's results. A ``kind`` ("products",
"policies") separates the indexes; each has a fingerprint, so an index rebuilds itself when the data or the embedding model changes.
The object it returns has the one method the app uses, ``similarity_search``, with the same result shape as FAISS.
"""
import json
import logging

from langchain_core.documents import Document

from zaldi.db import connect

log = logging.getLogger(__name__)
BATCH = 90  # texts per embedding call (Gemini takes at most 100)


def _literal(vector) -> str:
    return "[" + ",".join(f"{float(x):.7g}" for x in vector) + "]"


def fingerprint(kind: str) -> str | None:
    with connect(readonly=True) as conn:
        row = conn.execute("SELECT fingerprint FROM vector_meta WHERE kind = ?", (kind,)).fetchone()
    return row["fingerprint"] if row else None


def invalidate(kind: str) -> None:
    """Forget an index (its data changed): the next search rebuilds it."""
    with connect() as conn:
        conn.execute("DELETE FROM vectors WHERE kind = ?", (kind,))
        conn.execute("DELETE FROM vector_meta WHERE kind = ?", (kind,))


class PgVectorStore:
    def __init__(self, kind: str, embeddings):
        self.kind, self.embeddings = kind, embeddings

    @classmethod
    def build(cls, kind: str, docs: list[Document], embeddings, fp: str, max_new: int | None = None) -> "PgVectorStore":
        """Bring the stored vectors in line with ``docs``. A ``<space>:<texts>`` fingerprint lets unchanged texts keep their vectors;
        each batch is saved as it is embedded, so a build stopped by a rate limit carries on where it left off."""
        space = fp.partition(":")[0]
        wanted = {(d.page_content, json.dumps(d.metadata)): d for d in docs}
        stale = []
        if ":" in fp and (fingerprint(kind) or "").partition(":")[0] == space:
            with connect(readonly=True) as conn:
                for row in conn.execute("SELECT id, content, meta FROM vectors WHERE kind = ?", (kind,)).fetchall():
                    if wanted.pop((row["content"], row["meta"]), None) is None:
                        stale.append(row["id"])  # edited, deleted or stored twice
        else:
            stale = None  # another embedding space: none of the stored vectors can be compared with new ones
        missing = list(wanted.values())
        if max_new is not None and len(missing) > max_new:
            log.warning("%d products are not in the vector index yet; run: python -m zaldi ingest", len(missing))
            return cls(kind, embeddings)
        for start in range(0, max(1, len(missing)), BATCH):
            batch = missing[start:start + BATCH]
            vectors = embeddings.embed_documents([d.page_content for d in batch]) if batch else []
            with connect() as conn:
                if stale is None:
                    conn.execute("DELETE FROM vectors WHERE kind = ?", (kind,))
                elif stale:
                    conn.execute(f"DELETE FROM vectors WHERE id IN ({','.join('?' * len(stale))})", stale)
                stale = []
                if batch:
                    conn.execute("INSERT INTO vectors (kind, content, meta, embedding) VALUES " + ",".join(["(?, ?, ?, ?::vector)"] * len(batch)),
                                 [v for d, vec in zip(batch, vectors) for v in (kind, d.page_content, json.dumps(d.metadata), _literal(vec))])
                done = start + BATCH >= len(missing)
                conn.execute("DELETE FROM vector_meta WHERE kind = ?", (kind,))
                conn.execute("INSERT INTO vector_meta (kind, fingerprint) VALUES (?, ?)", (kind, fp if done else space + ":partial"))
        return cls(kind, embeddings)

    def similarity_search(self, query: str, k: int = 4) -> list[Document]:
        literal = _literal(self.embeddings.embed_query(query))
        with connect(readonly=True) as conn:
            rows = conn.execute("SELECT content, meta FROM vectors WHERE kind = ? ORDER BY embedding <=> ?::vector LIMIT ?",
                                (self.kind, literal, int(k))).fetchall()
        return [Document(page_content=r["content"], metadata=json.loads(r["meta"])) for r in rows]
