"""Searchable text of the catalogue, kept in memory, and its vector index (FAISS files, or pgvector on Postgres).

Only searchable text is cached and embedded; price and stock are always read live from SQL. One small query per search asks whether
the catalogue changed (count, newest id, newest edit); if it did, the text is read again and the vector index brought up to date.
"""
import hashlib
import json
import logging
import re
from collections import defaultdict
from difflib import get_close_matches

from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document

from zaldi import config, stores
from zaldi.ai.models import embedding_id, get_embeddings
from zaldi.db import connect, content_repo, pg

log = logging.getLogger(__name__)
TEXT_FIELDS = ("product_name", "category", "material", "color", "brand", "gender", "description")
WEIGHTS = {"product_name": 3, "brand": 2, "category": 2, "color": 2, "material": 1.5, "description": 1}  # for keyword matches


class Catalogue:
    """One version of a store's searchable text, prepared for keyword search."""

    def __init__(self, version: tuple, rows: list[dict]):
        self.version, self.store, self.store_space = version, None, None
        self.docs, self.names = [], {}
        self._words: dict[str, set[tuple[int, str]]] = defaultdict(set)  # word -> {(product id, field)}
        for row in rows:
            text = ". ".join(f"{f.replace('_', ' ')}: {row[f]}" for f in TEXT_FIELDS if row.get(f))
            self.docs.append(Document(page_content=text, metadata={"id": row["id"]}))
            self.names[row["id"]] = " " + " ".join(re.findall(r"\w+", row["product_name"].lower())) + " "
            for field in WEIGHTS:
                for word in re.findall(r"\w+", (row.get(field) or "").lower()):
                    self._words[word].add((row["id"], field))

    def named_in(self, query: str) -> list[int]:
        """Products whose whole name appears in the query."""
        text = " " + " ".join(re.findall(r"\w+", query.lower())) + " "
        return [pid for pid, name in self.names.items() if name in text]

    def lexical_scores(self, terms: list[str]) -> dict[int, float]:
        """Weighted keyword matches per product, tolerating a plural "s" and typos ("anarkli" ~ "anarkali")."""
        scores: dict[int, float] = defaultdict(float)
        for term in terms:
            words = {term}
            if len(term) > 3:
                words |= {term.rstrip("s"), *get_close_matches(term, self._words, max(1, len(self._words)), 0.8)}
            for pid, field in set().union(*(self._words.get(w, ()) for w in words)):
                scores[pid] += WEIGHTS[field]
        return scores


_catalogues: dict[tuple, Catalogue] = {}  # latest version per store


def catalogue() -> Catalogue:
    scope = (stores.slug(), str(config.DB_PATH), config.DATABASE_URL, config.PG_SCHEMA)
    with connect(readonly=True) as conn:
        row = conn.execute("SELECT COUNT(*), MAX(id), MAX(updated_at) FROM products").fetchone()
    # Timestamps have one-second resolution, so edits made by this process are counted too.
    version = (*(dict(row).values()), content_repo.product_edits)
    found = _catalogues.get(scope)
    if found is None or found.version != version:
        found = _catalogues[scope] = Catalogue(version, content_repo.list_rows("products"))
    return found


def _fingerprint(docs: list[Document]) -> str:
    """``<embedding space>:<texts>``: the first half says which stored vectors are still usable after an edit."""
    blob = "\n".join(f"{d.metadata['id']}|{d.page_content}" for d in docs)
    return ":".join(hashlib.sha256(s.encode()).hexdigest() for s in (embedding_id(), blob))


def build_index(docs: list[Document] | None = None, max_new: int | None = None) -> tuple[FAISS | None, int]:
    """Embed the catalogue and persist it. Returns (store, product count); store is None for an empty catalogue.
    ``max_new`` (Postgres) leaves the index as it is when more products than that still need embedding."""
    docs = catalogue().docs if docs is None else docs
    if not docs:
        return None, 0
    if pg.enabled():
        from zaldi.search.pgvec import PgVectorStore

        return PgVectorStore.build("products", docs, get_embeddings(), _fingerprint(docs), max_new), len(docs)
    index_dir = stores.product_index_dir()
    store = FAISS.from_documents(docs, get_embeddings())
    index_dir.mkdir(parents=True, exist_ok=True)
    store.save_local(str(index_dir))
    (index_dir / "fingerprint.json").write_text(json.dumps({"fingerprint": _fingerprint(docs)}))
    return store, len(docs)


MAX_INLINE = 90  # products a search may embed while a shopper waits; a bulk import is indexed by ``python -m zaldi ingest``


def get_index() -> FAISS | None:
    cat = catalogue()
    if not cat.docs:
        return None
    if cat.store is None or cat.store_space != embedding_id():
        cat.store = _load(cat.docs)
        cat.store_space = embedding_id()
    if pg.enabled():
        cat.store.embeddings = get_embeddings()  # the store's API key may have changed since the index was loaded
    else:
        cat.store.embedding_function = get_embeddings()
    return cat.store


def _load(docs: list[Document]):
    if pg.enabled():
        from zaldi.search import pgvec

        if pgvec.fingerprint("products") == _fingerprint(docs):
            return pgvec.PgVectorStore("products", get_embeddings())
        return build_index(docs, MAX_INLINE)[0]
    index_dir = stores.product_index_dir()
    try:
        fresh = json.loads((index_dir / "fingerprint.json").read_text())["fingerprint"] == _fingerprint(docs)
    except (OSError, ValueError, KeyError):
        fresh = False
    if fresh:
        return FAISS.load_local(str(index_dir), get_embeddings(), allow_dangerous_deserialization=True)
    return build_index(docs)[0]


def vector_search(query: str, k: int = 300) -> list[int]:
    """Product ids ordered by semantic similarity to ``query`` (best first)."""
    store = get_index()
    if store is None:
        return []
    return [d.metadata["id"] for d in store.similarity_search(query, k=k)]
