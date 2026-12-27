<script setup lang="ts">
import { Box, Building2, Layers2, Leaf, Orbit, Shapes, Sparkles } from '@lucide/vue'
import type { Job } from '../../types/platform'
import type { Component } from 'vue'
defineProps<{ job: Job }>()
const icons: Record<string, Component> = { layers: Layers2, leaf: Leaf, orbit: Orbit, figures: Shapes, box: Box, spark: Sparkles }
</script>

<template>
  <span class="company-mark" :style="{ background: job.color }" aria-hidden="true"><component :is="icons[job.mark] || Building2" /></span>
</template>

<style scoped>
.company-mark { display: inline-grid; place-items: center; width: 40px; height: 40px; flex-shrink: 0; border-radius: 11px; color: #fff; }
.company-mark svg { width: 59%; height: 59%; stroke-width: 2.15; }
</style>
