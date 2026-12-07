// One floating tooltip for the whole app (maps and charts).
let el = null;
function node() {
  if (!el) {
    el = document.createElement("div");
    el.className = "bs-tip";
    el.hidden = true;
    el.setAttribute("role", "tooltip");
    document.body.appendChild(el);
  }
  return el;
}

export function showTip(html, x, y) {
  const t = node();
  if (!html) { t.hidden = true; return; }
  t.innerHTML = html;
  t.hidden = false;
  const w = t.offsetWidth, h = t.offsetHeight;
  t.style.left = `${Math.max(8, Math.min(x + 14, window.innerWidth - w - 8))}px`;
  t.style.top = `${Math.max(8, Math.min(y + 14, window.innerHeight - h - 8))}px`;
}

export const hideTip = () => showTip(null);

// deck.gl gives x/y relative to the map canvas; convert to page coordinates.
export function deckTip(map, info, html) {
  if (!html) return hideTip();
  const r = map.getContainer().getBoundingClientRect();
  showTip(html, info.x + r.left, info.y + r.top);
}
