import { api } from './business'

export const providers = [
  { id: 'DEEPSEEK', name: 'DeepSeek', host: 'api.deepseek.com' },
  { id: 'OPENAI', name: 'OpenAI', host: 'api.openai.com' },
  { id: 'QWEN', name: '通义千问', host: 'dashscope.aliyuncs.com' },
  { id: 'SILICONFLOW', name: '硅基流动', host: 'api.siliconflow.cn' },
] as const
type Provider = typeof providers[number]['id']
export type ChatSettings = {
  configured: boolean
  authorized: boolean
  enabled: boolean
  provider?: Provider
  model?: string
}
export type ChatForm = { provider: Provider; model: string; apiKey: string; authorized: boolean }

const path = '/me/chat-model'
export const chatModel = {
  read: () => api<ChatSettings>(path),
  save: (form: ChatForm) => api<ChatSettings>(path, 'PUT', form),
  test: (form: ChatForm) => api<{connected: boolean}>(path + '/test', 'POST', form),
  remove: () => api<ChatSettings>(path, 'DELETE'),
}
