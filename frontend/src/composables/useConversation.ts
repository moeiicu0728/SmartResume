import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { onBeforeRouteLeave, onBeforeRouteUpdate, useRoute, useRouter } from 'vue-router'
import { mockMode } from '../services/platform'
import { useWorkspace } from '../stores/workspace'
import type { Attachment, ChatMessage } from '../types/platform'
import { current, queryString } from '../utils/format'
import { confirmAction, errorText, notify } from './feedback'

export function useConversation() {
  const workspace = useWorkspace()
  const route = useRoute()
  const router = useRouter()
  const chatId = computed(() => queryString(route.query.chat))
  const chat = computed(() => workspace.data.conversations.find(c => c.id === chatId.value))
  const text = ref('')
  const goal = ref('')
  const jobId = ref('')
  const attachment = ref<Attachment>()
  const draft = ref<ChatMessage[]>([])
  const messages = computed(() => [...(chat.value?.messages || []), ...draft.value])
  const runningTool = ref('')
  const pending = ref(false)
  const creating = ref(false)
  let controller: AbortController | undefined
  let finished: Promise<void> | undefined

  function syncAttachment() {
    const resume = workspace.data.resumes.find(r => r.id === queryString(route.query.resume))
    const last = chat.value?.messages.filter(m => m.role === 'user').at(-1)?.attachment
    const saved = workspace.data.resumes.find(r=>r.id===chat.value?.resumeId)
    const version = saved?.versions.find(v=>v.id===chat.value?.versionId)
    const previous = saved && version ? { resumeId:saved.id,versionId:version.id,title:saved.title,versionNo:version.no } : mockMode ? last : undefined
    jobId.value=workspace.data.jobs.find(j=>j.id===chat.value?.jobId)?.id || ''
    goal.value=''
    if (resume) {
      const version = current(resume)
      attachment.value = { resumeId: resume.id, title: resume.title, versionId: version.id, versionNo: version.no }
    } else {
      attachment.value = previous && workspace.data.resumes.some(r =>
        r.id === previous.resumeId && r.versions.some(v => v.id === previous.versionId)) ? previous : undefined
    }
  }
  watch(() => route.fullPath, () => {
    if (route.path === '/assistant' && !creating.value) {
      text.value = ''
      syncAttachment()
      if (route.query.goal === 'polish' && attachment.value && workspace.data.jobs.some(j=>j.id===route.query.job)) {
        jobId.value=queryString(route.query.job)
        goal.value='polish'
        text.value='请根据目标岗位润色这版简历，保留原始事实。'
      }
    }
  }, { immediate: true })

  async function submit(value: string, file?: Attachment) {
    if (pending.value || !value.trim() || value.length > 4000) return
    const confirmedExport = goal.value === 'export'
    if (confirmedExport && (!file || !await confirmAction('确认导出 PDF？',file.title+' · V'+file.versionNo+'，仅导出已保存的版本，附件有效期为 24 小时。','确认导出'))) {
      if (!file) notify('请先添加简历附件','info')
      return
    }
    pending.value = true
    const ctrl = new AbortController()
    controller = ctrl
    const incoming: ChatMessage = { id: crypto.randomUUID(), role: 'user', createdAt: new Date().toISOString(),
      text: value.trim(), attachment: file, goal:goal.value, jobId:jobId.value, confirmedExport }
    try {
      let id = chat.value?.id
      if (!id) {
        creating.value = true
        id = await workspace.run({ type: 'newChat' })
        if (!id) throw new Error('未能创建会话')
        await router.replace({ path: '/assistant', query: { chat: id } })
        creating.value = false
      }
      text.value = ''
      draft.value = [incoming, { id: crypto.randomUUID(), role: 'assistant', createdAt: new Date().toISOString(),
        text: '', status: 'running', steps: [] }]
      const reply = draft.value[1]!
      try {
        for await (const event of workspace.stream(id, incoming, ctrl.signal)) {
          if (event.type === 'tool_started') runningTool.value = event.label
          if (event.type === 'tool_finished') {
            reply.steps!.push(event.label)
            runningTool.value = ''
          }
          if (event.type === 'delta') reply.text += event.text
          if (event.type === 'completed') {
            reply.summarized = event.summarized
            reply.step = event.step
            reply.result = event.result
            reply.exportId = event.exportId
            reply.status = event.waiting ? 'waiting' : 'complete'
          }
        }
        if (reply.status === 'running') throw new Error('回答未完整返回，请重试')
      } catch (e) {
        reply.status = ctrl.signal.aborted ? 'cancelled' : 'error'
        if (!ctrl.signal.aborted) reply.text = errorText(e)
      }
      // 在同一会话内成对保存提问和回答，停止时只保留已收到的内容。
      await workspace.run({ type: 'append', id, messages: draft.value })
    } catch (e) {
      text.value = incoming.text
      notify(errorText(e), 'error')
    } finally {
      draft.value = []
      runningTool.value = ''
      pending.value = false
      creating.value = false
      controller = undefined
    }
  }
  function send() {
    if (!pending.value) finished = submit(text.value, attachment.value)
    return finished
  }
  function retry() {
    const previous = messages.value.filter(m => m.role === 'user').at(-1)
    if (pending.value || !previous || text.value.trim()) return
    finished = submit(previous.text, attachment.value)
    return finished
  }
  function cancel() { controller?.abort() }
  async function allowChange() {
    if (pending.value) {
      if (!await confirmAction('先停止生成？', '离开会话将停止当前回答，已生成的部分会保留。', '停止并离开')) return false
      cancel()
      await finished
    }
    if (text.value.trim()) {
      return confirmAction('放弃未发送的消息？', '切换页面后会清空当前输入。', '放弃草稿', true)
    }
    return true
  }
  onBeforeRouteLeave(allowChange)
  onBeforeRouteUpdate(to => {
    if (creating.value && to.query.chat === workspace.data.conversations[0]?.id) return true
    return allowChange()
  })
  onBeforeUnmount(cancel)
  return { goal, jobId, chatId, chat, messages, text, attachment, runningTool, pending, send, retry, cancel }
}
