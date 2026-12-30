"""Saved preferences shape every search, and the reply says so."""
import pytest

from zaldi.db import init_db
from zaldi.services import chat_service, preferences

S = "sess-prefs-1"


@pytest.fixture(autouse=True)
def env(temp_db, monkeypatch):
    init_db()
    chat_service.get_router.cache_clear()
    monkeypatch.setattr(chat_service, "get_llm", lambda *a: (_ for _ in ()).throw(RuntimeError("offline")))


def ask(text, **prefs):
    preferences.save_preferences(S, prefs)
    return chat_service.handle_query(text, S)


def test_the_reply_names_the_preferences_it_used_and_the_message_wins():
    r = ask("show me a kurta", max_price=1500, gender="Women")
    assert r["products"] and all(p["price"] <= 1500 for p in r["products"]) and r["applied"] == ["for women", "under Rs. 1,500"]
    r = ask("show me a kurta under 3000", max_price=1500)
    assert "applied" not in r and any(p["price"] > 1500 for p in r["products"])
    assert "applied" not in ask("show me a kurta")


def test_a_saved_budget_that_rules_everything_out_is_lifted_and_said():
    r = ask("sherwani", max_price=500)
    assert r["products"] and preferences.SAVED_BUDGET in r["relaxed"] and preferences.SAVED_BUDGET in r["response"] and "applied" not in r
    assert ask("sherwani under 500")["products"] == []  # a budget in the message is never exceeded


def test_free_size_fits_a_saved_size():
    r = ask("banarasi saree", size="M")
    assert r["products"][0]["size"] == "Free Size" and r["relaxed"] == []


def test_brands_are_listed(client):
    assert "Fab Weaves" in client.get("/api/brands").get_json()
