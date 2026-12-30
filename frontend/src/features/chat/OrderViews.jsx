import { useState } from "react";
import Icon from "../../shared/components/Icon.jsx";
import { inr } from "../../shared/utils/format.js";

const utc = (at) => new Date(at.replace(" ", "T") + "Z"); // the server writes UTC
const when = (at) => utc(at).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });
const day = (d) => new Date(d + "T00:00").toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "short" });
export const stageLabel = (order) => order.timeline.find((t) => t.stage === order.stage).label;

function OrderNumber({ id }) {
  const [copied, setCopied] = useState(false);
  const copy = async () => { try { await navigator.clipboard.writeText(id); setCopied(true); setTimeout(() => setCopied(false), 1500); } catch {} };
  return (
    <button type="button" className="order-no" onClick={copy} aria-label={`Copy order number ${id}`}>
      <span>Order</span> <b>{id}</b> <Icon name={copied ? "check" : "copy"} size={14} /><span role="status">{copied ? "Copied" : ""}</span>
    </button>
  );
}

function Delivery({ order }) {
  const delivered = order.stage === "delivered" && order.timeline.at(-1).at;
  return (
    <div className="order-eta">
      <Icon name={delivered ? "check" : "box"} size={22} />
      <div><span>{delivered ? "Delivered" : "Estimated delivery"}</span>
        <b>{delivered ? when(delivered) : `${day(order.estimate.from)} – ${day(order.estimate.to)}`}</b></div>
      <span className="badge">{order.method === "express" ? "Express" : "Standard"}</span>
    </div>
  );
}

function Timeline({ order }) {
  return (
    <ol className="track" aria-label="Order progress">
      {order.timeline.map((t) => (
        <li key={t.stage} className={`${t.done ? "done" : ""}${t.stage === order.stage ? " now" : ""}`} aria-current={t.stage === order.stage ? "step" : undefined}>
          <span className="track-dot">{t.done && <Icon name="check" size={12} />}</span>
          <div><b>{t.label}</b><small>{t.at ? when(t.at) : t.done ? "Done" : "Not yet"}</small></div>
        </li>
      ))}
    </ol>
  );
}

function Details({ order, Totals }) {
  const to = order.ship_to;
  return (
    <>
      <section className="order-block"><h3>Items</h3>
        <ul className="cart-lines compact">
          {order.items.map((i) => <li key={i.id}><div><b>{i.product_name}</b><span>Qty {i.quantity} · {inr(i.price)} each</span></div><strong>{inr(i.line_total)}</strong></li>)}
        </ul>
        <Totals t={order.totals} />
      </section>
      <section className="order-block"><h3>Delivering to</h3>
        <p className="ship-to"><b>{to.full_name}</b><br />{to.line1}<br />{to.city}, {to.state} {to.pincode}<br />{to.phone}</p>
      </section>
    </>
  );
}

export function OrderPlaced({ order, Totals }) {
  return (
    <>
      <div className="order-hero" role="status">
        <span className="order-tick"><Icon name="check" size={30} /></span>
        <h2>Thank you, {order.ship_to.full_name.split(" ")[0]}!</h2>
        <p>Your order is confirmed.</p>
        <OrderNumber id={order.order_id} />
      </div>
      <Delivery order={order} />
      <p className="hint-line order-note"><Icon name="shield" size={14} /> No payment was taken: this demo store has no payment gateway connected.</p>
      <Details order={order} Totals={Totals} />
    </>
  );
}

export function TrackOrder({ order, Totals }) {
  return (
    <>
      <div className="order-head"><OrderNumber id={order.order_id} /><small>Placed {when(order.placed_at)}</small></div>
      <Delivery order={order} />
      <Timeline order={order} />
      <p className="hint-line">The store updates these steps as your order moves.</p>
      <Details order={order} Totals={Totals} />
    </>
  );
}

export function OrderList({ orders, onOpen }) {
  if (!orders) return <div className="empty">Loading your orders…</div>;
  if (!orders.length) return <div className="empty">No orders yet.<br />Orders placed from this browser show up here.</div>;
  return (
    <ul className="order-list">
      {orders.map((o) => (
        <li key={o.order_id}>
          <button type="button" onClick={() => onOpen(o)}>
            <div><b>{o.items[0].product_name}{o.items.length > 1 ? ` + ${o.items.length - 1} more` : ""}</b><small>{when(o.placed_at)} · {inr(o.totals.total)}</small></div>
            <span className={`badge${o.stage === "delivered" ? " ok" : " teal"}`}>{stageLabel(o)}</span><Icon name="chevronRight" size={16} />
          </button>
        </li>
      ))}
    </ul>
  );
}
