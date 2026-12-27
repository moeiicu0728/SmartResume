import { describe, it, expect } from 'vitest'
import { createMockService } from './platform'
import { chatPlan } from './chat'
import { match, jobFromText } from './evaluation'
import { current, reportPath, targetOf } from '../utils/format'
import type { ChatEvent, ChatMessage, PlatformService } from '../types/platform'

function setup() {
  let serialized = ''
  const storage = { getItem: () => serialized, setItem: (_: string, value: string) => { serialized = value } }
  const service = createMockService(storage, 0)
  const state = service.session()!
  const resume = state.resumes[0]!
  return { storage, service, state, resume, version: current(resume), target: targetOf(resume) }
}
const demo = { email: 'sample@example.test', password: 'test-only!' }
async function signup(service: PlatformService) {
  return service.signIn({ type: 'register', displayName: '测试用户', ...demo })
}

describe('Mock 数据边界', () => {
  it('新用户为空，无管理数据，退出后可在当前标签页重新登录', async () => {
    const { service, storage, target } = setup()
    const account = await signup(service)
    expect(account.admin).toBeUndefined()
    expect(account.resumes).toHaveLength(0)
    expect(storage.getItem()).not.toContain(demo.password)
    await expect(service.execute({ type: 'diagnose', ...target })).rejects.toThrow(/不存在/)
    await expect(signup(service)).rejects.toThrow(/已经注册/)
    service.signOut()
    expect(service.session()).toBeNull()
    await expect(service.signIn({ type: 'login', ...demo, password: 'not-valid' })).rejects.toThrow(/不正确/)
    expect((await service.signIn({ type: 'login', ...demo })).user.id).toBe(account.user.id)
  })

  it('不接受非法档案和密码', async () => {
    const { service } = setup()
    await expect(service.execute({ type: 'create', title: ' ', templateId: 'classic' })).rejects.toThrow(/简历名称/)
    await expect(service.signIn({ type: 'login', ...demo, password: 'abc' })).rejects.toThrow(/长度/)
    await expect(service.signIn({ type: 'login', ...demo, email: 'wrong' })).rejects.toThrow(/邮箱/)
  })

  it('同账号持久化版本，防止冲突，恢复追加而不覆盖', async () => {
    const { service, storage, resume, target, version } = setup()
    const save = { type: 'save' as const, ...target, title: '测试改名', content: version.content, templateId: resume.templateId }
    const { workspace } = await service.execute(save)
    expect(current(workspace.resumes[0]!).no).toBe(version.no + 1)
    await expect(service.execute(save)).rejects.toThrow(/新版本/)
    const next = createMockService(storage, 0)
    expect(next.session()!.resumes[0]!.title).toBe('测试改名')
    const restored = await next.execute({ type: 'restore', ...targetOf(workspace.resumes[0]!), selectedId: version.id })
    expect(current(restored.workspace.resumes[0]!).no).toBe(version.no + 2)
  })

  it('归档默认简历时替换默认项，保留历史快照', async () => {
    const { service, state, resume } = setup()
    const { workspace } = await service.execute({ type: 'archive', resumeId: resume.id })
    expect(workspace.primaryId).not.toBe(resume.id)
    expect(workspace.reports).toEqual(state.reports)
  })

  it('新版本绑定模板，恢复同时还原内容与版式', async () => {
    const { service, target, version } = setup()
    const { workspace } = await service.execute({ type: 'save', ...target, templateId: 'modern',
      title: '模板测试', content: { ...version.content, skills: ['SQL'] } })
    const saved = workspace.resumes[0]!
    expect(current(saved).templateId).toBe('modern')
    expect(saved.versions[1]!.templateId).toBe('classic')
    const updated = await service.execute({ type: 'restore', ...targetOf(saved), selectedId: version.id })
    const restored = updated.workspace.resumes[0]!
    expect(restored.templateId).toBe('classic')
    expect(current(restored).content).toEqual(version.content)
    expect(restored.versions[1]!.content.skills).toEqual(['SQL'])
  })
  it('文件仅作为草稿元数据，拒绝不支持的格式、空文件及超限文件', async () => {
    const { service } = setup()
    const create = (file: File) => service.execute({ type: 'create', file, templateId: 'classic', title: '导入检查' })
    await expect(create(new File(['x'], 'sample.png'))).rejects.toThrow('DOCX')
    await expect(create(new File([], 'sample.docx'))).rejects.toThrow('10 MB')
    await expect(create(new File([new ArrayBuffer(10 * 1024 * 1024 + 1)], 'sample.pdf'))).rejects.toThrow('10 MB')
    for (const ext of ['PDF','docx']) {
      const { workspace } = await create(new File(['不应持久化的测试正文'], 'demo.' + ext))
      expect(current(workspace.resumes[0]!).source).toBe('导入草稿')
      expect(JSON.stringify(workspace)).not.toContain('不应持久化的测试正文')
    }
  })
  it('切换账号后禁止读取旧简历、应用旧建议、查看历史会话或删除旧报告', async () => {
    const { service, state, target } = setup()
    const draft = state.reports.find(r => r.type === 'POLISH')!
    await signup(service)
    expect(() => service.recommendations(target)).toThrow('简历')
    await expect(service.execute({ type: 'apply', reportId: draft.id, accepted: ['summary'] })).rejects.toThrow()
    await expect(service.execute({ type: 'deleteReport', id: draft.id })).rejects.toThrow()
    await expect(service.execute({ type: 'renameChat', id: state.conversations[0]!.id, title: '新标题' })).rejects.toThrow()
    expect(service.session()?.admin).toBeUndefined()
    expect((await service.signIn({ type: 'demo' })).reports).toEqual(state.reports)
  })
  it('存储不足时提示失败，保留之前的快照', async () => {
    const { storage, state } = setup()
    const provider = createMockService({ getItem: storage.getItem, setItem: () => { throw new Error('QuotaExceeded') } }, 0)
    await expect(provider.execute({ type: 'newChat' })).rejects.toThrow('存储')
    expect(provider.session()?.conversations).toEqual(state.conversations)
  })
})

describe('演示报告与润色', () => {
  it('自定义岗位保留在当前账号，不出现在公开推荐中，删除报告同步移除通知', async () => {
    const { service, target } = setup()
    const newJob = await service.execute({ type: 'newJob', title: '私有岗位', company: '示例企业', description: '熟悉 SQL，要求本科' })
    expect(service.recommendations(target).some(r => r.job.id === newJob.id)).toBe(false)
    const { workspace } = await service.execute({ type: 'match', ...target, jobId: newJob.id! })
    const report = workspace.reports[0]!
    expect(workspace.notifications[0]!.to).toBe(reportPath(report))
    const cleared = await service.execute({ type: 'deleteReport', id: report.id })
    expect(cleared.workspace.notifications.some(n => n.to === reportPath(report))).toBe(false)
    await signup(service)
    expect(service.session()!.jobs.some(j => j.id === newJob.id)).toBe(false)
  })
  it('只采用确认过的改动且旧版不变，禁止重复应用', async () => {
    const { service, target, version } = setup()
    const generated = await service.execute({ type: 'polish', ...target, style: '专业简洁', scope: '全部内容' })
    const report = generated.workspace.reports[0]!
    if (report.type !== 'POLISH') throw new Error('结果类型不匹配')
    expect(new Set(report.changes.map(c => c.kind)).size).toBe(3)
    const apply = { type: 'apply' as const, reportId: report.id, accepted: ['summary'] }
    const { workspace } = await service.execute(apply)
    const versions = workspace.resumes[0]!.versions
    expect(versions[0]!.content.basics.summary).not.toEqual(version.content.basics.summary)
    expect(versions[0]!.content.projects).toEqual(version.content.projects)
    expect(versions[1]!.content).toEqual(version.content)
    await expect(service.execute(apply)).rejects.toThrow(/新版本/)
  })
  it('按简历和岗位计算展示，JD 不混淆 Java 与 JavaScript', async () => {
    const { service, target, version, state } = setup()
    const list = service.recommendations(target)
    expect(list[0]!.score).toBeGreaterThan(list.at(-1)!.score)
    const job = jobFromText('开发', '使用 JavaScript、Vue 3 和 TypeScript，要求本科。', '')
    expect(job.skills).toEqual(expect.arrayContaining(['JavaScript', 'Vue 3', 'TypeScript']))
    expect(job.skills).not.toContain('Java')
    const result = match(version, job)
    expect(result.dimensions[2]!.score).toBeNull()
    expect(result.score).toBeGreaterThan(0)
    const { workspace } = await service.execute({ type: 'match', ...target, jobId: state.jobs[0]!.id })
    expect(workspace.reports[0]!.type).toBe('MATCH')
  })
})

describe('对话模拟流', () => {
  const message: ChatMessage = { id: 'q', text: '帮我诊断简历', createdAt: new Date().toISOString(), role: 'user' }
  it('保留同一会话的追问上下文，移除附件后不再读取旧版本', async () => {
    const { state, version, target, resume } = setup()
    const attached = { ...message, attachment: { ...target, title: resume.title, versionNo: version.no } }
    state.conversations[0]!.messages.push(attached)
    const follow = chatPlan(state, '1', { ...attached, text: '继续详细展开' })
    expect(follow.text).toContain('4. 专业技能')
    const noFile = chatPlan(state, '1', { ...message, text: '继续详细展开' })
    expect(noFile.text).toContain('添加简历')
    expect(noFile.steps).toEqual([])
    expect(() => chatPlan(state, '1', { ...message, attachment: { ...attached.attachment, versionId: 'unknown' } })).toThrow('附件已失效')
  })
  it('偏好开关只调整助手排序，拒绝开启外部模型', async () => {
    const { service, state, version, target, resume } = setup()
    const prefs = { ...state.preferences, memoryEnabled: true, roles: [], cities: ['深圳'] }
    const request = { ...message, text: '推荐岗位', attachment: { ...target, title: resume.title, versionNo: version.no } }
    const before = service.recommendations(target)
    expect(chatPlan(state, '1', request).result?.subtitle).toContain('杭州')
    const { workspace } = await service.execute({ type: 'account', displayName: '测试', preferences: prefs })
    expect(chatPlan(workspace, '1', request).result?.subtitle).toContain('深圳')
    expect(service.recommendations(target)).toEqual(before)
    await expect(service.execute({ type: 'account', displayName: '测试',
      preferences: { ...prefs, externalAiEnabled: true } })).rejects.toThrow('配置')
  })
  it('支持澄清、附件、工具进度、增量数据与结束事件', async () => {
    const { service, state, target, resume, version } = setup()
    expect(chatPlan(state, '1', message).text).toContain('添加简历')
    const attached = { ...message, attachment: { ...target, title: resume.title, versionNo: version.no } }
    const events: ChatEvent[] = []
    for await (const event of service.stream('1', attached, new AbortController().signal)) events.push(event)
    expect(events[0]!.type).toBe('tool_started')
    expect(events.filter(e => e.type === 'delta').length).toBeGreaterThan(3)
    expect(events.at(-1)!.type).toBe('completed')
  })
  it('停止后不发完成事件，未知会话被拒绝', async () => {
    const { service, state } = setup()
    const ctrl = new AbortController()
    ctrl.abort()
    await expect(service.stream('1', message, ctrl.signal)[Symbol.asyncIterator]().next()).rejects.toThrow()
    expect(() => chatPlan(state, 'missing', message)).toThrow(/不存在/)
  })
})
