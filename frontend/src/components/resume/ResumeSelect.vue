<script setup lang="ts">
import { computed } from 'vue'
import { ChevronDown, FileText } from '@lucide/vue'
import { useWorkspace } from '../../stores/workspace'
import { current } from '../../utils/format'

const id = defineModel<string>({ required: true })
defineProps<{ disabled?: boolean; versionNo?: number }>()
const workspace = useWorkspace()
const options = computed(() => workspace.data.resumes)
function choose(event: Event) {
  const control = event.target as HTMLSelectElement
  const next = control.value
  // 路由守卫可能异步取消，先保留当前值，等父组件确认后再切换显示。
  control.value = id.value
  id.value = next
}
</script>

<template>
  <label class="select-box resume-select">
    <FileText />
    <select :value="id" aria-label="选择简历" :disabled="disabled || !options.length" @change="choose">
      <option v-if="!options.length" value="">暂无简历</option>
      <option v-for="r in options" :key="r.id" :value="r.id">{{ r.title }} · V{{ r.id === id && versionNo ? versionNo : current(r).no }}</option>
    </select>
    <ChevronDown />
  </label>
</template>

<style scoped>
.resume-select { min-width: min(238px, 100%); max-width: min(365px, 100%); }
.resume-select select { padding-left: 38px; }
.resume-select > svg:first-child { left: 13px; width: 16px; height: 16px; color: var(--primary); }
@media (max-width: 640px) { .resume-select { width: 100%; max-width: 100%; } }
</style>
