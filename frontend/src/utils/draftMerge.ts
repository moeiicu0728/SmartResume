import type { Entry, ResumeContent, TemplateId } from '../types/platform'
import { clone } from './format'

export interface Draft {
  title: string
  template: TemplateId
  content: ResumeContent
}
export interface Difference {
  field: string
  local: string
  remote: string
}
// 列表按整个栏目选择，避免删除与重排并发时重复经历或丢失条目。
function readable(value: unknown): string {
  if (Array.isArray(value)) {
    return value.map((v: string | Entry) => typeof v === 'string' ? v :
      [v.title, v.subtitle, v.type === 'intern' ? '实习' : v.type === 'formal' ? '正式' : '',
       v.from, v.to, v.description].filter(Boolean).join(' · ')).join('\n') || '未填写'
  }
  if (typeof value === 'boolean') return value ? '是' : '否'
  return String(value ?? '') || '未填写'
}

export function mergeDraft(base: Draft, local: Draft, remote: Draft, choices: Record<string, 'local'|'remote'> = {}) {
  const conflicts: Difference[] = []
  const choose = <T>(field: string, a: T, b: T, c: T): T => {
    const before = JSON.stringify(a), mine = JSON.stringify(b), theirs = JSON.stringify(c)
    if (mine === before || mine === theirs) return c
    if (before === theirs) return b
    conflicts.push({ field, local: readable(b), remote: readable(c) })
    return choices[field] === 'remote' ? c : b
  }
  const draft = clone(remote)
  draft.title = choose('简历名称', base.title, local.title, remote.title)
  draft.template = choose('模板', base.template, local.template, remote.template)
  const a = base.content, b = local.content, c = remote.content
  const textFields = <T extends Record<string, string>>(target: T, previous: T, mine: T, theirs: T, labels: Record<keyof T,string>) => {
    for (const k in labels) target[k] = choose(labels[k], previous[k], mine[k], theirs[k])
  }
  textFields(draft.content.basics, a.basics, b.basics, c.basics,
    { name:'姓名', email:'邮箱', phone:'电话', city:'期望城市', role:'求职意向', summary:'个人简介' })
  textFields(draft.content.education, a.education, b.education, c.education,
    { school:'学校', major:'专业', degree:'学历', from:'入学月份', to:'毕业月份' })
  draft.content.freshGraduate = choose('应届生', a.freshGraduate, b.freshGraduate, c.freshGraduate)
  draft.content.skills = clone(choose('专业技能', a.skills, b.skills, c.skills))
  draft.content.projects = clone(choose('项目经历', a.projects, b.projects, c.projects))
  draft.content.experiences = clone(choose('工作与实习', a.experiences, b.experiences, c.experiences))
  return { draft, conflicts }
}
