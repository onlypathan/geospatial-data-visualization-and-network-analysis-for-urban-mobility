<script setup>
// Cumulative share reached by walking time (0-30 min), lower vs higher income.
// The gap between the two curves at any minute is the access gap at that threshold.
import { ref, watch, onMounted } from "vue";
import * as d3 from "d3";
import { chartWidth, onResize } from "../lib/chartSize.js";
import { pct, themeTick } from "../lib/theme.js";
import { showTip, hideTip } from "../lib/tooltip.js";

const props = defineProps({
  features: Array,       // blockgroups.geojson features
  threshold: Number,
  weight: String,        // "bg" (block groups) or "pop" (residents)
});
const emit = defineEmits(["pick"]);
const el = ref(null);
const MAX = 30;

function curves() {
  const out = {};
  for (const k of ["low", "high"]) {
    const rows = props.features.map((f) => f.properties)
      .filter((p) => p.income_group === k && p.status === "ok" && p.walk_min != null);
    const w = (p) => (props.weight === "pop" ? p.pop : 1);
    const total = d3.sum(rows, w);
    out[k] = d3.range(0, MAX + 0.5, 0.5).map((t) => ({ t, v: total ? d3.sum(rows.filter((p) => p.walk_min <= t), w) / total : 0 }));
  }
  return out;
}

function draw() {
  const C = curves();
  const W = chartWidth(el.value), H = 190, pad = { l: 36, r: 12, t: 10, b: 26 };
  const x = d3.scaleLinear().domain([0, MAX]).range([pad.l, W - pad.r]);
  const y = d3.scaleLinear().domain([0, 1]).range([H - pad.b, pad.t]);
  const at = (k, t) => C[k][Math.round(t * 2)].v;
  el.value.innerHTML = "";
  const th = props.threshold;
  const svg = d3.select(el.value).append("svg").attr("viewBox", `0 0 ${W} ${H}`).attr("role", "img")
    .attr("aria-label", `Share within ${th} minutes: lower income ${pct(at("low", th))}, higher income ${pct(at("high", th))}`);
  svg.append("g").attr("class", "grid").selectAll("line").data([0, 0.25, 0.5, 0.75, 1]).join("line")
    .attr("x1", pad.l).attr("x2", W - pad.r).attr("y1", (d) => y(d)).attr("y2", (d) => y(d));
  svg.append("g").selectAll("text").data([0, 0.5, 1]).join("text").attr("x", pad.l - 6).attr("y", (d) => y(d) + 4)
    .attr("text-anchor", "end").text(pct);
  svg.append("g").selectAll("text").data([0, 5, 10, 15, 20, 25, 30]).join("text").attr("x", (d) => x(d)).attr("y", H - 8)
    .attr("text-anchor", "middle").text((d) => d);
  svg.append("text").attr("x", W - pad.r).attr("y", H - 8 + 0).attr("dy", "-12").attr("text-anchor", "end").text("minutes");
  // gap band between the curves up to the threshold
  const band = d3.range(0, th * 2 + 1).map((i) => ({ t: i / 2, a: C.low[i].v, b: C.high[i].v }));
  svg.append("path").datum(band).attr("fill", "var(--bsc-ink)").attr("opacity", 0.07)
    .attr("d", d3.area().x((d) => x(d.t)).y0((d) => y(d.a)).y1((d) => y(d.b)));
  for (const k of ["high", "low"]) {
    svg.append("path").datum(C[k]).attr("fill", "none").attr("stroke", `var(--bsc-${k})`).attr("stroke-width", 2.2)
      .attr("d", d3.line().x((d) => x(d.t)).y((d) => y(d.v)));
  }
  svg.append("line").attr("x1", x(th)).attr("x2", x(th)).attr("y1", pad.t).attr("y2", H - pad.b)
    .attr("stroke", "var(--bsc-ink)").attr("stroke-dasharray", "3 3");
  for (const k of ["low", "high"]) {
    svg.append("circle").attr("cx", x(th)).attr("cy", y(at(k, th))).attr("r", 4)
      .attr("fill", `var(--bsc-${k})`).attr("stroke", "var(--bsc-surface)").attr("stroke-width", 2);
  }
  const lo = at("low", th), hi = at("high", th);
  const labels = [{ k: "low", v: lo }, { k: "high", v: hi }].sort((a, b) => b.v - a.v);
  labels.forEach((d, i) => {
    const yy = Math.max(pad.t + 10, Math.min(H - pad.b - 4, y(d.v) + (i === 0 ? -8 : 14)));
    svg.append("text").attr("x", x(th) + 7).attr("y", yy).style("fill", "var(--bsc-ink)").text(pct(d.v));
  });
  const tAt = (ev) => Math.max(0, Math.min(MAX, Math.round(x.invert(d3.pointer(ev, svg.node())[0]))));
  svg.append("rect").attr("x", pad.l).attr("y", pad.t).attr("width", W - pad.l - pad.r).attr("height", H - pad.t - pad.b)
    .attr("fill", "transparent").style("cursor", "pointer")
    .on("mousemove", (ev) => {
      const t = tAt(ev);
      showTip(`<b>Within ${t} min</b><br>Lower income: ${pct(at("low", t))}<br>Higher income: ${pct(at("high", t))}`, ev.clientX, ev.clientY);
    })
    .on("mouseleave", hideTip)
    .on("click", (ev) => { const t = tAt(ev); if ([5, 10, 15].includes(t)) emit("pick", t); });
}
onMounted(draw);
onResize(el, draw);
watch(() => [props.threshold, props.weight, themeTick.value], draw);
</script>

<template><div ref="el" class="chart"></div></template>
