<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(defineProps<{
  score: number; label: string; size?: number; suffix?: string; tone?: string; thickness?: number
}>(), { size: 130, suffix: '', tone: 'var(--primary)', thickness: 8 })
const value = computed(() => Math.min(100, Math.max(0, props.score)))
</script>

<template>
  <div class="score-ring" :style="{ '--size': size + 'px', '--tone': tone }"
    role="img" :aria-label="label + ' ' + score + suffix">
    <svg viewBox="0 0 110 110" aria-hidden="true">
      <circle cx="55" cy="55" r="48" :stroke-width="thickness" stroke="var(--ring-bg, #edf0fc)" fill="none" />
      <circle v-if="value" cx="55" cy="55" r="48" pathLength="100" :stroke-width="thickness"
        stroke="var(--tone)" stroke-linecap="round" fill="none"
        :stroke-dasharray="value + ' 100'" transform="rotate(-90 55 55)" />
    </svg>
    <div class="center numeric"><strong>{{ score }}<small>{{ suffix }}</small></strong><span>{{ label }}</span></div>
  </div>
</template>

<style scoped>
.score-ring { flex: none; width: var(--size); height: var(--size); position: relative; }
svg { width: 100%; height: 100%; }
.center { position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 4px; }
.center strong { font-size: calc(var(--size) * .254); letter-spacing: -.04em; line-height: 1.08; font-weight: 670; }
.center small { font-size: .55em; margin-left: 2px; }
.center span { color: var(--muted); font-size: clamp(11px,calc(var(--size) * .095),14px); }
</style>
