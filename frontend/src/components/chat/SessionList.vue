<script setup lang="ts">
import { MessageCircle, Plus } from '@lucide/vue'
import { useWorkspace } from '../../stores/workspace'
import { relativeTime } from '../../utils/format'
import UiButton from '../ui/UiButton.vue'

defineProps<{ active?: string; disabled: boolean }>()
defineEmits<{ select: [id: string] }>()
const workspace = useWorkspace()
</script>

<template>
  <div class="sessions">
    <UiButton :icon="Plus" variant="soft" :disabled="disabled" class="w-full" @click="$emit('select','')">新建对话</UiButton>
    <h3>最近会话</h3>
    <div class="list">
      <button v-for="item in workspace.data.conversations" :key="item.id" :disabled="disabled"
        :aria-pressed="item.id === active" :title="item.title" @click="$emit('select',item.id)">
        <MessageCircle />
        <div><span class="truncate block">{{ item.title }}</span><small>{{ relativeTime(item.updatedAt) }}</small></div>
      </button>
      <p v-if="!workspace.data.conversations.length" class="helper">还没有会话记录</p>
    </div>
  </div>
</template>

<style scoped>
.sessions { display: flex; flex-direction: column; max-height: 100%; }
.sessions h3 { margin: 22px 9px 9px; font-size: 12px; font-weight: 520; color: var(--muted); }
.list { overflow-y: auto; overscroll-behavior: contain; display: grid; grid-template-columns: minmax(0,1fr); gap: 5px; }
.list > button { display: flex; padding: 11px 10px; gap: 9px; border-radius: 9px; text-align: left; font-size: 13px; color: #394661; }
.list > button:not(:disabled):hover { background: #f2f4fa; }
.list > button[aria-pressed=true] { color: var(--primary); font-weight: 570; background: #edeeff; }
.list svg { margin-top: 3px; width: 15px; height: 15px; }
.list small { display: block; margin-top: 2px; font-size: 11px; color: var(--muted); font-weight: 400; }
.list p { padding: 9px; }
</style>
