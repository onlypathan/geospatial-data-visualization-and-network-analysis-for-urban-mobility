<script setup>
defineProps({ icon: String, value: [String, Number], label: String });
</script>

<template>
  <div class="kpi">
    <i :class="['bi', icon]" aria-hidden="true"></i>
    <div class="min-w-0"><div class="v">{{ value }}</div><div class="k">{{ label }}</div></div>
  </div>
</template>
