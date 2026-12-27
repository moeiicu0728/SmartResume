import type { ChatEvent, ChatMessage, ResultLink, Workspace } from '../types/platform'
import { findVersion, hasEvidence, reportPath } from '../utils/format'
import { diagnose, match } from './evaluation'

export function delay(ms: number, signal?: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    const cancel = () => {
      clearTimeout(timer)
      reject(new DOMException('任务已取消', 'AbortError'))
    }
    const timer = setTimeout(() => {
      signal?.removeEventListener('abort', cancel)
      resolve()
    }, ms)
    if (signal?.aborted) cancel()
    else signal?.addEventListener('abort', cancel, { once: true })
  })
}

// 模拟 UI 事件协议，所有内容仅从当前会话和指定版本读取。
export function chatPlan(workspace: Workspace, id: string, incoming: ChatMessage) {
  const chat = workspace.conversations.find(c => c.id === id)
  if (!chat) throw new Error('会话不存在')
  const lastUser = chat.messages.filter(m => m.role === 'user').at(-1)
  const followUp = /继续|刚才|详细|具体|展开|这个|举例|再说|怎么改/.test(incoming.text)
  // 会话保留文本上下文，只有发送时明确可见的附件才可用于本轮。
  const attached = incoming.attachment
  const resume = attached && workspace.resumes.find(r => r.id === attached.resumeId)
  const version = resume && findVersion(resume, attached.versionId)
  const topic = incoming.text + (followUp ? ' ' + (lastUser?.text || '') : '')
  const steps: string[] = []
  let text = ''
  let result: ResultLink | undefined

  if (attached && (!resume || !version)) throw new Error('简历附件已失效，请重新选择')
  if (version) steps.push('读取已选简历 · V' + version.no)
  if ((/诊断|分析|匹配|润色|推荐|优化|简历/.test(topic) && !/怎么写|怎样写/.test(topic)) && (!resume || !version)) {
    text = '请先用输入框下方的「添加简历」选择要分析的版本，再告诉我你想诊断、润色还是匹配岗位。'
    result = { label: '管理简历', title: '准备一份简历', subtitle: '你也可以从空白简历开始', to: '/resumes' }
  } else if (resume && version && !hasEvidence(version.content)) {
    text = '这份简历还没有足够的经历或技能信息。先补充一段项目经历，描述你的具体工作和可核实的结果。'
    result = { label: '继续编辑', title: resume.title, subtitle: '补充教育、项目或技能', to: '/resumes/' + resume.id + '/edit' }
  } else if (resume && version && /诊断|分析|问题|检查|缺点/.test(topic) && !/岗位|匹配/.test(incoming.text)) {
    const check = diagnose(resume, version)
    steps.push('检查完整度与经历表达', '整理可执行的优化建议')
    text = '我查看了《' + resume.title + '》的 V' + version.no + ' 版本。'
    text += check.issues.length
      ? '有 ' + check.issues.length + ' 项建议，建议先从这些地方开始。\n\n' +
        check.issues.slice(0, followUp ? 4 : 2).map((issue, i) => (i + 1) + '. ' + issue.location + '  ' + issue.advice).join('\n\n')
      : '当前检查没有发现明显的结构问题。可以结合具体岗位进一步检查经历是否相关。'
    const existing = workspace.reports.find(r => r.type === 'DIAGNOSIS' && r.versionId === version.id)
    result = { label: '查看诊断', title: '简历诊断 · ' + check.score + ' 分',
      subtitle: check.issues.length + ' 项优化建议', to: existing ? reportPath(existing) : '/diagnosis?resume=' + resume.id + '&version=' + version.id }
  } else if (resume && version && /推荐|岗位|匹配|职位|工作机会/.test(topic) && !/润色|面试/.test(incoming.text)) {
    steps.push('提取简历技能', '检索岗位库', '对比岗位要求')
    const prefs = workspace.preferences
    function preferenceRank(job: Workspace['jobs'][number]) {
      if (!prefs.memoryEnabled) return 0
      return Number(prefs.cities.includes(job.city)) + Number(prefs.roles.some(role => job.title.includes(role)))
    }
    const hits = workspace.jobs.filter(j => !j.private).map(j => match(version, j))
      .sort((a, b) => preferenceRank(b.job) - preferenceRank(a.job) || b.score - a.score)
    const selected = hits[0]
    if (!selected) return { steps, text: '岗位库暂无公开岗位，可以在岗位匹配页粘贴自己的岗位描述。' }
    text = (prefs.memoryEnabled && (prefs.cities.length || prefs.roles.length) ?
      '结合已保存的求职偏好和这份简历，建议先关注以下岗位。' : '根据这份简历，我建议先关注以下岗位。') + '\n\n' + hits.slice(0, 3)
      .map((item, i) => (i + 1) + '. ' + item.job.company + ' · ' + item.job.title + '（' + item.job.city + '）').join('\n') +
      '\n\n' + selected.suggestions[0]
    result = { label: '分析匹配度', title: selected.job.title, subtitle: selected.job.company + ' · ' + selected.job.city,
      to: '/match?resume=' + resume.id + '&version=' + version.id + '&job=' + selected.job.id }
  } else if (resume && version && /润色|改写|优化|简介/.test(topic)) {
    steps.push('定位可优化段落', '核对原文信息')
    const intro = version.content.basics.summary
    text = (intro ? '你现在的简介是“' + intro + '”\n\n' : '') +
      '建议开头直接写求职方向，再用简历中的一项技术和一项经历说明能力。可以在润色页逐项核对、接受或拒绝改动。'
    result = { label: '进入润色', title: resume.title, subtitle: '查看原文与修改建议',
      to: '/polish?resume=' + resume.id + '&version=' + version.id }
  } else if (/面试/.test(topic)) {
    steps.push('整理面试练习要点')
    const project = version?.content.projects[0]?.title
    text = '可以从' + (project ? '「' + project + '」' : '你最熟悉的项目') +
      '开始练习。\n\n1. 当时需要解决什么问题？\n2. 哪个关键决策是你做的，考虑了哪些取舍？\n3. 你如何验证结果？\n\n先试着用两分钟回答，尽量区分个人职责和团队成果。'
  } else if (/项目|实习|经历|举例|详细|继续/.test(topic)) {
    steps.push('整理经历写作要点')
    const project = version?.content.projects[0]
    text = project ? '以「' + project.title + '」为例，原文写到“' + project.description + '”\n\n' : ''
    text += followUp ? '可以按这个顺序补充细节。\n\n“为了解决【具体问题】，我使用【实际技术】完成【个人交付】，通过【验证方法】确认结果。”\n\n把括号替换为真实经历，无从核实的数据可以省略。' :
      '写项目经历时，建议用三句话交代任务、行动和结果。\n\n先说明实际需求，再列出你负责的模块与用到的技术，最后补充可以验证的交付内容或指标。'
  } else {
    text = '我可以帮你诊断简历、整理项目经历、推荐岗位或准备面试。' +
      (resume ? '当前会话使用《' + resume.title + '》。' : '如需具体建议，可以先添加一份简历。') +
      '\n\n试试问我“怎样写好项目经历？”'
  }
  return { steps, text, result }
}

export async function* generateEvents(state: Workspace, id: string, message: ChatMessage,
  signal: AbortSignal, speed = 1): AsyncGenerator<ChatEvent> {
  const plan = chatPlan(state, id, message)
  for (const label of plan.steps) {
    signal.throwIfAborted()
    yield { type: 'tool_started', label }
    await delay(500 * speed, signal)
    yield { type: 'tool_finished', label }
  }
  const chars = Array.from(plan.text)
  for (let i = 0; i < chars.length; i += 3) {
    await delay(42 * speed, signal)
    yield { type: 'delta', text: chars.slice(i, i + 3).join('') }
  }
  signal.throwIfAborted()
  yield { type: 'completed', result: plan.result }
}
