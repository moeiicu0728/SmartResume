<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { AlertCircle, ArrowUpRight, Check, CheckCircle2, ChevronDown, Clipboard, FileText, Loader2, RotateCcw, Sparkles, Square } from '@lucide/vue'
import type { ChatMessage } from '../../types/platform'
import { useWorkspace } from '../../stores/workspace'
import { notify } from '../../composables/feedback'

const props = defineProps<{ message: ChatMessage; runningTool?: string; retry?: boolean }>()
defineEmits<{ retry: [] }>()
import { api } from '../../services/business'
async function pdf() {
  try {
    const data = await api<Blob>('/runs/'+props.message.exportId+'/pdf','GET',undefined,true)
    const link = document.createElement('a')
    link.href = URL.createObjectURL(data)
    link.download='resume.pdf'
    link.click()
    setTimeout(()=>URL.revokeObjectURL(link.href),10000)
  } catch { notify('下载链接有效期为 24 小时，请确认简历仍可访问或重新导出','error') }
}
const workspace = useWorkspace()
const isUser = computed(() => props.message.role === 'user')
const running = computed(() => props.message.status === 'running')
const failed = computed(() => props.message.status === 'error')
const cancelled = computed(() => props.message.status === 'cancelled')
const expanded = ref(running.value)
watch(running, value => { expanded.value = value })
async function copy() {
  try {
    await navigator.clipboard.writeText(props.message.text)
    notify('已复制回答')
  } catch { notify('无法访问剪贴板，请选中文字手动复制', 'error') }
}
</script>

<template>
  <article class="turn-row" :class="{ user: isUser }">
    <div v-if="isUser" class="avatar">
      <img v-if="workspace.data.user.avatar" :src="workspace.data.user.avatar" alt="" />
      <span v-else>{{ workspace.data.user.displayName.slice(0,1) }}</span>
    </div>
    <div v-else class="avatar ai"><Sparkles /></div>
    <div class="message-content">
      <p class="sender">{{ isUser ? '我' : '智历助手' }}</p>
      <div v-if="message.attachment" class="file inline">
        <FileText /><span class="truncate">{{ message.attachment.title }}</span> V{{ message.attachment.versionNo }}
      </div>
      <div v-if="message.steps?.length || runningTool || running || cancelled || failed" class="task-card">
        <component :is="message.steps?.length || runningTool ? 'button' : 'div'" class="spread task-summary"
          :aria-expanded="message.steps?.length || runningTool ? expanded : undefined" @click="expanded = !expanded">
          <span class="inline">
            <Loader2 v-if="running" class="turn tint" /><Square v-else-if="cancelled" />
            <AlertCircle v-else-if="failed" /><CheckCircle2 v-else class="good" />
            {{ message.status==='waiting' ? '需要补充信息' : cancelled ? '已停止生成' : failed ? '任务中断' : running ? (runningTool ? '正在调用工具' : '正在生成回答') : '任务完成' }}
            <span v-if="message.steps?.length" class="small muted">· {{ message.steps.length }} 步</span>
          </span>
          <ChevronDown v-if="message.steps?.length || runningTool" class="chevron" />
        </component>
        <ul v-if="expanded && (message.steps?.length || runningTool)">
          <li v-for="(step,index) in message.steps" :key="index"><Check class="good" />{{ step }}</li>
          <li v-if="runningTool" aria-live="polite"><Loader2 class="tint turn" />{{ runningTool }}</li>
        </ul>
      </div>
      <p v-if="message.text || running" class="text" :class="{ typing: running && !runningTool }">{{ message.text }}</p>
      <div v-if="message.exportId" class="inline"><button class="btn btn-soft" @click="pdf">下载 PDF</button>
        <span class="helper">24 小时内可下载，过期后可重新导出</span></div>
      <RouterLink v-if="message.result" :to="message.result.to" class="result inline">
        <span class="icon-block"><FileText /></span>
        <div class="grow"><strong>{{ message.result.title }}</strong><p class="helper">{{ message.result.subtitle }}</p></div>
        <span class="result-cta">{{ message.result.label }}<ArrowUpRight /></span>
      </RouterLink>
      <div v-if="!isUser && !running" class="inline tools">
        <button v-if="message.text" class="text-btn subtle" title="复制回答" aria-label="复制回答" @click="copy"><Clipboard /></button>
        <button v-if="retry" class="text-btn subtle" @click="$emit('retry')"><RotateCcw />重新生成</button>
      </div>
    </div>
  </article>
</template>

<style scoped>
.turn-row { display: flex; align-items: flex-start; gap: 13px; }
.avatar { flex: none; display: grid; place-items: center; width: 33px; height: 33px; border-radius: 11px; background: var(--tint); color: var(--primary); font-weight: 650; overflow: hidden; }
.avatar img { width: 100%; height: 100%; object-fit: cover; }
.avatar.ai { background: var(--primary); color: white; }
.sender { margin-bottom: 8px; font-size: 14px; font-weight: 620; }
.message-content { flex: 1; padding-top: 3px; }
.file { margin-bottom: 6px; padding: 7px 10px; color: var(--primary); gap: 5px; font-size: 12px; background: var(--tint); width: fit-content; max-width: 100%; border-radius: 8px; white-space: nowrap; }
.file svg { width: 15px; }
.text { font-size: 15px; line-height: 1.85; white-space: pre-wrap; color: #273249; }
.typing::after { content: ""; display: inline-block; height: 16px; width: 2px; margin-left: 3px; background: var(--primary); vertical-align: text-bottom; animation: blink .85s infinite; }
@keyframes blink { 50% { opacity: .1; } }
.task-card { max-width: 430px; border: 1px solid var(--border); background: var(--page); border-radius: 11px; margin: 0 0 12px; }
.task-summary { font-size: 13px; color: var(--soft-ink); width: 100%; padding: 10px 13px; }
.task-card .inline { gap: 7px; }
.task-card svg, .tools svg { width: 15px; height: 15px; }
[aria-expanded=true] .chevron { transform: rotate(180deg); }
.task-card ul { margin: 0 13px 11px; padding-top: 7px; border-top: 1px solid var(--border); }
.task-card li { display: flex; align-items: center; gap: 8px; font-size: 13px; color: var(--muted); padding: 4px 0; }
.result { border: 1px solid #dedffb; border-radius: 12px; background: #fafaff; margin-top: 14px; padding: 12px 15px; gap: 13px; max-width: 520px; }
.result:hover { background: #f5f5ff; border-color: #bfbcfa; }
.result-cta { color: var(--primary); display: inline-flex; align-items: center; white-space: nowrap; font-size: 13px; gap: 4px; }
.result-cta svg { width: 15px; }
.tools { gap: 13px; margin-top: 8px; }
.tools .text-btn { font-size: 12px; }
@media (max-width: 580px) {
  .avatar { width: 29px; height: 29px; border-radius: 9px; }
  .turn-row { gap: 10px; }
  .text { font-size: 14px; }
  .result { gap: 9px; padding: 11px; }
  .result .icon-block { display: none; }
  .result-cta { font-size: 12px; }
}
</style>
