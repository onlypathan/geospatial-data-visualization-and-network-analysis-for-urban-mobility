<script setup>
// Lower- vs higher-income horizontal bars. Optional faint second bar (v2) and a sub-label per row.
import { ref, watch, onMounted } from "vue";
import * as d3 from "d3";
import { chartWidth, onResize } from "../lib/chartSize.js";
import { fmtInt, pct, themeTick } from "../lib/theme.js";

const props = defineProps({
  rows: Array,           // [{ key: "low"|"high", label, v, v2?, sub? }]
  share: { type: Boolean, default: true }, // true: 0-100%; false: counts
});
const el = ref(null);

function draw() {
  const rows = props.rows;
  const fmt = props.share ? pct : fmtInt;
  const max = props.share ? 1 : Math.max(1, d3.max(rows, (r) => r.v));
  const W = chartWidth(el.value), rowH = 46, pad = { l: 104, r: 58, t: 4, b: 22 };
  const H = pad.t + rows.length * rowH + pad.b;
  const x = d3.scaleLinear().domain([0, max]).range([pad.l, W - pad.r]);
  const ticks = props.share ? [0, 0.25, 0.5, 0.75, 1] : x.ticks(3);
  el.value.innerHTML = "";
  const svg = d3.select(el.value).append("svg").attr("viewBox", `0 0 ${W} ${H}`).attr("role", "img")
    .attr("aria-label", rows.map((r) => `${r.label}: ${fmt(r.v)}`).join("; "));
  svg.append("g").attr("class", "grid").selectAll("line").data(ticks).join("line")
    .attr("x1", (d) => x(d)).attr("x2", (d) => x(d)).attr("y1", pad.t).attr("y2", H - pad.b);
  svg.append("g").selectAll("text").data(ticks).join("text").attr("x", (d) => x(d)).attr("y", H - 6)
    .attr("text-anchor", "middle").text((d) => (props.share ? pct(d) : d3.format("~s")(d)));
  const g = svg.append("g").selectAll("g").data(rows).join("g").attr("transform", (d, i) => `translate(0,${pad.t + i * rowH})`);
  const col = (d) => `var(--bsc-${d.key})`;
  const hasV2 = rows.some((r) => r.v2 != null);
  g.append("text").attr("class", "t-strong").attr("x", pad.l - 10).attr("y", 18).attr("text-anchor", "end").text((d) => d.label);
  g.append("rect").attr("x", x(0)).attr("y", 6).attr("height", hasV2 ? 16 : 22).attr("rx", 3)
    .attr("width", (d) => Math.max(0, x(d.v) - x(0))).attr("fill", col);
  if (hasV2) {
    g.append("rect").attr("x", x(0)).attr("y", 25).attr("height", 7).attr("rx", 2)
      .attr("width", (d) => Math.max(0, x(d.v2 ?? 0) - x(0))).attr("fill", col).attr("opacity", 0.35);
  }
  g.filter((d) => d.sub).append("text").attr("x", pad.l - 10).attr("y", 33).attr("text-anchor", "end").text((d) => d.sub);
  g.append("text").attr("x", (d) => x(d.v) + 6).attr("y", 18).style("fill", "var(--bsc-ink)").text((d) => fmt(d.v));
}
onMounted(draw);
onResize(el, draw);
watch(() => [props.rows, themeTick.value], draw, { deep: true });
</script>

<template><div ref="el" class="chart"></div></template>
