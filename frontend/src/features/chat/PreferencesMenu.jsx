import { useEffect, useRef, useState } from "react";
import { getBrands, getPreferences, savePreferences } from "../../api/client.js";
import Icon from "../../shared/components/Icon.jsx";
import { useToast } from "../../shared/context/ToastContext.jsx";

const EMPTY = { max_price: "", gender: "", size: "", brand: "", exclude_brands: "" };
const split = (text) => (text || "").split(",").map((b) => b.trim()).filter(Boolean);
const count = (p) => Object.keys(EMPTY).filter((k) => p[k] !== null && p[k] !== undefined && p[k] !== "").length;

// Saved shopping preferences: applied automatically to every product search. Each reply they shaped says so.
export default function PreferencesMenu() {
  const [prefs, setPrefs] = useState(EMPTY);
  const [active, setActive] = useState(0); // how many are saved, shown on the button
  const [brands, setBrands] = useState([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const box = useRef(null);
  const toast = useToast();
  const show = (p) => { setPrefs(p); setActive(count(p)); };
  useEffect(() => { getPreferences().then(show).catch(() => {}); getBrands().then(setBrands).catch(() => {}); }, []);
  useEffect(() => {
    const onKey = (e) => { if (e.key === "Escape" && box.current) box.current.open = false; };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const set = (k) => (e) => setPrefs({ ...prefs, [k]: e.target.value });
  const store = async (next, done) => {
    setBusy(true);
    try { show(await savePreferences(next)); setError(""); toast(done); if (box.current) box.current.open = false; }
    catch (err) { setError(err.message); } finally { setBusy(false); }
  };
  const save = (e) => {
    e.preventDefault();
    store(prefs, count(prefs) ? "Saved. Used from your next search." : "Preferences cleared.");
  };
  const hidden = split(prefs.exclude_brands);
  const toggle = (b) => setPrefs({ ...prefs, exclude_brands: (hidden.includes(b) ? hidden.filter((x) => x !== b) : [...hidden, b]).join(", ") });
  // Keep a saved brand selectable even if the shop no longer sells it.
  const options = [...new Set([...brands, ...hidden, prefs.brand].filter(Boolean))];

  return (
    <details className="history prefs-menu" ref={box}>
      <summary className="nav-btn" aria-label={`Shopping preferences${active ? `, ${active} active` : ""}`} data-tip="Preferences"><Icon name="sliders" size={20} />{active > 0 && <b className="badge">{active}</b>}</summary>
      <form className="history-pop prefs" onSubmit={save}>
        <header className="prefs-head">
          <span className="prefs-ico"><Icon name="sliders" size={16} /></span>
          <div><b>Shopping preferences</b><small>Used in every search. If you ask for something different in a message, the message wins.</small></div>
        </header>
        <div className="prefs-grid">
          <label>Max budget<span className="prefix"><i>Rs.</i><input className="input" type="number" min="0" step="1" value={prefs.max_price ?? ""} onChange={set("max_price")} placeholder="No limit" /></span></label>
          <label>Shopping for
            <select className="select" value={prefs.gender || ""} onChange={set("gender")}>
              <option value="">Anyone</option><option>Women</option><option>Men</option><option>Girls</option><option>Boys</option>
            </select>
          </label>
          <label>Usual size<input className="input" value={prefs.size || ""} onChange={set("size")} placeholder="e.g. M or 40" /></label>
          <label>Only this brand
            <select className="select" value={prefs.brand || ""} onChange={set("brand")}>
              <option value="">Any brand</option>{options.map((b) => <option key={b}>{b}</option>)}
            </select>
          </label>
          {options.length > 0 && (
            <fieldset className="wide prefs-hide"><legend>Never show</legend>
              {options.map((b) => <button key={b} type="button" className={`chip${hidden.includes(b) ? " active" : ""}`} aria-pressed={hidden.includes(b)} onClick={() => toggle(b)}>{b}</button>)}
            </fieldset>
          )}
        </div>
        {error && <p className="form-error" role="alert">{error}</p>}
        <footer className="prefs-foot">
          <button type="button" className="btn ghost sm" disabled={busy} onClick={() => store(EMPTY, "Preferences cleared.")}>Clear all</button>
          <button className="btn sm" disabled={busy}>Save</button>
        </footer>
      </form>
    </details>
  );
}
