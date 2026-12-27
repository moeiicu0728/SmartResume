<script setup lang="ts">
import type { TemplateId } from '../../types/platform'
import { useWorkspace } from '../../stores/workspace'
import { Check } from '@lucide/vue'
const selected = defineModel<TemplateId>({ required: true })
const workspace = useWorkspace()
</script>

<template>
  <div class="template-list" role="group" aria-label="选择简历模板">
    <button v-for="t in workspace.data.templates" :key="t.id" type="button"
      :style="{ '--tone': t.color }" :aria-pressed="t.id === selected" :title="t.description" @click="selected = t.id">
      <span class="sheet" :class="t.id"><i></i><b></b><em></em><b></b><em></em></span>
      <span>{{ t.name }}</span>
      <span v-if="selected === t.id" class="picked"><Check /></span>
    </button>
  </div>
</template>

<style scoped>
.template-list { display: grid; grid-template-columns: repeat(3,minmax(0,1fr)); gap: 11px; }
.template-list button { position: relative; display: grid; gap: 8px; justify-items: center; background: var(--page); padding: 13px 4px 8px; border: 1px solid var(--border); border-radius: 10px; font-size: 13px; color: var(--soft-ink); }
.template-list button[aria-pressed='true'] { border-color: var(--primary); background: #f3f3ff; color: var(--primary); box-shadow: inset 0 0 0 .5px var(--primary); }
.sheet { display: block; width: 54px; height: 68px; border-radius: 3px; background: white; box-shadow: 0 2px 6px #1724521a; padding: 6px; }
.sheet i { display: block; width: 40%; height: 4px; background: #23324e; margin: 3px 0 6px; }
.sheet.minimal i { margin-inline: auto; }
.sheet.modern i { width: calc(100% + 12px); margin: -6px -6px 7px; border-radius: 3px 3px 0 0; height: 16px; background: var(--tone); }
.sheet b { display: block; width: 47%; height: 3px; margin: 6px 0 4px; background: var(--tone); opacity: .8; }
.sheet em { display: block; height: 10px; background: repeating-linear-gradient(#d1d8e5 0px 2px,transparent 2px 4px); }
.picked { position: absolute; right: 6px; top: 6px; border-radius: 50%; background: var(--primary); color: white; width: 17px; height: 17px; display: grid; place-items: center; }
.picked svg { width: 12px; height: 12px; stroke-width: 3; }
@media (max-width: 420px) { .template-list { gap: 6px; } .picked { top: 3px; right: 3px; } }
</style>
