import axios from 'axios'

// 状态探测始终访问 Java 的真实同源接口，包括显式的演示模式。
const http = axios.create({ baseURL: '/api/v1', timeout: 10_000 })

export interface Probe {
  up: boolean
  durationMs: number
}

interface Report {
  traceId: string
  database: Probe
  ai: Probe
}

function isProbe(value: unknown): value is Probe {
  if (typeof value !== 'object' || value === null) return false
  const p = value as Partial<Probe>
  return typeof p.up === 'boolean' && typeof p.durationMs === 'number'
    && Number.isFinite(p.durationMs) && p.durationMs >= 0
}

// 503 在依赖故障时仍携带可用的分项结果。代理错误页不能视为业务响应。
export function parseReport(value: unknown, status: number): Report {
  const body = value as { code?: string; traceId?: string; data?: Record<string, unknown> } | null
  const data = body?.data
  if (typeof body?.traceId !== 'string' || !body.traceId || !isProbe(data?.database) || !isProbe(data?.ai)) {
    throw new Error('检测结果格式有误')
  }
  const ok = data.database.up && data.ai.up
  if (ok ? status !== 200 || body.code !== 'OK' || data.status !== 'UP'
    : status !== 503 || body.code !== 'DEPENDENCY_UNAVAILABLE' || data.status !== 'DOWN') {
    throw new Error('检测结果不一致')
  }
  return { database: data.database, ai: data.ai, traceId: body.traceId }
}

export async function checkReady() {
  const res = await http.get<unknown>('/health/ready', {
    validateStatus: status => status === 200 || status === 503,
  })
  return parseReport(res.data, res.status)
}

export async function checkLive(): Promise<Probe> {
  const start = performance.now()
  const res = await http.get('/health', { timeout: 4000 })
  const up = res.status === 200 && res.data?.code === 'OK' && res.data?.data?.status === 'UP'
  return { up, durationMs: Math.round(performance.now() - start) }
}
