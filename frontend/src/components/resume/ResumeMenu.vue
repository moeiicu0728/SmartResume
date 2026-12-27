<script setup lang="ts">
import { Copy, Eye, History, PenLine, ScanText, Star, Trash2, WandSparkles } from '@lucide/vue'
import type { Resume } from '../../types/platform'
import type { ResumeAction } from './ResumeActions.vue'
import UiMenu from '../ui/UiMenu.vue'
import { useWorkspace } from '../../stores/workspace'
defineProps<{ resume: Resume }>()
const emit = defineEmits<{ action: [type: ResumeAction, resume: Resume] }>()
const workspace = useWorkspace()
</script>

<template>
  <UiMenu :label="resume.title + '的更多操作'">
    <button class="menu-row" @click="emit('action', 'preview', resume)"><Eye />预览简历</button>
    <button class="menu-row" @click="emit('action', 'rename', resume)"><PenLine />重命名</button>
    <button class="menu-row" @click="emit('action', 'duplicate', resume)"><Copy />创建副本</button>
    <button v-if="resume.id !== workspace.data.primaryId" class="menu-row" @click="emit('action', 'primary', resume)"><Star />设为默认</button>
    <button class="menu-row" @click="emit('action', 'versions', resume)"><History />历史版本</button>
    <div class="menu-line"></div>
    <RouterLink class="menu-row" :to="'/diagnosis?resume=' + resume.id"><ScanText />AI 简历诊断</RouterLink>
    <RouterLink class="menu-row" :to="'/polish?resume=' + resume.id"><WandSparkles />AI 简历润色</RouterLink>
    <div class="menu-line"></div>
    <button class="menu-row danger" @click="emit('action', 'archive', resume)"><Trash2 />移除简历</button>
  </UiMenu>
</template>
