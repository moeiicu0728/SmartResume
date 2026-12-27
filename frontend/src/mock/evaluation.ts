import type {
  Change, Diagnosis, Issue, Job, MatchReport, MatchResult, PolishReport, Resume, ResumeContent, ResumeVersion,
} from '../types/platform'
import { clone, monthsLabel, scopeOptions, styleOptions } from '../utils/format'

// 以下仅用于演示 UI 的本地规则。没有调用模型、向量服务或正式评分算法。
const dictionary = ['Vue 3', 'TypeScript', 'JavaScript', 'HTML', 'CSS', 'React', 'Next.js', 'Node.js',
  'Figma', 'Python', 'Java', 'Spring Boot', 'Git', 'SQL', 'MySQL', 'Redis', 'Docker', 'ECharts',
  'Webpack', 'Vite', 'Pinia', 'Tailwind CSS', 'Jest', 'Vitest', '小程序', '性能优化', '组件库', '数据分析']
const normalized = (s: string) => s.toLowerCase().replace(/\s+/g, '').replace(/^vue(?:\.js|3)?$/, 'vue')
const degrees = ['不限', '高中', '专科', '本科', '硕士', '博士']

export function jobFromText(title: string, description: string, company: string): Job {
  const text = description.trim()
  if (!title.trim() || !text) throw new Error('请填写岗位名称和岗位描述')
  if (text.length > 20_000 || title.length > 128) throw new Error('岗位名称或描述过长')
  const skills = dictionary.filter(skill => {
    const key = normalized(skill).replaceAll('.', '\\.')
    const rx = new RegExp('(^|[^a-z0-9])' + key + (skill === 'Vue 3' ? '(?:3|\\.js)?' : '') + '(?![a-z])', 'i')
    return rx.test(text.replace(/\s+/g, ' ').replace(/(vue|spring|tailwind) (?=3|boot|css)/gi, '$1'))
  })
  const years = text.match(/(\d{1,2})\s*年(?:及以上|以上|经验|相关|工作)/)
  return {
    id: crypto.randomUUID(), title: title.trim(), company: company.trim() || '自定义岗位',
    color: '#64748B', mark: 'private', city: '自定义', salary: '面议', industry: '', scale: '',
    experienceMonths: years ? Number(years[1]) * 12 : 0,
    degree: degrees.slice(1).find(d => text.includes(d)) || '不限',
    skills, bonus: [], majors: [], description: text, private: true,
  }
}

export function baseReport(resume: Resume, version: ResumeVersion, createdAt = new Date().toISOString()) {
  return {
    id: crypto.randomUUID(), resumeId: resume.id, resumeTitle: resume.title, versionId: version.id,
    versionNo: version.no, createdAt,
  }
}

export function diagnose(resume: Resume, version: ResumeVersion, createdAt?: string): Diagnosis {
  const { basics, skills, projects, experiences, education } = version.content
  const issues: Issue[] = []
  const metrics = [
    { label: '信息完整度', score: 100 }, { label: '经历描述', score: 100 },
    { label: '成果量化', score: 100 }, { label: '技能表达', score: 100 },
  ]
  function issue(index: number, penalty: number, level: Issue['level'], title: string,
    location: string, field: string, quote: string, advice: string) {
    metrics[index]!.score = Math.max(0, metrics[index]!.score - penalty)
    issues.push({ level, title, location, field, quote, advice })
  }
  const summary = basics.summary
  if (!basics.email || !basics.phone || !basics.name || !basics.role) {
    issue(0, 35, '优先处理', '补齐基本信息', '基本信息', 'basics', '', '补充姓名、求职意向、电话和邮箱，确保招聘方能够联系到你。')
  }
  if (!education.school || !education.degree) {
    issue(0, 30, '优先处理', '补充教育背景', '教育背景', 'education', '', '注明学校、专业、学位与就读时间。')
  }
  if (summary.length < 30 || /比较|很多|比较多|本人|具有/.test(summary)) {
    issue(0, 12, '建议优化', '让个人简介更聚焦', '个人简介', 'basics', summary, '开头直接说明目标方向和核心技能，把笼统的自我评价换成可核实的项目场景。')
  }
  const entries = [...experiences, ...projects]
  const vague = entries.find(item => /主要负责|参与了|进行了一些|做了|负责了/.test(item.description) || item.description.length < 30)
  if (vague || !entries.length) {
    issue(1, entries.length ? 18 : 70, '优先处理', '突出个人贡献', vague?.title || '项目经历',
      vague && experiences.includes(vague) ? 'experiences' : 'projects', vague?.description || '',
      '交代你具体解决了什么问题、采用了什么方法。将团队成果与自己完成的部分分开描述。')
  }
  const unmeasured = entries.find(item => !/\d+\s*(%|个|次|人|秒|ms|项|页|种|万)/i.test(item.description))
  if (unmeasured || !entries.length) {
    issue(2, entries.length ? 20 : 60, '建议优化', '补充可验证的成果', unmeasured?.title || '项目经历',
      unmeasured && experiences.includes(unmeasured) ? 'experiences' : 'projects', unmeasured?.description || '',
      '回看项目记录，补充真实的覆盖范围、耗时或反馈。如果没有统计数据，可说明交付的具体功能。')
  }
  if (skills.length < 4) {
    issue(3, skills.length ? 30 : 70, '优先处理', '说明擅长的技能', '专业技能', 'skills', skills.join('、'),
      '列出在实习和项目中实际使用过的工具，再用经历说明你的掌握程度。')
  } else if (skills.length > 6) {
    issue(3, 10, '可选改进', '按岗位要求排列技能', '专业技能', 'skills', skills.join('、'),
      '把目标岗位要求且你实际使用过的技术放在前面，便于快速查阅。')
  }
  const levels = ['优先处理', '建议优化', '可选改进']
  issues.sort((a, b) => levels.indexOf(a.level) - levels.indexOf(b.level))
  return { ...baseReport(resume, version, createdAt), type: 'DIAGNOSIS', metrics, issues,
    score: Math.round(metrics.reduce((sum, m) => sum + m.score, 0) / metrics.length) }
}

function experienceMonths(content: ResumeContent) {
  const months = new Set<number>()
  function toMonth(date: string) {
    const [year, month] = date.split('-').map(Number)
    return year! * 12 + month!
  }
  for (const item of content.experiences) {
    if (!item.from) continue
    const start = toMonth(item.from)
    const end = toMonth(item.to || new Date().toISOString().slice(0, 7))
    for (let i = start; i <= Math.min(end, start + 600); i++) months.add(i)
  }
  return months.size
}

export function match(version: ResumeVersion, job: Job): MatchResult {
  const { education, projects, skills, experiences } = version.content
  const known = new Set(skills.map(normalized))
  const required = [...job.skills, ...job.bonus]
  const matched = required.filter(s => known.has(normalized(s)))
  const missing = required.filter(s => !matched.includes(s))
  const weight = (key: string) => job.skills.includes(key) ? 2 : 1
  const points = (keys: string[]) => keys.reduce((sum, key) => sum + weight(key), 0)
  const projectText = normalized(projects.map(p => p.title + ' ' + p.description).join('\n'))
  const projectHits = matched.filter(skill => projectText.includes(normalized(skill)))
  const months = experienceMonths(version.content)
  const degreeDiff = degrees.indexOf(job.degree) - degrees.indexOf(education.degree)
  const related = job.majors.some(major => education.major.includes(major))
  const dimensions = [
    { name: '专业技能', weight: 40, required: job.skills.join('、') || '未注明具体技能',
      evidence: matched.join('、') || '未找到相关技能', score: required.length ? Math.round(100 * points(matched) / points(required)) : null },
    { name: '项目经历', weight: 25, required: '有相关项目实践',
      evidence: projectHits.length ? '项目中提到 ' + projectHits.join('、') : projects.length ? '有项目，相关技术证据较少' : '未填写项目经历',
      score: projects.length ? Math.min(100, 40 + 10 * projectHits.length) : 0 },
    { name: '工作经验', weight: 15, required: monthsLabel(job.experienceMonths),
      evidence: experiences.length ? '简历合计 ' + months + ' 个月，含实习' : '暂未体现',
      score: job.experienceMonths ? Math.min(100, Math.round(months * 100 / job.experienceMonths)) : null },
    { name: '学历', weight: 10, required: job.degree, evidence: education.degree || '暂未体现',
      score: job.degree === '不限' ? null : Math.max(0, Math.min(100, 100 - 50 * degreeDiff)) },
    { name: '专业背景', weight: 10, required: job.majors.join('、') || '专业不限',
      evidence: education.major || '暂未体现', score: job.majors.length ? (related ? 100 : 0) : null },
  ]
  const active = dimensions.filter(d => d.score !== null)
  const score = Math.round(active.reduce((sum, d) => sum + (d.score ?? 0) * d.weight, 0) /
    active.reduce((sum, d) => sum + d.weight, 0))
  const suggestions: string[] = []
  if (matched.length) suggestions.push('在个人简介中突出 ' + matched.slice(0, 3).join('、') + '，用一个项目说明实际应用场景。')
  if (missing.length) suggestions.push('核对是否使用过 ' + missing.join('、') + '。有相关实践再补充，没有时可列为学习计划。')
  if (months < job.experienceMonths) suggestions.push('注明实习起止时间与负责范围，便于招聘方判断相关经验。')
  suggestions.push(projects.length ? '选择最相关的项目，按问题、方法与结果组织内容，保留可核实的事实。' : '从课程或个人作品中挑选和岗位相关的经历，写清目标与个人贡献。')
  return { job: clone(job), dimensions, matched, missing, suggestions, score }
}
export function makeMatch(resume: Resume, version: ResumeVersion, job: Job, time?: string): MatchReport {
  return { ...baseReport(resume, version, time), type: 'MATCH', ...match(version, job) }
}

function revise(text: string, style: string) {
  const concise = text.trim().replace(/本人|我个人|我主要|在这个项目中，|进行了相关的|一些|比较|相关的/g, '')
    .replace(/主要负责了?|负责了/g, '负责').replace(/参与了/g, '参与')
    .replace(/进行开发工作/g, '开发').replace(/进行开发/g, '开发').replace(/完成了/g, '完成')
    .replace(/使用了|运用了/g, '使用').replace(/进行了/g, '进行').replace(/，并且/g, '，并')
  const sentences = concise.split('。').map(s => s.trim()).filter(Boolean)
  if (style === '突出成果' && sentences.length > 1) {
    sentences.sort((a, b) => Number(/\d+[个项%]/.test(b)) - Number(/\d+[个项%]/.test(a)))
  }
  const body = style === '自然表达' ? sentences.join('。').replace(/基于/g, '使用') : sentences.join('；')
  return body && !/[。.!！?？]$/.test(body) ? body + '。' : body
}

export function polish(resume: Resume, version: ResumeVersion, style: string, scope: string, job?: Job): PolishReport {
  if (!styleOptions.includes(style) || !scopeOptions.includes(scope)) throw new Error('请选择有效的润色选项')
  const c = version.content
  const changes: Change[] = []
  function add(id: string, section: string, label: string, before: string, after: string, reason: string, kind: Change['kind'] = '修改') {
    if (before !== after && after && (scope === '全部内容' || scope === section)) {
      changes.push({ id, section, label, before, after, reason, kind })
    }
  }
  const summary = c.basics.summary
  const reduced = revise(summary, style)
  const ordered = [...c.skills]
  if (job) {
    const priority = (s: string) => job.skills.findIndex(key => normalized(key) === normalized(s))
    ordered.sort((a, b) => (priority(a) < 0 ? 999 : priority(a)) - (priority(b) < 0 ? 999 : priority(b)))
  }
  if (reduced !== summary && reduced) {
    add('summary', '个人简介', '个人简介', summary, reduced, '去掉冗余修饰，保留已有事实。', reduced.length < summary.length ? '删除' : '修改')
  } else if (!summary && ordered.length) {
    add('summary', '个人简介', '个人简介', '', '专业技能包括 ' + ordered.slice(0, 4).join('、') + '。', '概括简历中已经列出的技能。', '新增')
  }
  for (const [key, section] of [['experiences', '实习经历'], ['projects', '项目经历']] as const) {
    for (const item of c[key]) {
      const revised = revise(item.description, style)
      const alternate = item.description.includes('，') ? item.description.replace('，', '；') : ''
      const text = revised === item.description ? alternate : revised
      add(key + '/' + item.id, section, item.title, item.description, text, style === '突出成果' ?
        '突出已有结果，保留原始数字和职责边界。' : '统一动词和标点，让经历更易读。')
    }
  }
  const prioritized = ordered.join('、')
  if (prioritized && (prioritized !== c.skills.join('、') || ordered.length > 1)) {
    add('skills', '专业技能', '专业技能', c.skills.join('、'), prioritized,
      job ? '按岗位要求调整已有技能的展示顺序。' : '优先展示核心技能。')
  }
  // 仅从已存在的技能中追加一个可追溯的概括，不添加任何新技能或成果。
  if (summary && ordered.length && !summary.includes('技能方向') && !changes.some(change => change.id === 'skills')) {
    const excerpt = ordered.filter(s => !summary.includes(s)).slice(0, 3)
    if (excerpt.length) add('focus', '个人简介', '技能摘要', '', '技能方向包括 ' + excerpt.join('、') + '。',
      '将已列出的技能提炼到个人简介，方便快速浏览。', '新增')
  }
  return { ...baseReport(resume, version), type: 'POLISH', changes, style, scope, job: job ? clone(job) : undefined }
}

export function applyChanges(content: ResumeContent, changes: Change[], accepted: string[]) {
  if (!accepted.length || accepted.some(id => !changes.some(c => c.id === id))) throw new Error('请选择有效的改动')
  const result = clone(content)
  for (const change of changes.filter(c => accepted.includes(c.id))) {
    if (change.id === 'summary') result.basics.summary = change.after
    else if (change.id === 'focus') result.basics.summary = [result.basics.summary, change.after].filter(Boolean).join(' ')
    else if (change.id === 'skills') result.skills = change.after.split('、')
    else {
      const [group, id] = change.id.split('/')
      const entry = (group === 'projects' ? result.projects : result.experiences).find(p => p.id === id)
      if (!entry || entry.description !== change.before) throw new Error('原始段落发生变化，请重新润色')
      entry.description = change.after
    }
  }
  return result
}
