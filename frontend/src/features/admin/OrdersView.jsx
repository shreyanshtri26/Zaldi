import { useCallback, useEffect, useState } from "react";
import { listOrdersAdmin, setOrderStage } from "../../api/client.js";
import Icon from "../../shared/components/Icon.jsx";
import { useAuth } from "../../shared/context/AuthContext.jsx";
import { useToast } from "../../shared/context/ToastContext.jsx";
import { inr } from "../../shared/utils/format.js";
import { fuzzyFilter } from "../../shared/utils/fuzzy.js";

const when = (at) => new Date(at.replace(" ", "T") + "Z").toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });

// Placed orders. Changing the stage here is what the shopper sees under "Track order".
export default function OrdersView() {
  const { token } = useAuth();
  const toast = useToast();
  const [orders, setOrders] = useState(null);
  const [q, setQ] = useState("");
  const load = useCallback(() => listOrdersAdmin(token).then(setOrders).catch((e) => { toast(e.message, "bad"); setOrders([]); }), [token, toast]);
  useEffect(() => { load(); }, [load]);

  async function move(order, stage) {
    try {
      const next = await setOrderStage(order.order_id, stage, token);
      setOrders((all) => all.map((o) => (o.order_id === next.order_id ? next : o)));
      toast("Order updated. The shopper sees it now.");
    } catch (e) { toast(e.message, "bad"); }
  }
  const shown = fuzzyFilter(orders || [], q, (o) => [o.order_id, o.ship_to.full_name, o.ship_to.city, ...o.items.map((i) => i.product_name)].join(" "));
  return (
    <div className="col-wide">
      <div className="page-head"><div><h2>Orders</h2><p>{orders ? `${shown.length} of ${orders.length} orders` : "Loading…"}</p></div></div>
      <div className="toolbar"><div className="search"><Icon name="search" size={16} /><input className="input" placeholder="Search orders…" aria-label="Search orders" value={q} onChange={(e) => setQ(e.target.value)} /></div></div>
      {orders && !shown.length && <div className="card empty">{orders.length ? "No orders match." : "No orders yet."}</div>}
      {shown.length > 0 && (
        <div className="table-wrap"><table>
          <thead><tr><th>Order</th><th>Items</th><th>Ship to</th><th className="num">Total</th><th>Stage</th></tr></thead>
          <tbody>{shown.map((o) => (
            <tr key={o.order_id}>
              <td><b>{o.order_id}</b><div className="sub">{when(o.placed_at)} · {o.method}</div></td>
              <td>{o.items.map((i) => <div key={i.id}>{i.quantity} × {i.product_name}</div>)}</td>
              <td>{o.ship_to.full_name}<div className="sub">{o.ship_to.line1}, {o.ship_to.city}, {o.ship_to.state} {o.ship_to.pincode}<br />{o.ship_to.phone}</div></td>
              <td className="num">{inr(o.totals.total)}</td>
              <td><select className="select" style={{ width: "auto" }} aria-label={`Stage of order ${o.order_id}`} value={o.stage} onChange={(e) => move(o, e.target.value)}>
                {o.timeline.map((t) => <option key={t.stage} value={t.stage}>{t.label}</option>)}
              </select></td>
            </tr>))}</tbody>
        </table></div>
      )}
    </div>
  );
}
