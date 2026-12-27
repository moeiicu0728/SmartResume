<script setup lang="ts">
import type { Component } from 'vue'
import { FileSearch } from '@lucide/vue'
defineProps<{ title: string; text?: string; icon?: Component }>()
</script>

<template>
  <div class="empty-state">
    <span class="icon-block"><component :is="icon || FileSearch" /></span>
    <h3>{{ title }}</h3>
    <p v-if="text" class="helper">{{ text }}</p>
    <div v-if="$slots.default" class="actions justify-center"><slot /></div>
  </div>
</template>

<style scoped>
.empty-state { padding: 42px 18px; text-align: center; }
.empty-state h3 { font-size: 16px; font-weight: 600; margin: 13px 0 4px; }
.empty-state .icon-block { width: 50px; height: 50px; border-radius: 15px; }
.empty-state .actions { margin-top: 18px; }
</style>
