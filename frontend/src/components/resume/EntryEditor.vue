<script setup lang="ts">
import { ChevronDown, ChevronUp, Plus, Trash2 } from '@lucide/vue'
import { confirmAction } from '../../composables/feedback'
import type { Entry } from '../../types/platform'
const entries = defineModel<Entry[]>({ required: true })
const props = defineProps<{ project?: boolean }>()
function add() {
  entries.value.push({ type: props.project ? undefined : 'intern', id: crypto.randomUUID(), title: '', subtitle: '', from: '', to: '', description: '' })
}
function move(i: number, offset: number) {
  const [item] = entries.value.splice(i, 1)
  if (item) entries.value.splice(i + offset, 0, item)
}
async function remove(i: number) {
  const item = entries.value[i]
  if (!item) return
  if ((item.description || item.title || item.subtitle) &&
    !await confirmAction('移除这段经历？', '保存当前简历后，这段经历将从新版本中移除，旧版本仍会保留。', '移除', true)) return
  entries.value.splice(i, 1)
}
</script>

<template>
  <div class="entry-editor stack">
    <div v-for="(entry, index) in entries" :key="entry.id" class="form-grid">
      <div class="wide spread">
        <strong>{{ project ? '项目' : '经历' }} {{ index + 1 }}</strong>
        <div class="inline">
          <button type="button" class="icon-btn" aria-label="上移" :disabled="!index" @click="move(index,-1)"><ChevronUp /></button>
          <button type="button" class="icon-btn" aria-label="下移" :disabled="index === entries.length - 1" @click="move(index,1)"><ChevronDown /></button>
          <button type="button" class="icon-btn" :aria-label="'移除' + (entry.title || '经历')" @click="remove(index)"><Trash2 /></button>
        </div>
      </div>
      <label class="field phone-wide">
        {{ props.project ? '项目名称' : '公司名称' }}
        <input v-model="entry.title" class="control" :placeholder="props.project ? '输入项目名称' : '输入公司名称'" maxlength="100" />
      </label>
      <label class="field phone-wide">
        {{ props.project ? '担任角色' : '岗位名称' }}
        <input v-model="entry.subtitle" class="control" placeholder="输入你的角色" maxlength="100" />
      </label>
      <label v-if="!project" class="field wide">经历类型
        <select v-model="entry.type" class="control"><option value="intern">实习</option><option value="formal">正式工作</option></select>
      </label>
      <label class="field phone-wide">开始月份<input v-model="entry.from" type="month" class="control" /></label>
      <label class="field phone-wide">结束月份（留空至今）<input v-model="entry.to" type="month" class="control" /></label>
      <label class="field wide">
        {{ props.project ? '项目描述' : '工作内容' }}
        <textarea v-model="entry.description" class="control" rows="5" maxlength="3000" placeholder="描述你的职责、采取的行动和可验证的结果"></textarea>
      </label>
    </div>
    <button type="button" class="btn btn-soft" @click="add"><Plus />添加{{ props.project ? '项目' : '工作' }}经历</button>
  </div>
</template>

<style scoped>
.form-grid + .form-grid { border-top: 1px solid var(--line); padding-top: 13px; }
.inline { gap: 1px; }
.wide.spread { margin-bottom: -8px; }
.wide strong { font-size: 13px; color: var(--primary); }
</style>
