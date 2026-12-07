// MapLibre basemap + deck.gl overlay, shared by every map view.
import * as maplibregl from "maplibre-gl";
// MapLibre 6 runs its tile parsing in a separate worker file; Vite copies it into the
// build with "?url" and MapLibre is told where to find it.
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?url";
maplibregl.setWorkerUrl(new URL(workerUrl, import.meta.url).href);
import { MapboxOverlay } from "@deck.gl/mapbox";
import { isDark } from "./theme.js";

export const REGIONS = {
  all: [[-118.52, 33.91], [-118.17, 34.19]],
  dtla: [[-118.32, 33.98], [-118.21, 34.12]],
  west: [[-118.5, 33.92], [-118.38, 34.08]],
  noho: [[-118.405, 34.145], [-118.34, 34.185]],
  county: [[-118.95, 33.7], [-117.65, 34.82]],
};
export const REGION_LABELS = { all: "All areas", dtla: "Downtown", west: "Westside", noho: "North Hollywood" };

async function basemapStyle() {
  const url = isDark()
    ? "https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json"
    : "https://basemaps.cartocdn.com/gl/positron-gl-style/style.json";
  try {
    const ctl = new AbortController();
    const timer = setTimeout(() => ctl.abort(), 6000);
    const r = await fetch(url, { signal: ctl.signal });
    clearTimeout(timer);
    if (!r.ok) throw new Error(String(r.status));
    return await r.json();
  } catch {
    // No basemap (offline or blocked): plain background so the data layers still render.
    return { version: 8, sources: {}, layers: [{ id: "bg", type: "background", paint: { "background-color": isDark() ? "#15181d" : "#eef0f2" } }] };
  }
}

export async function createMap(container, { pitch = 0, bearing = 0, bounds = REGIONS.all } = {}) {
  const map = new maplibregl.Map({
    container,
    style: await basemapStyle(),
    bounds,
    fitBoundsOptions: { padding: 30 },
    pitch,
    bearing,
    dragRotate: pitch > 0,
    attributionControl: false,
  });
  map.addControl(new maplibregl.NavigationControl({ showCompass: pitch > 0 }), "top-right");
  const overlay = new MapboxOverlay({ interleaved: false, layers: [] });
  map.addControl(overlay);
  return { map, overlay };
}

export function fitRegion(map, key) {
  map.fitBounds(REGIONS[key], { padding: 30, duration: 800 });
}
