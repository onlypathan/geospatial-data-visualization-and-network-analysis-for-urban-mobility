// Charts draw at their container's real width (so text stays 11-12px), and redraw when it changes.
import { onMounted, onBeforeUnmount } from "vue";

export function chartWidth(el, fallback = 330) {
  const w = el && el.clientWidth;
  return Math.max(260, w || fallback);
}

export function onResize(elRef, draw) {
  let ro = null, last = 0;
  onMounted(() => {
    ro = new ResizeObserver(([entry]) => {
      const w = Math.round(entry.contentRect.width);
      if (w > 0 && w !== last) { last = w; draw(); }
    });
    if (elRef.value) ro.observe(elRef.value);
  });
  onBeforeUnmount(() => ro && ro.disconnect());
}
