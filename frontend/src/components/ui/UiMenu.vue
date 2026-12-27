<script setup lang="ts">
import { nextTick, ref, useId, watch } from 'vue'
import type { Component } from 'vue'
import { Ellipsis } from '@lucide/vue'
import { useRoute } from 'vue-router'

withDefaults(defineProps<{ label: string; icon?: Component; width?: number; triggerClass?: string }>(), { width: 170 })
const open = ref(false)
const root = ref<HTMLElement>()
const trigger = ref<HTMLButtonElement>()
const popup = ref<HTMLDivElement>()
const position = ref({ left: '0px', top: '0px' })
const id = useId()
const route = useRoute()
watch(() => route.fullPath, () => { open.value = false })

function outside(event: Event) {
  const node = event.target as Node
  if (!root.value?.contains(node) && !popup.value?.contains(node)) open.value = false
}
function closeWithFocus() {
  open.value = false
  trigger.value?.focus()
}
function positionMenu() {
  if (!trigger.value || !popup.value) return
  const rect = trigger.value.getBoundingClientRect()
  const { offsetWidth: w, offsetHeight: h } = popup.value
  const top = rect.bottom + h + 16 > innerHeight && rect.top > h + 12 ? rect.top - h - 6 : rect.bottom + 6
  position.value = {
    top: Math.max(8, Math.min(innerHeight - h - 8, top)) + 'px',
    left: Math.max(10, Math.min(innerWidth - w - 10, rect.right - w)) + 'px',
  }
}
function navigate(event: KeyboardEvent) {
  if (event.key === 'Escape') return closeWithFocus()
  if (!['ArrowDown', 'ArrowUp'].includes(event.key)) return
  event.preventDefault()
  const choices = Array.from(popup.value?.querySelectorAll<HTMLElement>('a,button:not(:disabled)') ?? [])
  const i = choices.indexOf(document.activeElement as HTMLElement)
  choices[(i + (event.key === 'ArrowDown' ? 1 : -1) + choices.length) % choices.length]?.focus()
}
watch(open, (active, _, cleanup) => {
  if (!active) return
  const scroll = (evt: Event) => {
    if (!popup.value?.contains(evt.target as Node)) positionMenu()
  }
  document.addEventListener('pointerdown', outside)
  document.addEventListener('focusin', outside)
  window.addEventListener('resize', positionMenu)
  document.addEventListener('scroll', scroll, true)
  cleanup(() => {
    document.removeEventListener('pointerdown', outside)
    document.removeEventListener('focusin', outside)
    window.removeEventListener('resize', positionMenu)
    document.removeEventListener('scroll', scroll, true)
  })
  nextTick(() => {
    positionMenu()
    popup.value?.querySelector<HTMLElement>('a,button:not(:disabled)')?.focus({ preventScroll: true })
  })
})
</script>

<template>
  <div ref="root" class="menu-host" @click.stop>
    <button ref="trigger" type="button" :class="triggerClass || 'icon-btn'" :aria-label="label"
      :aria-expanded="open" :aria-controls="open ? id : undefined" :title="label"
      @click="open = !open" @keydown.esc="closeWithFocus" @keydown.down.prevent="open = true">
      <slot name="trigger"><component :is="icon || Ellipsis" /></slot>
    </button>
    <Teleport to="body">
      <div v-if="open" :id="id" ref="popup" class="ui-menu popover" :aria-label="label" role="group"
        :style="{ ...position, width: width + 'px' }" @keydown="navigate" @click.stop="open = false">
        <slot :close="closeWithFocus" />
      </div>
    </Teleport>
  </div>
</template>

<style scoped>
.menu-host { display: inline-flex; flex-shrink: 0; }
.ui-menu { position: fixed; z-index: 100; max-width: calc(100vw - 20px); max-height: min(450px, 82dvh); overflow: auto; }
.ui-menu :deep(.menu-row:focus:not(:focus-visible)) { outline: none; }
</style>
