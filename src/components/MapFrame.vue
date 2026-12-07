<script setup>
// A map card: title bar, MapLibre basemap + deck.gl overlay, region jump buttons, a floating
// control panel (slot "controls"), a collapsible legend (slot "legend"), a status badge, attribution.
import { ref, onMounted, onActivated, onBeforeUnmount } from "vue";
import { createMap, fitRegion, REGION_LABELS } from "../lib/map.js";
import { hideTip } from "../lib/tooltip.js";

const props = defineProps({
  title: { type: String, default: "" },
  icon: { type: String, default: "bi-map" },
  pitch: { type: Number, default: 0 },
  bearing: { type: Number, default: 0 },
  regions: { type: Array, default: () => ["all", "dtla", "west", "noho"] },
  label: { type: String, default: "Map" },
  badge: { type: String, default: "" },
});
const emit = defineEmits(["ready"]);
const el = ref(null);
const legendOpen = ref(typeof window === "undefined" || window.innerWidth >= 576);
let inst = null;

onMounted(async () => {
  inst = await createMap(el.value, { pitch: props.pitch, bearing: props.bearing });
  inst.map.getCanvas().addEventListener("mouseleave", hideTip);
  emit("ready", inst);
});
onActivated(() => inst && inst.map.resize());
onBeforeUnmount(() => inst && inst.map.remove());

const labels = { ...REGION_LABELS, county: "LA County" };
const jump = (k) => inst && fitRegion(inst.map, k);
</script>

<template>
  <section class="panel map-card">
    <div v-if="title" class="panel-bar">
      <h2 class="panel-title"><i :class="['bi', icon]" aria-hidden="true"></i>{{ title }}</h2>
      <slot name="bar" />
    </div>
    <div class="map-stage">
    <div class="map-frame">
      <div ref="el" class="map" role="region" :aria-label="label"></div>
      <div class="map-jump" role="group" aria-label="Jump to area">
        <button v-for="k in regions" :key="k" type="button" class="btn btn-outline-bsc btn-sm" @click="jump(k)">{{ labels[k] }}</button>
      </div>
      <div v-if="badge" class="map-badge"><span class="badge rounded-pill">{{ badge }}</span></div>
      <div class="map-legend" :class="{ closed: !legendOpen }">
        <button type="button" class="legend-toggle" :aria-expanded="legendOpen" @click="legendOpen = !legendOpen">
          <span>Legend</span><span aria-hidden="true">{{ legendOpen ? "–" : "+" }}</span>
        </button>
        <div v-show="legendOpen" class="legend-body"><slot name="legend" /></div>
      </div>
      <div class="map-attr">
        © <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> contributors ·
        © <a href="https://carto.com/attributions" target="_blank" rel="noopener">CARTO</a>
      </div>
    </div>
    <!-- Floats over the map's top-right corner; on phones it moves under the map. -->
    <div v-if="$slots.controls" class="map-float map-controls"><slot name="controls" /></div>
    </div>
  </section>
</template>
