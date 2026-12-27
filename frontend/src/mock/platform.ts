import type { AuthRequest, Command, Job, PlatformService, Resume, ResumeContent, ResumeVersion, Workspace } from '../types/platform'
import { blankContent, checkContent, clone, current, findVersion, hasEvidence, reportPath, styleOptions } from '../utils/format'
import { applyChanges, diagnose, jobFromText, makeMatch, match, polish } from './evaluation'
import { emptyWorkspace, exampleWorkspace } from './fixtures'
import { delay, generateEvents } from './chat'
import demoAvatar from './avatar.webp'

interface TabStore {
  current: string | null
  accounts: Record<string, { verifier: string; data: Workspace }>
}
const storageKey = 'smart-resume:mock-v1'

function initial(): TabStore {
  return { current: 'demo', accounts: { demo: { verifier: '', data: exampleWorkspace() } } }
}

// 演示账号只在当前标签页中存在，不保存密码原文。正式身份校验由 Java 负责。
async function verifier(password: string, salt: string) {
  const enc = new TextEncoder()
  const material = await crypto.subtle.importKey('raw', enc.encode(password), 'PBKDF2', false, ['deriveBits'])
  const bits = await crypto.subtle.deriveBits({
    name: 'PBKDF2', salt: enc.encode(salt), iterations: 120_000, hash: 'SHA-256',
  }, material, 256)
  return Array.from(new Uint8Array(bits), n => n.toString(16).padStart(2, '0')).join('')
}

function requiredText(input: string, label: string, max = 128) {
  if (!input.trim() || input.trim().length > max) throw new Error(label + '需填写 1–' + max + ' 个字符')
  return input.trim()
}
function must<T>(item: T | undefined, label: string): T {
  if (!item) throw new Error(label + '不存在或已被移除')
  return item
}
function assertCurrent(resume: Resume, id: string) {
  if (current(resume).id !== id) throw new Error('简历已有新版本，请返回最新版本重新操作')
}
function pushVersion(resume: Resume, content: ResumeContent, source: ResumeVersion['source']) {
  resume.updatedAt = new Date().toISOString()
  resume.versions.unshift({
    id: crypto.randomUUID(), createdAt: resume.updatedAt, no: resume.versions.length + 1,
    templateId: resume.templateId, content: clone(content), source,
  })
}
function assertFile(file: File) {
  if (!/\.(pdf|docx)$/i.test(file.name)) throw new Error('请选择 PDF 或 DOCX 文件')
  if (!file.size || file.size > 10 * 1024 * 1024) throw new Error('文件不能为空或超过 10 MB')
}

function dispatch(data: Workspace, command: Command): string | undefined {
  const resumeById = (id: string) => must(data.resumes.find(r => r.id === id), '简历')
  const jobById = (id: string) => must(data.jobs.find(j => j.id === id), '岗位')
  const requireTemplate = (id: string) => must(data.templates.find(t => t.id === id), '模板').id
  const chatById = (id: string) => must(data.conversations.find(t => t.id === id), '会话')
  const date = new Date().toISOString()
  switch (command.type) {
    case 'read':
      data.notifications.forEach(n => { if (!command.id || n.id === command.id) n.read = true })
      return
    case 'account':
      if (command.preferences.externalAiEnabled || !styleOptions.includes(command.preferences.writingStyle)) {
        throw new Error('当前模式不支持此配置')
      }
      for (const items of [command.preferences.cities, command.preferences.roles]) {
        if (items.length > 8 || items.some(value => !value.trim() || value.length > 32)) throw new Error('求职偏好格式有误')
      }
      data.user.displayName = requiredText(command.displayName, '昵称', 64)
      data.preferences = clone(command.preferences)
      return
    case 'create':
    case 'duplicate': {
      const source = command.type === 'duplicate' ? resumeById(command.resumeId) : null
      if (command.type === 'create' && command.file) assertFile(command.file)
      const resume: Resume = {
        id: crypto.randomUUID(),
        title: command.type === 'duplicate' ? source!.title.slice(0, 120) + ' · 副本' : requiredText(command.title, '简历名称'),
        templateId: command.type === 'duplicate' ? source!.templateId : requireTemplate(command.templateId),
        updatedAt: date, versions: [],
      }
      const content = source ? clone(current(source).content) : blankContent()
      pushVersion(resume, content, command.type === 'duplicate' ? '复制' : command.file ? '导入草稿' : '新建')
      data.resumes.unshift(resume)
      if (!data.primaryId) data.primaryId = resume.id
      return resume.id
    }
    case 'rename': {
      const resume = resumeById(command.resumeId)
      resume.title = requiredText(command.title, '简历名称')
      resume.updatedAt = date
      return resume.id
    }
    case 'primary':
      data.primaryId = resumeById(command.resumeId).id
      return data.primaryId
    case 'archive':
      resumeById(command.resumeId)
      data.resumes = data.resumes.filter(r => r.id !== command.resumeId)
      if (data.primaryId === command.resumeId) data.primaryId = data.resumes[0]?.id ?? ''
      data.notifications = data.notifications.filter(n => !n.to.startsWith('/resumes/' + command.resumeId + '/'))
      // 报告仍保留创建时的快照，原简历移除后禁用针对该版本的修改入口。
      return
    case 'save': {
      const resume = resumeById(command.resumeId)
      assertCurrent(resume, command.versionId)
      const error = checkContent(command.content)
      if (error) throw new Error(error)
      resume.title = requiredText(command.title, '简历名称')
      resume.templateId = requireTemplate(command.templateId)
      pushVersion(resume, command.content, '编辑')
      return resume.id
    }
    case 'restore': {
      const resume = resumeById(command.resumeId)
      assertCurrent(resume, command.versionId)
      const version = must(findVersion(resume, command.selectedId), '历史版本')
      resume.templateId = requireTemplate(version.templateId)
      pushVersion(resume, version.content, '恢复')
      return resume.id
    }
    case 'diagnose':
    case 'match':
    case 'polish': {
      const resume = resumeById(command.resumeId)
      const version = must(findVersion(resume, command.versionId), '简历版本')
      if (!hasEvidence(version.content)) throw new Error('请先填写简历内容')
      const report = command.type === 'diagnose' ? diagnose(resume, version) :
        command.type === 'match' ? makeMatch(resume, version, jobById(command.jobId)) :
          polish(resume, version, command.style, command.scope, command.jobId ? jobById(command.jobId) : undefined)
      data.reports.unshift(report)
      data.notifications.unshift({
        id: crypto.randomUUID(), title: { MATCH: '岗位匹配报告已生成', DIAGNOSIS: '简历诊断已完成', POLISH: '润色建议已生成' }[report.type],
        text: resume.title, createdAt: report.createdAt, read: false, to: reportPath(report),
      })
      return report.id
    }
    case 'apply': {
      const report = data.reports.find(r => r.id === command.reportId)
      if (report?.type !== 'POLISH') throw new Error('没有找到这份润色建议')
      const resume = resumeById(report.resumeId)
      assertCurrent(resume, report.versionId)
      const content = applyChanges(current(resume).content, report.changes, command.accepted)
      pushVersion(resume, content, '润色')
      return resume.id
    }
    case 'newJob': {
      const job: Job = jobFromText(command.title, command.description, command.company)
      data.jobs.unshift(job)
      return job.id
    }
    case 'favorite':
      jobById(command.jobId)
      data.favorites = data.favorites.includes(command.jobId) ?
        data.favorites.filter(id => id !== command.jobId) : [...data.favorites, command.jobId]
      return
    case 'deleteReport': {
      const report = must(data.reports.find(r => r.id === command.id), '分析记录')
      data.notifications = data.notifications.filter(n => n.to !== reportPath(report))
      data.reports = data.reports.filter(r => r.id !== command.id)
      return
    }
    case 'newChat': {
      const id = crypto.randomUUID()
      data.conversations.unshift({ id, title: '新对话', messages: [], updatedAt: date })
      return id
    }
    case 'clearContext':
    case 'forgetMemory': throw new Error('请在真实服务模式中管理记忆')
    case 'deleteChat':
      chatById(command.id)
      data.conversations = data.conversations.filter(c => c.id !== command.id)
      return
    case 'renameChat':
      chatById(command.id).title = requiredText(command.title, '会话标题', 64)
      return
    case 'append': {
      const chat = chatById(command.id)
      if (!chat.messages.length && command.messages[0]) chat.title = command.messages[0].text.slice(0, 26)
      chat.messages.push(...clone(command.messages))
      chat.updatedAt = date
      data.conversations.sort((a, b) => b.updatedAt.localeCompare(a.updatedAt))
      return chat.id
    }
  }
}

export function createMockService(storage: Pick<Storage, 'getItem' | 'setItem'>, speed = 1): PlatformService {
  function read(): TabStore {
    const raw = storage.getItem(storageKey)
    if (raw) {
      const state = JSON.parse(raw) as TabStore
      if (state.accounts.demo) {
        state.accounts.demo.data.user.avatar = demoAvatar
        // 同一开发标签页可能保留旧格式的演示数据，缺失的模板回退到简历当前选择。
        for (const account of Object.values(state.accounts)) {
          for (const r of account.data.resumes) for (const v of r.versions) v.templateId ??= r.templateId
        }
        return state
      }
    }
    const state = initial()
    save(state)
    return state
  }
  function save(state: TabStore) {
    try {
      storage.setItem(storageKey, JSON.stringify(state))
    } catch {
      throw new Error('浏览器存储已满或不可用，请清理演示记录后重试')
    }
  }
  function active(state: TabStore) {
    if (!state.current || !state.accounts[state.current]) throw new Error('请先登录')
    return state.accounts[state.current]!.data
  }
  return {
    session() {
      const state = read()
      return state.current ? active(state) : null
    },
    async signIn(auth: AuthRequest) {
      const state = read()
      if (auth.type === 'demo') {
        state.current = 'demo'
      } else {
        const email = auth.email.trim().toLowerCase()
        if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email) || email.length > 254) throw new Error('请输入有效的邮箱')
        const len = new TextEncoder().encode(auth.password).length
        if (len < 8 || len > 72) throw new Error('密码长度需为 8–72 字节')
        const account = Object.values(state.accounts).find(a => a.data.user.email === email)
        if (auth.type === 'register') {
          if (account) throw new Error('这个邮箱已经注册，请直接登录')
          const id = crypto.randomUUID()
          state.accounts[id] = {
            verifier: await verifier(auth.password, id),
            data: emptyWorkspace({ id, displayName: requiredText(auth.displayName, '昵称', 64), email, role: 'USER' }),
          }
          state.current = id
        } else {
          if (!account || !account.verifier || account.verifier !== await verifier(auth.password, account.data.user.id)) {
            throw new Error('邮箱或密码不正确，请重试。演示账号请使用快捷入口。')
          }
          state.current = account.data.user.id
        }
      }
      save(state)
      return active(state)
    },
    signOut() {
      const state = read()
      state.current = null
      save(state)
    },
    async execute(command) {
      const accountId = read().current
      if (['diagnose', 'polish', 'match'].includes(command.type)) await delay(640 * speed)
      const state = read()
      if (state.current !== accountId) throw new Error('账号已切换，请重新操作')
      const workspace = active(state)
      const id = dispatch(workspace, command)
      workspace.resumes.sort((a, b) => b.updatedAt.localeCompare(a.updatedAt))
      save(state)
      return { workspace, id }
    },
    recommendations(target) {
      const w = active(read())
      const resume = must(w.resumes.find(r => r.id === target.resumeId), '简历')
      const version = must(findVersion(resume, target.versionId), '简历版本')
      return hasEvidence(version.content) ? w.jobs.filter(j => !j.private).map(j => match(version, j))
        .sort((a, b) => b.score - a.score || a.job.id.localeCompare(b.job.id)) : []
    },
    stream(id, incoming, signal) {
      return generateEvents(active(read()), id, incoming, signal, speed)
    },
  }
}
