import type { Resume, ResumeContent, ResumeVersion, Report } from '../types/platform'

export function clone<T>(value: T): T {
  return JSON.parse(JSON.stringify(value))
}
export function current(resume: Resume) {
  return resume.versions[0]!
}
export function findVersion(resume: Resume, id?: string) {
  return id ? resume.versions.find(v => v.id === id) : current(resume)
}
export function targetOf(resume: Resume, version: ResumeVersion = current(resume)) {
  return { resumeId: resume.id, versionId: version.id }
}
export function reportPath(report: Report) {
  if (report.type === 'MATCH') return '/reports/' + report.id
  return (report.type === 'POLISH' ? '/polish' : '/diagnosis') + '?report=' + report.id
}
export function formatDate(iso: string, withTime = true) {
  const date = new Date(iso)
  const two = (n: number) => String(n).padStart(2, '0')
  const day = [date.getFullYear(), two(date.getMonth() + 1), two(date.getDate())].join('.')
  return withTime ? day + ' ' + two(date.getHours()) + ':' + two(date.getMinutes()) : day
}
export function relativeTime(iso: string, now = Date.now()) {
  const minutes = Math.max(0, Math.floor((now - Date.parse(iso)) / 60_000))
  if (minutes < 1) return '刚刚'
  if (minutes < 60) return minutes + ' 分钟前'
  if (minutes < 1440) return Math.floor(minutes / 60) + ' 小时前'
  if (minutes < 7 * 1440) return Math.floor(minutes / 1440) + ' 天前'
  return formatDate(iso, false)
}
export const styleOptions = ['专业简洁', '突出成果', '自然表达']
export const scopeOptions = ['全部内容', '个人简介', '实习经历', '项目经历', '专业技能']
export const sectionOptions = ['基本信息', '教育背景', '工作与实习', '项目经历', '专业技能']
export function blankContent(): ResumeContent {
  return {
    basics: { name: '', email: '', phone: '', city: '', role: '', summary: '' },
    education: { school: '', major: '', degree: '', from: '', to: '' },
    experiences: [], projects: [], skills: [],
  }
}
export function hasEvidence(c: ResumeContent) {
  return Boolean(c.skills.length || c.projects.some(p => p.description.trim()) ||
    c.experiences.some(p => p.description.trim()) || c.basics.summary.trim() || c.education.school.trim() || c.education.major.trim() || c.education.degree.trim())
}
export function checkContent(c: ResumeContent) {
  if (!c.basics.name.trim()) return '请填写姓名'
  if (!c.basics.role.trim()) return '请填写求职意向'
  if (c.basics.email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(c.basics.email)) return '请输入有效的邮箱地址'
  if (c.basics.phone && !/^[+\d][\d() -]{5,24}$/.test(c.basics.phone)) return '请输入有效的联系电话'
  for (const entry of [c.education, ...c.experiences, ...c.projects]) {
    if (entry.from && entry.to && entry.from > entry.to) return '开始月份不能晚于结束月份'
    if ('title' in entry && !entry.title.trim()) return '请补充公司或项目名称，或移除空白经历'
  }
  return ''
}
export function monthsLabel(months: number) {
  if (months === 0) return '经验不限'
  if (months < 12) return months + ' 个月以上'
  return Math.floor(months / 12) + ' 年以上'
}
export function dateRange(from: string, to: string) {
  return [from, to || (from ? '至今' : '')].filter(Boolean).join(' — ').replace(/-/g, '.')
}
export function parseTags(value: string) {
  return Array.from(new Set(value.split(/[,，、\n]/).map(t => t.trim()).filter(Boolean)))
}
export function queryString(value: unknown) {
  return typeof value === 'string' ? value : ''
}
