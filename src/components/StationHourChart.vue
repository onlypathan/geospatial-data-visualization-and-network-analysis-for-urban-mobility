<script setup>
// One station's average departures and arrivals per day, by hour.
import { ref, watch, onMounted } from "vue";
import * as d3 from "d3";
import { chartWidth, onResize } from "../lib/chartSize.js";
import { hh, themeTick } from "../lib/theme.js";
import { showTip, hideTip } from "../lib/tooltip.js";

const props = defineProps({ row: Object, hour: Number });
const el = ref(null);

function draw() {
  if (!props.row) return;
  const { dep, arr } = props.row;
  const W = chartWidth(el.value), H = 130, pad = { l: 30, r: 10, t: 8, b: 22 };
  const x = d3.scaleLinear().domain([0, 23]).range([pad.l, W - pad.r]);
  const y = d3.scaleLinear().domain([0, Math.max(0.5, d3.max([...dep, ...arr]))]).nice().range([H - pad.b, pad.t]);
  el.value.innerHTML = "";
  const svg = d3.select(el.value).append("svg").attr("viewBox", `0 0 ${W} ${H}`).attr("role", "img")
    .attr("aria-label", `At ${hh(props.hour)}: ${dep[props.hour].toFixed(1)} departures and ${arr[props.hour].toFixed(1)} arrivals per day`);
  svg.append("g").attr("class", "grid").selectAll("line").data(y.ticks(3)).join("line")
    .attr("x1", pad.l).attr("x2", W - pad.r).attr("y1", (d) => y(d)).attr("y2", (d) => y(d));
  svg.append("g").selectAll("text").data(y.ticks(3)).join("text").attr("x", pad.l - 6).attr("y", (d) => y(d) + 4)
    .attr("text-anchor", "end").text((d) => d);
  svg.append("g").selectAll("text").data([0, 6, 12, 18, 23]).join("text").attr("x", (d) => x(d)).attr("y", H - 5)
    .attr("text-anchor", "middle").text((d) => hh(d).slice(0, 2));
  svg.append("line").attr("x1", x(props.hour)).attr("x2", x(props.hour)).attr("y1", pad.t).attr("y2", H - pad.b)
    .attr("stroke", "var(--bsc-ink)").attr("stroke-dasharray", "3 3");
  const line = (arrv) => d3.line().x((d, i) => x(i)).y((d) => y(d)).curve(d3.curveMonotoneX)(arrv);
  svg.append("path").attr("d", line(dep)).attr("fill", "none").attr("stroke", "var(--bsc-out)").attr("stroke-width", 2);
  svg.append("path").attr("d", line(arr)).attr("fill", "none").attr("stroke", "var(--bsc-in)").attr("stroke-width", 2);
  const at = (ev) => Math.max(0, Math.min(23, Math.round(x.invert(d3.pointer(ev, svg.node())[0]))));
  svg.append("rect").attr("x", pad.l).attr("y", pad.t).attr("width", W - pad.l - pad.r).attr("height", H - pad.t - pad.b)
    .attr("fill", "transparent")
    .on("mousemove", (ev) => { const h = at(ev); showTip(`<b>${hh(h)}</b><br>Departures: ${dep[h].toFixed(2)}/day<br>Arrivals: ${arr[h].toFixed(2)}/day`, ev.clientX, ev.clientY); })
    .on("mouseleave", hideTip);
}
onMounted(draw);
onResize(el, draw);
watch(() => [props.row, props.hour, themeTick.value], draw);
</script>

<template><div ref="el" class="chart"></div></template>
