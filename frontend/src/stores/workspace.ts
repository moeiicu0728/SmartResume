import { computed, shallowRef } from 'vue'
import { defineStore } from 'pinia'
import type { AuthRequest, ChatMessage, Command, PlatformService, Workspace } from '../types/platform'
import { connect } from '../services/platform'
import { targetOf } from '../utils/format'

export const useWorkspace = defineStore('workspace', () => {
  let service: PlatformService | null = null
  const state = shallowRef<Workspace | null>(null)
  const ready = computed(() => state.value !== null)
  // 工作区子路由只在 session 已加载时挂载，退出先卸载子路由。
  const data = computed(() => state.value!)
  const primary = computed(() => data.value.resumes.find(r => r.id === data.value.primaryId) || data.value.resumes[0])
  const unread = computed(() => data.value.notifications.filter(n => !n.read).length)
  const admin = computed(() => state.value?.user.role === 'ADMIN')
  async function init() {
    service = await connect()
    state.value = service?.session() ?? null
  }
  function provider() {
    if (!service) throw new Error('请重新登录')
    return service
  }
  async function signIn(auth: AuthRequest) {
    state.value = null
    state.value = await provider().signIn(auth)
  }
  async function signOut() {
    try { await provider().signOut() } finally { state.value = null }
  }
  async function run(command: Command) {
    const result = await provider().execute(command)
    state.value = result.workspace
    return result.id
  }
  async function refreshResume(id: string) {
    const api = provider()
    if (api.refreshResume) state.value = await api.refreshResume(id)
  }
  function recommendations(id: string) {
    const resume = data.value.resumes.find(r => r.id === id)
    return resume ? provider().recommendations(targetOf(resume)) : []
  }
  function stream(id: string, message: ChatMessage, signal: AbortSignal) {
    return provider().stream(id, message, signal)
  }
  function setExternalAccess(enabled: boolean) {
    if (!state.value) return
    state.value.preferences.externalAiEnabled = enabled
    state.value = { ...state.value }
  }
  return { setExternalAccess, ready, data, primary, unread, admin, init, signIn, signOut, run, refreshResume, recommendations, stream }
})
