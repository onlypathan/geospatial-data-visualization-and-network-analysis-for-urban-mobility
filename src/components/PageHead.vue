<script setup>
defineProps({ icon: String, title: String });
</script>

<template>
  <header class="page-head">
    <span class="icon" aria-hidden="true"><i :class="['bi', icon]"></i></span>
    <div><h1>{{ title }}</h1><p><slot /></p></div>
  </header>
</template>
