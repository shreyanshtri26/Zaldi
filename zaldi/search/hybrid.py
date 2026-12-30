"""Hybrid product search: hard SQL filters + vector similarity (style) + lexical match (exact words), fused with RRF."""
import logging
import re
from dataclasses import replace

from zaldi.db import connect
from zaldi.search.extract import Filters
from zaldi.search.index import catalogue, vector_search

log = logging.getLogger(__name__)
RRF_K = 60
STOPWORDS = set("a an the and or for of in on with to me my i is are do you have any show find want need looking look "
                "please some something under below above over than less more rs rupees budget size kya hai ka ke ki "
                "dikhao chahiye mujhe se aur".split())
# Filters dropped, in this order, when nothing matches all of them (budget and category are never relaxed).
RELAX_ORDER = ("materials", "colors", "size", "brand", "genders")


def _where(f: Filters) -> tuple[str, list]:
    clauses, args = [], []
    if f.in_stock:
        clauses.append("stock_quantity > 0")
    if f.min_price is not None:
        clauses.append("price >= ?")
        args.append(f.min_price)
    if f.max_price is not None:
        clauses.append("price <= ?")
        args.append(f.max_price)
    if f.category:
        clauses.append("LOWER(category) = LOWER(?)")
        args.append(f.category)
    if f.brand:
        clauses.append("LOWER(brand) = LOWER(?)")
        args.append(f.brand)
    if f.exclude_brands:
        clauses.append(f"(brand IS NULL OR LOWER(brand) NOT IN ({','.join('?' * len(f.exclude_brands))}))")
        args += [b.lower() for b in f.exclude_brands]
    if f.genders:
        clauses.append(f"gender IN ({','.join('?' * len(f.genders))})")
        args += f.genders
    if f.colors:
        clauses.append("(" + " OR ".join("LOWER(color) LIKE ?" for _ in f.colors) + ")")
        args += [f"%{c.lower()}%" for c in f.colors]
    for word in f.materials:
        clauses.append("(LOWER(material) LIKE ? OR LOWER(product_name) LIKE ?)")
        args += [f"%{word}%"] * 2
    if f.size:
        clauses.append("((',' || REPLACE(LOWER(size), ' ', '') || ',') LIKE ? OR LOWER(size) = 'free size')")  # free size fits everyone
        args.append(f"%,{f.size.lower().replace(' ', '')},%")
    return (" WHERE " + " AND ".join(clauses)) if clauses else "", args


def _candidates(f: Filters) -> dict[int, int]:
    """``{product id: price}`` for everything that passes the filters, read live."""
    where, args = _where(f)
    with connect(readonly=True) as conn:
        return {r["id"]: r["price"] for r in conn.execute(f"SELECT id, price FROM products{where} ORDER BY id", args)}


def _rows(ids: list[int]) -> list[dict]:
    """Full product rows, in the order of ``ids``."""
    if not ids:
        return []
    with connect(readonly=True) as conn:
        found = {r["id"]: dict(r) for r in conn.execute(f"SELECT * FROM products WHERE id IN ({','.join('?' * len(ids))})", ids)}
    return [found[i] for i in ids if i in found]


def query_terms(query: str) -> list[str]:
    return [t for t in re.findall(r"\w+", query.lower()) if t not in STOPWORDS and not t.isdigit()]


def search(query: str, filters: Filters, limit: int = 6) -> tuple[list[dict], list[str]]:
    """Best ``limit`` products for ``query`` under ``filters``, plus the names of any filters dropped to find matches."""
    text = catalogue()
    named = text.named_in(query)[:limit]  # the shopper typed a product's name: that product first, whatever category words in it matched
    ranked, dropped = _search(query, filters, text)
    rows = _rows(list(dict.fromkeys(named + ranked[:limit])))
    return [r for r in rows if r["id"] in ranked[:limit] or r["stock_quantity"] > 0][:limit], dropped


def _search(query: str, filters: Filters, text) -> tuple[list[int], list[str]]:
    dropped: list[str] = []
    prices = _candidates(filters)
    for name in RELAX_ORDER:
        if prices or not getattr(filters, name):
            continue
        filters = replace(filters, **{name: type(getattr(filters, name))()})
        dropped.append(name)
        prices = _candidates(filters)
    if not prices:
        return [], dropped

    try:
        nearest = vector_search(query)
    except Exception:  # embedding model rate limited or down: keywords and filters still answer
        log.warning("vector search failed; using keywords only", exc_info=True)
        nearest = []
    vector_rank = {pid: i for i, pid in enumerate(p for p in nearest if p in prices)}
    scores = {pid: s for pid, s in text.lexical_scores(query_terms(query)).items() if pid in prices}
    lexical_rank = {pid: i for i, pid in enumerate(sorted(scores, key=lambda p: (-scores[p], p)))}

    def fused(pid: int) -> float:
        return sum(1 / (RRF_K + rank[pid]) for rank in (vector_rank, lexical_rank) if pid in rank)

    return sorted(prices, key=lambda pid: (-fused(pid), prices[pid], pid)), dropped
