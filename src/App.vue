<script setup>
import { ref, shallowRef, computed, onMounted, onBeforeUnmount, provide } from "vue";
import { loadAll } from "./lib/data.js";
import { hideTip } from "./lib/tooltip.js";
import OverviewView from "./views/OverviewView.vue";
import FlowsView from "./views/FlowsView.vue";
import ReachView from "./views/ReachView.vue";
import AccessView from "./views/AccessView.vue";
import AboutView from "./views/AboutView.vue";

const TABS = [
  { id: "overview", label: "Overview", icon: "bi-bar-chart-fill", comp: OverviewView },
  { id: "flows", label: "Trip Flows", icon: "bi-diagram-3", comp: FlowsView },
  { id: "reach", label: "Reachability", icon: "bi-geo-alt-fill", comp: ReachView },
  { id: "access", label: "Access vs Use", icon: "bi-people-fill", comp: AccessView },
  { id: "about", label: "About", icon: "bi-info-circle-fill", comp: AboutView },
];

const D = shallowRef(null);
const error = ref("");
const menuOpen = ref(false);
provide("data", D);

const fromHash = () => {
  const h = location.hash.replace("#", "");
  return TABS.some((t) => t.id === h) ? h : "overview";
};
const tab = ref(fromHash());
const onHash = () => { tab.value = fromHash(); menuOpen.value = false; hideTip(); window.scrollTo(0, 0); };
const current = computed(() => TABS.find((t) => t.id === tab.value).comp);

onMounted(async () => {
  window.addEventListener("hashchange", onHash);
  try { D.value = await loadAll(); } catch (e) { error.value = e.message; }
});
onBeforeUnmount(() => window.removeEventListener("hashchange", onHash));
</script>

<template>
  <header class="site-header">
    <div class="wrap">
      <a class="brand" href="#overview" aria-label="LA BikeScope home">
        <span class="brand-mark" aria-hidden="true"><i class="bi bi-bicycle"></i></span>
        <span><strong>LA BikeScope</strong><small>LA Metro Bike Share · Oct 2025 – Sep 2026</small></span>
      </a>
      <button class="menu-toggle" type="button" aria-controls="site-nav" :aria-expanded="menuOpen"
        :aria-label="menuOpen ? 'Close navigation menu' : 'Open navigation menu'" @click="menuOpen = !menuOpen">
        <i :class="['bi', menuOpen ? 'bi-x-lg' : 'bi-list']" aria-hidden="true"></i>
      </button>
      <nav id="site-nav" class="site-nav" :class="{ open: menuOpen }" aria-label="Main navigation">
        <a v-for="t in TABS" :key="t.id" :href="'#' + t.id" :class="{ active: tab === t.id }" :aria-current="tab === t.id ? 'page' : null">
          <i :class="['bi', t.icon]" aria-hidden="true"></i><span>{{ t.label }}</span>
        </a>
      </nav>
    </div>
  </header>

  <main class="page wrap">
    <div v-if="error" class="alert alert-danger" role="alert">
      <h2 class="h5">Data not found</h2>
      <p class="mb-1">{{ error }}</p>
      <p class="mb-0">Copy the pipeline output (<code>bikescope-data/data/out/</code>) into <code>public/data/</code>, then reload.</p>
    </div>
    <div v-else-if="!D" class="d-flex align-items-center gap-2 text-ink-3 py-5">
      <div class="spinner-border spinner-border-sm" role="status"></div> Loading data…
    </div>
    <KeepAlive v-else>
      <component :is="current" :key="tab" />
    </KeepAlive>
  </main>
</template>
