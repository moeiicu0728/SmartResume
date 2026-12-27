import type { PlatformService } from '../types/platform'

// 旧 UI 演示仅在显式 mock 构建中启用，正常开发不加载模拟业务。
export const mockMode = import.meta.env.MODE === 'mock'
export async function connect(): Promise<PlatformService | null> {
  if (import.meta.env.MODE === 'mock') {
    const { createMockService } = await import('../mock/platform')
    return createMockService(sessionStorage)
  }
  return (await import('./business')).business
}
