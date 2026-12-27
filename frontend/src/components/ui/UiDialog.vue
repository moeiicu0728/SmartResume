<script setup lang="ts">
import { nextTick, onBeforeUnmount, ref, useId, watch } from 'vue'
import { X } from '@lucide/vue'

const visible = defineModel<boolean>({ required: true })
const props = withDefaults(defineProps<{ title: string; width?: number; busy?: boolean }>(), { width: 470 })
const el = ref<HTMLDialogElement>()
const titleId = useId()
function dismiss() {
  if (!props.busy) visible.value = false
}

watch(visible, async open => {
  await nextTick()
  if (open && !el.value?.open) {
    el.value?.showModal()
    el.value?.querySelector<HTMLElement>('[data-autofocus]')?.focus()
  } else if (!open) {
    el.value?.close()
  }
}, { immediate: true, flush: 'post' })
onBeforeUnmount(() => el.value?.close())
</script>

<template>
  <Teleport to="body">
    <dialog ref="el" class="ui-dialog" :style="{ '--dialog-width': width + 'px' }"
      :aria-labelledby="titleId" @cancel.prevent="dismiss" @click.self="dismiss">
      <div v-if="visible" class="dialog-shell">
        <div class="dialog-heading spread">
          <h2 :id="titleId" class="section-title">{{ title }}</h2>
          <button type="button" class="icon-btn" aria-label="关闭" :disabled="busy" @click="dismiss"><X /></button>
        </div>
        <div class="dialog-body"><slot /></div>
        <div v-if="$slots.footer" class="dialog-footer actions"><slot name="footer" /></div>
      </div>
    </dialog>
  </Teleport>
</template>

<style scoped>
.ui-dialog { width: min(calc(100vw - 28px), var(--dialog-width)); background: white; color: var(--ink); margin: auto; max-height: none; border: 0; border-radius: 18px; box-shadow: 0 22px 88px #0f172a26; }
.ui-dialog[open] { animation: reveal .18s var(--ease); }
.ui-dialog::backdrop { background: rgb(15 23 42 / .37); backdrop-filter: blur(3px); }
.dialog-shell { display: flex; flex-direction: column; max-height: calc(100dvh - 36px); }
.dialog-heading { padding: 19px 22px 12px 25px; }
.dialog-heading h2 { font-size: 18px; }
.dialog-body { padding: 6px 25px 24px; overflow: auto; overscroll-behavior: contain; }
.dialog-footer { justify-content: flex-end; border-top: 1px solid var(--line); padding: 15px 24px; }
@media (max-width: 550px) {
  .dialog-heading { padding: 15px 14px 12px 18px; }
  .dialog-body { padding: 5px 18px 20px; }
  .dialog-footer { padding: 14px 18px; }
}
</style>
