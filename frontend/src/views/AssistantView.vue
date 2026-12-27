<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ArrowDown, ArrowUp, BriefcaseBusiness, CirclePlus, FileText, History, MessagesSquare, Paperclip,
  PenLine, ScanText, Sparkles, Square, Trash2, WandSparkles, X } from '@lucide/vue'
import { useWorkspace } from '../stores/workspace'
import { useConversation } from '../composables/useConversation'
import { confirmAction, errorText, notify } from '../composables/feedback'
import { current, formatDate } from '../utils/format'
import ChatTurn from '../components/chat/ChatTurn.vue'
import SessionList from '../components/chat/SessionList.vue'
import ResumeSelect from '../components/resume/ResumeSelect.vue'
import UiButton from '../components/ui/UiButton.vue'
import UiDialog from '../components/ui/UiDialog.vue'
import UiSelect from '../components/ui/UiSelect.vue'
import UiMenu from '../components/ui/UiMenu.vue'
import EmptyState from '../components/ui/EmptyState.vue'

import { mockMode } from '../services/platform'
const router = useRouter()
const workspace = useWorkspace()
const { goal,jobId,chatId, chat, messages, text, attachment, runningTool, pending, send, retry, cancel } = useConversation()
const fileOpen = ref(false)
const listOpen = ref(false)
const renameOpen = ref(false)
const nextTitle = ref('')
const selected = ref('')
const versionId = ref('')
const selectedResume = computed(() => workspace.data.resumes.find(r => r.id === selected.value))
const input = ref<HTMLTextAreaElement>()
const scrollBox = ref<HTMLDivElement>()
const messageList = ref<HTMLDivElement>()
const pinnedBottom = ref(true)
const starters = [ScanText, PenLine, BriefcaseBusiness, WandSparkles]
const missing = computed(() => chatId.value && !chat.value)
const ready = computed(() => !!text.value.trim() && text.value.length <= 4000 && !missing.value)
function bottom() {
  const el = scrollBox.value
  if (el) el.scrollTop = el.scrollHeight
  pinnedBottom.value = true
}
function onScroll() {
  const el = scrollBox.value
  if (el) pinnedBottom.value = el.scrollHeight - el.clientHeight - el.scrollTop < 85
}
// 结果卡、长文本换行以及屏幕旋转都可能改变消息高度。
const sizes = new ResizeObserver(() => {
  if (pinnedBottom.value) bottom()
})
watch([scrollBox, messageList], ([box, list]) => {
  sizes.disconnect()
  if (box) sizes.observe(box)
  if (list) sizes.observe(list)
}, { flush: 'post' })
onBeforeUnmount(() => sizes.disconnect())
watch([chatId, () => messages.value.length], () => { nextTick(bottom) }, { immediate: true })
watch([() => messages.value.at(-1)?.text, () => messages.value.at(-1)?.result, runningTool, pending], () => {
  if (pinnedBottom.value) nextTick(bottom)
  if (!pending.value && !listOpen.value && !fileOpen.value) nextTick(() => input.value?.focus({ preventScroll: true }))
})
watch(text, () => {
  if (!input.value) return
  input.value.style.height = 'auto'
  input.value.style.height = Math.min(input.value.scrollHeight, 150) + 'px'
}, { flush: 'post' })
watch(selected, () => {
  versionId.value = selectedResume.value ? current(selectedResume.value).id : ''
}, { flush: 'sync' })

function openAttachment() {
  selected.value = attachment.value?.resumeId || workspace.primary?.id || ''
  versionId.value = attachment.value?.versionId || (selectedResume.value && current(selectedResume.value).id) || ''
  fileOpen.value = true
}
function attach() {
  const r = selectedResume.value
  const v = r?.versions.find(item => item.id === versionId.value)
  if (r && v) {
    attachment.value = { resumeId: r.id, title: r.title, versionId: v.id, versionNo: v.no }
    fileOpen.value = false
    requestAnimationFrame(() => input.value?.focus())
  }
}
async function select(id: string) {
  listOpen.value = false
  if (pending.value) return
  if (!id && !chatId.value && text.value.trim() &&
    !await confirmAction('新建对话？', '将清空当前未发送的内容。', '新建对话')) return
  if (!id && !chatId.value) { text.value = ''; attachment.value = undefined; jobId.value='';goal.value='' }
  await router.push({ path: '/assistant', query: id ? { chat: id } : {} })
  input.value?.focus()
}
function start(prompt: string) {
  text.value = prompt
  if (!attachment.value && workspace.data.resumes.length) openAttachment()
  else input.value?.focus()
}
function keydown(event: KeyboardEvent) {
  if (event.isComposing || event.shiftKey || event.key !== 'Enter' || event.keyCode === 229) return
  event.preventDefault()
  if (ready.value) void send()
}
async function rename() {
  if (!chat.value || !nextTitle.value.trim()) return
  try {
    await workspace.run({ type: 'renameChat', id: chat.value.id, title: nextTitle.value })
    renameOpen.value = false
    notify('会话已重命名')
  } catch (e) { notify(errorText(e), 'error') }
}
async function clearContext() {
  if (!chat.value || pending.value || !await confirmAction('清除本对话记忆？','助手将不再参考之前的对话、任务和所选材料。历史消息仍可查看，已保存的求职偏好不受影响。','清除记忆',true)) return
  try {
    await workspace.run({ type:'clearContext',id:chat.value.id })
    attachment.value=undefined
    jobId.value=''
    goal.value=''
    notify('已清除本对话记忆')
  } catch(e) { notify(errorText(e),'error') }
}
async function remove() {
  if (!chat.value || !await confirmAction('删除这段会话？', '会话中的所有消息将被移除，简历和分析记录会保留。', '删除会话', true)) return
  const id = chat.value.id
  if (await router.replace('/assistant')) return
  try {
    await workspace.run({ type: 'deleteChat', id })
    notify('会话已删除')
  } catch (e) { notify(errorText(e), 'error') }
}
</script>

<template>
  <div class="chat-layout card reveal">
    <aside><SessionList :active="chatId" :disabled="pending" @select="select" /></aside>
    <section class="conversation">
      <header class="inline">
        <button class="icon-btn collapsed" aria-label="会话列表" @click="listOpen = true"><History /></button>
        <h2 class="grow truncate">{{ chat?.title || (missing ? '找不到会话' : '新对话') }}</h2>
        <button class="icon-btn collapsed" aria-label="开始新对话" :disabled="pending" @click="select('')"><CirclePlus /></button>
        <span v-if="chat?.taskStatus==='WAITING_INPUT'" class="tag">等待补充</span>
        <span v-else-if="chat?.summarized" class="tag">已摘要</span>
        <UiMenu v-if="chat && !pending" label="会话操作" :width="155">
          <button class="menu-row" @click="nextTitle = chat.title; renameOpen = true"><PenLine />重命名</button>
          <button v-if="!mockMode" class="menu-row" @click="clearContext"><History />清除本对话记忆</button>
          <button class="menu-row danger" @click="remove"><Trash2 />删除会话</button>
        </UiMenu>
      </header>
      <div ref="scrollBox" class="scroll-box" @scroll.passive="onScroll">
        <EmptyState v-if="missing" title="找不到这段会话" text="这段会话可能已被删除，或当前账号没有查看权限。">
          <UiButton @click="select('')">新建对话</UiButton>
        </EmptyState>
        <div v-else-if="!messages.length" class="welcome">
          <div class="assistant-mark"><Sparkles /></div>
          <h2>你好，我是智历助手</h2>
          <p class="muted">聊聊求职中的难题，或添加简历获取具体建议。</p>
          <div class="prompts">
            <button v-for="(prompt,i) in workspace.data.starters" :key="prompt" class="inline" @click="start(prompt)">
              <component :is="starters[i] || MessagesSquare" />{{ prompt }}
            </button>
          </div>
        </div>
        <div v-else ref="messageList" class="messages" role="log" aria-label="对话内容" aria-live="polite" :aria-busy="pending">
          <ChatTurn v-for="(message,i) in messages" :key="message.id" :message="message"
            :running-tool="message.status === 'running' ? runningTool : undefined"
            :retry="i === messages.length - 1 && !pending && !text.trim()" @retry="retry" />
        </div>
      </div>
      <div v-if="!missing" class="composer-area">
        <button v-if="!pinnedBottom" class="icon-btn scroll-down" aria-label="回到最新消息" @click="bottom"><ArrowDown /></button>
        <div v-if="!mockMode" class="agent-options">
          <select v-model="goal" :disabled="pending" class="control" aria-label="处理模式">
            <option value="">模型自动规划</option>
            <optgroup label="本地工具 · 无需密钥">
              <option value="parse">解析简历</option><option value="skills">提取技能</option>
              <option value="diagnose">诊断简历</option><option value="search">搜索岗位</option>
              <option value="recommend">推荐岗位</option><option value="match">岗位匹配</option>
              <option value="gap">技能差距</option><option value="knowledge">知识检索</option>
              <option value="polish">岗位润色</option><option value="compare">对比上一版本</option>
              <option value="export">导出 PDF</option>
            </optgroup>
          </select>
          <select v-model="jobId" :disabled="pending" class="control" aria-label="目标岗位">
            <option value="">选择目标岗位（可选）</option>
            <option v-for="j in workspace.data.jobs" :key="j.id" :value="j.id">{{ j.title }} · {{ j.city || j.company }}</option>
          </select>
        </div>
        <div class="composer">
          <div v-if="attachment" class="attachment inline">
            <button class="inline" :disabled="pending" aria-label="更换简历附件" @click="openAttachment">
              <FileText /><span class="truncate">{{ attachment.title }}</span> V{{ attachment.versionNo }}
            </button>
            <button class="icon-btn" aria-label="移除简历附件" :disabled="pending" @click="attachment = undefined"><X /></button>
          </div>
          <textarea ref="input" v-model="text" rows="2" maxlength="4000" :disabled="pending" aria-label="输入消息"
            :placeholder="['search','recommend'].includes(goal) ? '输入检索词，如 Java，或输入 * 查看全部' : pending ? '正在为你生成回答…' : '询问简历、岗位或面试相关的问题…'" @keydown="keydown"></textarea>
          <div class="spread controls">
            <button class="text-btn subtle" :disabled="pending" @click="openAttachment"><Paperclip />{{ attachment ? '更换简历' : '添加简历' }}</button>
            <div class="inline">
              <span v-if="text.length >= 3500" class="small muted">{{ text.length }} / 4000</span>
              <span v-else-if="!pending" class="desktop-only small muted">Enter 发送 · Shift + Enter 换行</span>
              <button v-if="pending" class="send stop" aria-label="停止生成" title="停止生成" @click="cancel"><Square /></button>
              <button v-else class="send" aria-label="发送消息" title="发送消息" :disabled="!ready" @click="send"><ArrowUp /></button>
            </div>
          </div>
        </div>
        <p v-if="!mockMode" class="disclaimer">{{ goal ? '本地工具模式 · 不调用外部模型，结果不会覆盖简历' : '自动规划需要配置模型并授权访问。无密钥可选择本地工具。' }}</p>
        <p v-else class="disclaimer">Mock 模拟回答与工具进度，未接入大模型。请勿输入真实隐私信息。</p>
      </div>
    </section>

    <UiDialog v-model="listOpen" title="会话列表">
      <SessionList :active="chatId" :disabled="pending" @select="select" />
    </UiDialog>
    <UiDialog v-model="fileOpen" title="添加简历附件">
      <div v-if="selectedResume" class="stack attach-form">
        <label class="field">我的简历<ResumeSelect v-model="selected" /></label>
        <label class="field">简历版本<UiSelect v-model="versionId" label="简历版本">
          <option v-for="v in selectedResume.versions" :key="v.id" :value="v.id">V{{ v.no }} · {{ v.source }} · {{ formatDate(v.createdAt) }}</option>
        </UiSelect></label>
        <p class="helper">仅使用选择的版本。附件会保留在本会话后续的输入框中，可随时移除或更换。</p>
      </div>
      <EmptyState v-else title="还没有可用的简历" text="创建简历后即可选择附件。也可以直接向助手提问。">
        <RouterLink class="btn btn-primary" to="/resumes" @click="fileOpen = false">前往我的简历</RouterLink>
      </EmptyState>
      <template v-if="selectedResume" #footer>
        <UiButton @click="fileOpen = false">取消</UiButton>
        <UiButton variant="primary" @click="attach">添加附件</UiButton>
      </template>
    </UiDialog>
    <UiDialog v-model="renameOpen" title="重命名会话">
      <form @submit.prevent="rename">
        <label class="field">会话名称<input v-model="nextTitle" maxlength="64" data-autofocus class="control" /></label>
      </form>
      <template #footer><UiButton @click="renameOpen = false">取消</UiButton>
        <UiButton variant="primary" :disabled="!nextTitle.trim()" @click="rename">保存名称</UiButton></template>
    </UiDialog>
  </div>
</template>

<style scoped>
.agent-options {display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.5fr);gap:8px;margin-bottom:8px}
.agent-options select {min-width:0;height:34px;font-size:13px}
:deep(.task-card) {overflow-wrap:anywhere}
.chat-layout { display: grid; grid-template-columns: clamp(216px,18vw,274px) minmax(0,1fr); height: calc(100dvh - var(--header) - 40px); min-height: 410px; overflow: hidden; }
aside { min-height: 0; background: #fafbfe; padding: 18px 14px; border-right: 1px solid var(--border); }
.conversation { display: flex; flex-direction: column; min-height: 0; }
header { padding: 11px 23px; min-height: 59px; border-bottom: 1px solid var(--line); }
header h2 { font-size: 15px; font-weight: 610; }
.collapsed { display: none; }
.scroll-box { flex: 1; display: flex; flex-direction: column; overflow-y: auto; overscroll-behavior: contain; padding-inline: 26px; }
.welcome { margin: auto; text-align: center; width: min(575px,100%); padding: 34px 0; }
.assistant-mark { width: 55px; height: 55px; margin: 0 auto 21px; display: grid; place-items: center; color: #fff; background: linear-gradient(135deg, var(--primary), var(--accent)); border-radius: 17px; box-shadow: 0 6px 14px #4f46e52b; transform: rotate(-5deg); }
.assistant-mark svg { width: 29px; height: 29px; transform: rotate(5deg); }
.welcome h2 { font-size: clamp(22px,2.1vw,29px); letter-spacing: -.6px; font-weight: 670; }
.welcome p { margin-top: 8px; }
.prompts { display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); gap: 12px; margin-top: 33px; }
.prompts button { border: 1px solid var(--border); padding: 16px; border-radius: 12px; color: #34445a; text-align: left; gap: 12px; }
.prompts button:hover { border-color: #b6b8fa; background: #f9f9ff; transform: translateY(-2px); }
.prompts svg { color: var(--primary); }
.prompts button:nth-child(2) svg { color: #2473db; }
.prompts button:nth-child(3) svg { color: var(--success); }
.prompts button:nth-child(4) svg { color: var(--accent); }
.messages { display: flex; flex-direction: column; gap: 28px; width: min(760px,100%); margin-inline: auto; padding: 30px 0; }
.composer-area { position: relative; flex-shrink: 0; width: min(812px,100%); padding: 10px 26px 14px; margin: 0 auto; }
.composer { padding: 14px 16px 11px; border: 1px solid #dce1ef; border-radius: 16px; background: white; box-shadow: 0 4px 17px #2c37570a; transition: box-shadow .2s, border-color .2s; }
.composer:focus-within { border-color: #a5a6fd; box-shadow: 0 0 0 3px #4f46e50d; }
.composer textarea { display: block; width: 100%; padding: 0; border: 0; resize: none; min-height: 54px; max-height: 150px; font-size: 15px; line-height: 1.7; }
.composer textarea:focus-visible { outline: 0; }
.attachment { margin-bottom: 10px; font-size: 13px; color: var(--primary); width: fit-content; max-width: 100%; background: var(--tint); border-radius: 8px; gap: 5px; }
.attachment button:first-child { padding: 6px 0 6px 10px; min-width: 0; white-space: nowrap; gap: 6px; }
.attachment svg { width: 15px; height: 15px; }
.attachment .icon-btn { width: 28px; height: 28px; }
.controls { margin-top: 6px; }
.send, .scroll-down { display: grid; place-items: center; color: white; border-radius: 50%; width: 34px; height: 34px; background: var(--primary); }
.send:not(:disabled):hover { background: var(--primary-hover); }
.send:disabled { background: #aaaeee; opacity: .8; }
.send svg { width: 20px; height: 20px; stroke-width: 2.2; }
.stop svg { fill: white; width: 13px; height: 13px; }
.scroll-down { position: absolute; top: -36px; left: calc(50% - 17px); background: #fff; color: var(--primary); box-shadow: var(--shadow-float); }
.disclaimer { font-size: 12px; text-align: center; color: var(--muted); margin-top: 11px; }
.attach-form :deep(.select-box) { max-width: 100%; }
@media (max-width: 860px) {
  .chat-layout { grid-template-columns: minmax(0,1fr); }
  aside { display: none; }
  .collapsed { display: inline-flex; }
}
@media (max-width: 720px) {
  .chat-layout { border: 0; border-radius: 0; height: calc(100dvh - var(--header)); }
  header { min-height: 47px; padding: 6px 12px; gap: 7px; }
  header h2 { font-size: 14px; }
  .scroll-box { padding: 0 17px; }
  .messages { padding: 20px 0; gap: 23px; }
  .composer-area { padding: 7px 14px max(10px,env(safe-area-inset-bottom)); }
  .composer { padding: 11px 13px; }
  .composer textarea { min-height: 44px; font-size: 16px; }
  .disclaimer { font-size: 11px; margin-top: 8px; }
  .welcome { padding: 24px 0; }
  .welcome p { font-size: 13px; }
  .prompts { margin-top: 23px; }
}
@media (max-width: 510px) {
  .prompts { grid-template-columns: minmax(0,1fr); gap: 9px; }
  .prompts button { padding: 11px 15px; }
}
</style>
