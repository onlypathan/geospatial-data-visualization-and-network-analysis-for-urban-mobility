// Colour helpers. All colours come from CSS custom properties in src/style.css, so light and
// dark mode stay in one place; deck.gl layers read them through css()/rgb().
import { ref } from "vue";
import * as d3 from "d3";

// The site uses one dark theme (see style.css); maps and colours are tuned for it.
export const isDark = () => true;

// Bumps whenever the colour mode changes, so views can redraw.
export const themeTick = ref(0);
new MutationObserver(() => themeTick.value++).observe(document.documentElement, {
  attributes: true, attributeFilter: ["data-bs-theme"],
});

export const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
export const rgb = (color, a = 255) => {
  const c = d3.color(color) || d3.color("#888");
  return [c.r, c.g, c.b, a];
};

// Walking-time bins (minutes): one blue hue, light = short walk, dark = long walk.
export const WALK_BINS = [5, 10, 15, 20];
export const WALK_LABELS = ["≤5", "5–10", "10–15", "15–20", ">20"];
export const WALK_COLORS = ["#d6ecff", "#8cc4f5", "#4a97e0", "#2a69b4", "#1f4c84"];
export const walkBin = (m) => {
  let i = 0;
  while (i < WALK_BINS.length && m > WALK_BINS[i]) i++;
  return i;
};

export const fmtInt = d3.format(",");
export const pct = d3.format(".0%");
export const pct1 = d3.format(".1%");
export const hh = (h) => `${String(h).padStart(2, "0")}:00`;
