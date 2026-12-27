import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { parseReport, checkLive, checkReady } from '../services/health'
import { useStatusStore } from './status'

vi.mock('../services/health', async importOriginal => ({
  ...await importOriginal<typeof import('../services/health')>(),
  checkLive: vi.fn(),
  checkReady: vi.fn(),
}))

const up = { up: true, durationMs: 1 }
const down = { up: false, durationMs: 2000 }
const body = { traceId: 'test', code: 'OK', data: { status: 'UP', database: up, ai: up } }

describe('服务状态', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.resetAllMocks()
  })

  it('正常和降级响应均能解析', () => {
    expect(parseReport(body, 200).ai.up).toBe(true)
    expect(parseReport({ ...body, code: 'DEPENDENCY_UNAVAILABLE',
      data: { status: 'DOWN', database: up, ai: down } }, 503).ai.up).toBe(false)
  })

  it('拒绝代理错误页和矛盾状态', () => {
    expect(() => parseReport('<html>', 503)).toThrow()
    expect(() => parseReport(body, 503)).toThrow()
    expect(() => parseReport({ ...body, data: { ...body.data, ai: { ...up, durationMs: -1 } } }, 200)).toThrow()
  })

  it('重复检测合并，失败不沿用上次成功值', async () => {
    const store = useStatusStore()
    vi.mocked(checkLive).mockResolvedValue(up)
    vi.mocked(checkReady).mockResolvedValueOnce(parseReport(body, 200))
    await Promise.all([store.refresh(), store.refresh()])
    expect(checkReady).toHaveBeenCalledTimes(1)
    expect(store.count).toBe(3)
    vi.mocked(checkReady).mockRejectedValueOnce(new Error())
    await store.refresh()
    expect(store.count).toBe(1)
    expect(store.database).toBeUndefined()
    expect(store.traceId).toBe('')
    expect(store.loading).toBe(false)
  })

  it('网络中断后重试恢复', async () => {
    const store = useStatusStore()
    vi.mocked(checkLive).mockRejectedValueOnce(new Error()).mockResolvedValueOnce(up)
    vi.mocked(checkReady).mockRejectedValueOnce(new Error()).mockResolvedValueOnce(parseReport(body, 200))
    await store.refresh()
    expect(store.count).toBe(0)
    await store.refresh()
    expect(store.count).toBe(3)
  })
})
