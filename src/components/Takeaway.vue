<script setup>
// One sentence stating what the view currently shows, computed from the data.
defineProps({ label: { type: String, default: "What this shows" } });
</script>

<template>
  <p class="takeaway mb-0" aria-live="polite"><span class="eyebrow"><i class="bi bi-lightbulb" aria-hidden="true"></i>{{ label }}</span><slot /></p>
</template>
