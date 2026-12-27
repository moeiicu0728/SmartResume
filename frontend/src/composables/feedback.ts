import { reactive, ref } from 'vue'

type Notice = { key: number; type: 'success' | 'error' | 'info'; text: string }
export const notices = ref<Notice[]>([])
let nextId = 0

export function notify(text: string, type: Notice['type'] = 'success') {
  const item = { key: ++nextId, type, text }
  // 同一时刻只保留最近的操作结果，连续点击时不遮住页面内容。
  notices.value = [item]
  window.setTimeout(() => { notices.value = notices.value.filter(n => n.key !== item.key) }, type === 'error' ? 4600 : 2400)
}

export function errorText(e: unknown) {
  return e instanceof Error ? e.message : '操作未完成，请重试'
}

export const ask = reactive({ open: false, title: '', text: '', action: '', danger: false })
let resolve: ((v: boolean) => void) | undefined
export function confirmAction(title: string, text: string, action = '确认', danger = false) {
  resolve?.(false)
  Object.assign(ask, { title, text, action, danger, open: true })
  return new Promise<boolean>(done => { resolve = done })
}
export function answer(accepted: boolean) {
  ask.open = false
  resolve?.(accepted)
  resolve = undefined
}
