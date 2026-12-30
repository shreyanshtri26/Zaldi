import json

import pytest

from tests.helpers import ADMIN_HEADERS
from zaldi.db import connect
from zaldi.services import returns

SID, OTHER = "sess-orders-1", "sess-orders-2"
ADDRESS = {"full_name": "Asha Rao", "phone": "9876543210", "line1": "1 MG Road", "city": "Pune", "state": "Maharashtra", "pincode": "411001"}


@pytest.fixture
def order(client):
    summary = {"items": [{"id": 1, "product_name": "Kurta", "quantity": 2, "price": 500, "line_total": 1000}], "method": "express",
               "totals": {"subtotal": 1000, "discount": 0, "shipping": 149, "total": 1149}, "address": ADDRESS}
    with connect() as conn:
        for oid, status in (("abc123abc123", "confirmed"), ("pending00001", "pending")):
            conn.execute("INSERT INTO orders (id, session_id, summary, status, confirmed_at) VALUES (?,?,?,?,?)",
                         (oid, SID, json.dumps(summary), status, "2026-01-30 10:00:00"))
    return "abc123abc123"


def _get(client, path, sid=SID):
    return client.get("/api" + path, headers={"X-Session-Id": sid})


def test_a_shopper_tracks_only_their_own_placed_orders(client, order):
    assert [o["order_id"] for o in _get(client, "/orders").get_json()] == [order]  # not the unconfirmed one
    out = _get(client, f"/orders/{order}").get_json()
    assert out["stage"] == "confirmed" and [t["done"] for t in out["timeline"]] == [True, False, False, False, False]
    assert out["estimate"] == {"from": "2026-01-31", "to": "2026-02-01"} and out["ship_to"]["phone"] == "******3210"
    assert _get(client, "/orders", OTHER).get_json() == []
    assert _get(client, f"/orders/{order}", OTHER).status_code == 400
    assert _get(client, "/orders/pending00001").status_code == 400


def test_the_store_moves_an_order_along_and_can_undo_a_mistake(client, order):
    put = lambda stage, headers=ADMIN_HEADERS: client.put(f"/api/admin/orders/{order}", json={"stage": stage}, headers=headers)
    assert put("shipped", {}).status_code == 401 and client.get("/api/admin/orders").status_code == 401
    assert put("teleported").status_code == 400
    assert put("shipped").get_json()["stage"] == "shipped"
    seen = _get(client, f"/orders/{order}").get_json()
    assert [t["done"] for t in seen["timeline"]] == [True, True, True, False, False]
    assert returns.list_orders(SID)[0].get("delivery") in ("Shipped", None) and any(o.get("delivery") == "Shipped" for o in returns.list_orders(SID))
    assert put("delivered").get_json()["estimate"] is None
    assert put("confirmed").get_json()["stage"] == "confirmed"
    listed = client.get("/api/admin/orders", headers=ADMIN_HEADERS).get_json()
    assert [o["order_id"] for o in listed] == [order] and listed[0]["ship_to"]["phone"] == ADDRESS["phone"]
