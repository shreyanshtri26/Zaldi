// Search that forgives typos and word order: "banarsi sari red" finds "Banarasi Saree ... Red".
const words = (s) => s.toLowerCase().match(/[\p{L}\p{N}]+/gu) || [];

// True when `a` turns into the start of `b` with at most `max` letters added, dropped or changed.
function near(a, b, max) {
  let row = Array.from({ length: b.length + 1 }, (_, j) => j);
  for (let i = 1; i <= a.length; i++) {
    const next = [i];
    for (let j = 1; j <= b.length; j++) next[j] = Math.min(row[j] + 1, next[j - 1] + 1, row[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
    if (Math.min(...next) > max) return false;
    row = next;
  }
  return Math.min(...row) <= max;
}

// Items whose text(item) contains every word of the query. Only when there are none: items with every word nearly right.
export function fuzzyFilter(items, query, text) {
  const terms = words(query);
  if (!terms.length) return items;
  const texts = items.map((x) => text(x).toLowerCase());
  const exact = items.filter((_, i) => terms.every((t) => texts[i].includes(t)));
  if (exact.length) return exact;
  const split = texts.map(words);
  const vocabulary = [...new Set(split.flat())]; // compare each distinct word once, however many products share it
  const close = terms.map((t) => {
    const max = t.length < 4 ? 0 : t.length < 8 ? 1 : 2;
    return new Set(vocabulary.filter((w) => w.includes(t) || (max && w[0] === t[0] && near(t, w, max))));
  });
  return items.filter((_, i) => close.every((set) => split[i].some((w) => set.has(w))));
}
