from zaldi.db import content_repo, demo_catalogue, init_db
from zaldi.search.extract import extract_filters
from zaldi.search.hybrid import search


def test_a_small_load_is_a_subset_of_a_large_one_and_loading_twice_adds_nothing(temp_db):
    init_db()
    real = content_repo.list_rows("products")
    assert all(demo_catalogue.products(c, 70) == demo_catalogue.products(c, 750)[:70] for c in demo_catalogue.CATEGORIES)
    names = [p["product_name"] for p in demo_catalogue.products("Saree", 750)]
    assert len(set(names)) == 750
    n = len(demo_catalogue.CATEGORIES)
    assert demo_catalogue.load(5) == 5 * n and demo_catalogue.load(5) == 0 and demo_catalogue.load(8) == 3 * n
    rows, _ = search("saree under 10000", extract_filters("saree under 10000"))
    assert len(rows) == 6 and all(r["category"] == "Saree" and r["price"] <= 10000 for r in rows)
    assert demo_catalogue.remove() == 8 * n
    assert content_repo.list_rows("products") == real


def test_demo_products_add_no_new_filter_words(temp_db):
    """A new colour or fabric word would change how existing shopper messages are understood."""
    init_db()
    from zaldi.search.extract import _vocab

    before = _vocab()
    demo_catalogue.load(100)
    assert _vocab() == before


def test_search_survives_an_embedding_outage(temp_db, monkeypatch):
    init_db()
    monkeypatch.setattr("zaldi.search.hybrid.vector_search", lambda q: (_ for _ in ()).throw(RuntimeError("429")))
    rows, _ = search("banarasi saree", extract_filters("banarasi saree"))
    assert "Banarasi" in rows[0]["product_name"]
