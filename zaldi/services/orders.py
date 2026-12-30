"""Placed orders: what the shopper sees when tracking one, and how the store moves it along.

``orders.tracking`` is a JSON list of ``{"stage", "at"}``. Only the store adds to it (Admin -> Orders), so a shopper never sees progress
that did not happen. "Confirmed" is not stored there: it is the order's own ``confirmed_at``.
"""
import json
from datetime import datetime, timedelta, timezone

from zaldi.checkout.handshake import mask_address
from zaldi.db import connect
from zaldi.errors import ValidationError

STAGES = (("confirmed", "Order confirmed"), ("packed", "Packed"), ("shipped", "Shipped"), ("out_for_delivery", "Out for delivery"),
          ("delivered", "Delivered"))
KEYS = [key for key, _ in STAGES]
DAYS = {"standard": (4, 7), "express": (1, 2)}  # the delivery times the checkout form promises
TIME = "%Y-%m-%d %H:%M:%S"  # UTC, as the database writes it


def _view(row: dict, full_address: bool = False) -> dict:
    summary = json.loads(row["summary"])
    placed = row["confirmed_at"] or row["created_at"]
    times = {"confirmed": placed} | {t["stage"]: t["at"] for t in json.loads(row["tracking"] or "[]")}
    stage = max(times, key=KEYS.index)
    first, last = DAYS.get(summary["method"], DAYS["standard"])
    day = datetime.strptime(placed, TIME)
    address = summary["address"]
    return {"order_id": row["id"], "placed_at": placed, "stage": stage, "method": summary["method"], "items": summary["items"],
            "totals": summary["totals"], "ship_to": address if full_address else mask_address(address),
            "timeline": [{"stage": key, "label": label, "at": times.get(key), "done": KEYS.index(key) <= KEYS.index(stage)} for key, label in STAGES],
            "estimate": None if stage == "delivered" else {"from": (day + timedelta(days=first)).strftime("%Y-%m-%d"),
                                                           "to": (day + timedelta(days=last)).strftime("%Y-%m-%d")}}


def for_shopper(session_id: str, limit: int = 20) -> list[dict]:
    """This shopper's placed orders, newest first."""
    with connect(readonly=True) as conn:
        rows = conn.execute("SELECT * FROM orders WHERE session_id=? AND status='confirmed' ORDER BY confirmed_at DESC, id LIMIT ?",
                            (session_id, limit)).fetchall()
    return [_view(dict(r)) for r in rows]


def track(session_id: str, order_id: str) -> dict:
    with connect(readonly=True) as conn:
        row = conn.execute("SELECT * FROM orders WHERE id=? AND session_id=? AND status='confirmed'", (order_id, session_id)).fetchone()
    if row is None:  # the same answer for someone else's order as for one that does not exist
        raise ValidationError("that order was not found for this browser")
    return _view(dict(row))


def for_store(full_address: bool, limit: int = 200) -> list[dict]:
    with connect(readonly=True) as conn:
        rows = conn.execute("SELECT * FROM orders WHERE status='confirmed' ORDER BY confirmed_at DESC, id LIMIT ?", (limit,)).fetchall()
    return [_view(dict(r), full_address) for r in rows]


def set_stage(order_id: str, stage: str) -> dict:
    """Move an order to ``stage``. Going back (a mistaken click) drops the later stages; stages already reached keep their time."""
    if stage not in KEYS:
        raise ValidationError(f"stage must be one of: {', '.join(KEYS)}")
    with connect() as conn:
        row = conn.execute("SELECT * FROM orders WHERE id=? AND status='confirmed'", (order_id,)).fetchone()
        if row is None:
            raise ValidationError("order not found")
        target = KEYS.index(stage)
        kept = [t for t in json.loads(row["tracking"] or "[]") if KEYS.index(t["stage"]) <= target]
        if target and stage not in {t["stage"] for t in kept}:
            kept.append({"stage": stage, "at": datetime.now(timezone.utc).strftime(TIME)})
        conn.execute("UPDATE orders SET tracking=? WHERE id=?", (json.dumps(kept), order_id))
        row = conn.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
    return _view(dict(row), full_address=True)
