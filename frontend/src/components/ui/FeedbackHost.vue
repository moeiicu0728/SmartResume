<script setup lang="ts">
import { CircleAlert, CircleCheck, Info } from '@lucide/vue'
import { notices, ask, answer } from '../../composables/feedback'
import UiButton from './UiButton.vue'
import UiDialog from './UiDialog.vue'
</script>

<template>
  <div class="notification-stack" role="status" aria-live="polite">
    <div v-for="n in notices" :key="n.key" class="toast reveal" :class="n.type">
      <CircleCheck v-if="n.type === 'success'" /><CircleAlert v-else-if="n.type === 'error'" /><Info v-else />
      {{ n.text }}
    </div>
  </div>
  <UiDialog :model-value="ask.open" :title="ask.title" :width="425" @update:model-value="answer(false)">
    <p class="muted leading-relaxed">{{ ask.text }}</p>
    <template #footer>
      <UiButton @click="answer(false)">取消</UiButton>
      <UiButton :variant="ask.danger ? 'danger' : 'primary'" @click="answer(true)">{{ ask.action }}</UiButton>
    </template>
  </UiDialog>
</template>

<style scoped>
.notification-stack { position: fixed; top: 16px; z-index: 180; left: 50%; transform: translateX(-50%); width: max-content; max-width: calc(100% - 32px); pointer-events: none; }
.toast { padding: 11px 17px; margin-bottom: 10px; line-height: 1.5; border-radius: 11px; background: white; border: 1px solid var(--border); box-shadow: var(--shadow-float); display: flex; align-items: center; gap: 9px; }
.toast svg { color: var(--success); width: 18px; height: 18px; flex-shrink: 0; }
.toast.error svg { color: var(--danger); }
.toast.info svg { color: var(--primary); }
</style>
