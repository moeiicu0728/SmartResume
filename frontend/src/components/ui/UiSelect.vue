<script setup lang="ts">
import { ChevronDown } from '@lucide/vue'
const model = defineModel<string>({ required: true })
defineProps<{ label: string; disabled?: boolean }>()
</script>

<template>
  <span class="select-box">
    <select v-model="model" :aria-label="label" :disabled="disabled"><slot /></select>
    <ChevronDown aria-hidden="true" />
  </span>
</template>
