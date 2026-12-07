<script setup>
// Bootstrap radio button group (btn-check). v-model gets the selected option's value.
const props = defineProps({
  modelValue: { type: [String, Number], required: true },
  options: { type: Array, required: true }, // [{ value, label }]
  name: { type: String, required: true },
  label: { type: String, default: "" },
});
const emit = defineEmits(["update:modelValue"]);
</script>

<template>
  <div class="btn-group flex-wrap" role="group" :aria-label="label || name">
    <template v-for="o in options" :key="o.value">
      <input :id="`${name}-${o.value}`" type="radio" class="btn-check" :name="name" :value="o.value"
        :checked="o.value === props.modelValue" autocomplete="off" @change="emit('update:modelValue', o.value)" />
      <label class="btn btn-outline-bsc" :for="`${name}-${o.value}`">{{ o.label }}</label>
    </template>
  </div>
</template>
