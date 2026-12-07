<script setup>
// Average rides per day by hour, weekday vs weekend. Marks the selected hour; click to pick an hour.
import { ref, watch, onMounted } from "vue";
import * as d3 from "d3";
import { chartWidth, onResize } from "../lib/chartSize.js";
import { hh, themeTick } from "../lib/theme.js";
import { showTip, hideTip } from "../lib/tooltip.js";

const props = defineProps({ rides: Array, hour: Number, day: String });
const emit = defineEmits(["pick"]);
const el = ref(null);

function draw() {
  const W = chartWidth(el.value), H = 176, pad = { l: 34, r: 10, t: 10, b: 24 };
  const R = props.rides;
  const x = d3.scaleLinear().domain([0, 23]).range([pad.l, W - pad.r]);
  const y = d3.scaleLinear().domain([0, d3.max(R, (r) => Math.max(r.weekday, r.weekend))]).nice().range([H - pad.b, pad.t]);
  el.value.innerHTML = "";
  const svg = d3.select(el.value).append("svg").attr("viewBox", `0 0 ${W} ${H}`).attr("role", "img")
    .attr("aria-label", `Average rides per day by hour. At ${hh(props.hour)}: ${R[props.hour].weekday.toFixed(0)} on weekdays, ${R[props.hour].weekend.toFixed(0)} on weekends.`);
  svg.append("g").attr("class", "grid").selectAll("line").data(y.ticks(4)).join("line")
    .attr("x1", pad.l).attr("x2", W - pad.r).attr("y1", (d) => y(d)).attr("y2", (d) => y(d));
  svg.append("g").selectAll("text").data(y.ticks(4)).join("text")
    .attr("x", pad.l - 6).attr("y", (d) => y(d) + 4).attr("text-anchor", "end").text((d) => d);
  svg.append("g").selectAll("text").data([0, 6, 12, 18, 23]).join("text")
    .attr("x", (d) => x(d)).attr("y", H - 6).attr("text-anchor", "middle").text((d) => hh(d).slice(0, 2));
  svg.append("line").attr("x1", x(props.hour)).attr("x2", x(props.hour)).attr("y1", pad.t).attr("y2", H - pad.b)
    .attr("stroke", "var(--bsc-ink)").attr("stroke-dasharray", "3 3");
  (props.day === "weekday" ? ["weekend", "weekday"] : ["weekday", "weekend"]).forEach((k) => {
    svg.append("path").datum(R).attr("fill", "none").attr("stroke", `var(--bsc-${k})`)
      .attr("stroke-width", k === props.day ? 2.5 : 1.5).attr("opacity", k === props.day ? 1 : 0.5)
      .attr("stroke-linejoin", "round")
      .attr("d", d3.line().x((d) => x(d.hour)).y((d) => y(d[k])).curve(d3.curveMonotoneX));
  });
  svg.append("g").selectAll("circle").data(["weekday", "weekend"]).join("circle")
    .attr("cx", x(props.hour)).attr("cy", (k) => y(R[props.hour][k])).attr("r", 4)
    .attr("fill", (k) => `var(--bsc-${k})`).attr("stroke", "var(--bsc-surface)").attr("stroke-width", 2);
  const at = (ev) => Math.max(0, Math.min(23, Math.round(x.invert(d3.pointer(ev, svg.node())[0]))));
  svg.append("rect").attr("x", pad.l).attr("y", pad.t).attr("width", W - pad.l - pad.r).attr("height", H - pad.t - pad.b)
    .attr("fill", "transparent").style("cursor", "pointer")
    .on("mousemove", (ev) => {
      const h = at(ev), r = R[h];
      showTip(`<b>${hh(h)}</b><br>Weekdays: ${r.weekday.toFixed(1)} rides/day<br>Weekends: ${r.weekend.toFixed(1)} rides/day`, ev.clientX, ev.clientY);
    })
    .on("mouseleave", hideTip)
    .on("click", (ev) => emit("pick", at(ev)));
}
onMounted(draw);
onResize(el, draw);
watch(() => [props.hour, props.day, themeTick.value], draw);
</script>

<template><div ref="el" class="chart"></div></template>
