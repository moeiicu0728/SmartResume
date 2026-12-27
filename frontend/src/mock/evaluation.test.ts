import { describe, expect, it } from 'vitest'
import { applyChanges, diagnose, jobFromText, match, polish } from './evaluation'
import { exampleWorkspace } from './fixtures'
import { blankContent, checkContent, clone, current, parseTags } from '../utils/format'

const state = exampleWorkspace()
const resume = state.resumes[0]!
const source = current(resume)
const target = state.jobs[0]!

describe('展示评分与证据', () => {
  it('已知样例的维度、权重、得分和缺口可以逐项复核', () => {
    const result = match(source, target)
    expect(result.dimensions.map(d => d.weight)).toEqual([40, 25, 15, 10, 10])
    expect(result.dimensions.map(d => d.score)).toEqual([83, 70, 100, 100, 100])
    expect(result.score).toBe(86)
    expect(result.missing).toEqual(['单元测试', 'Node.js'])
    expect(result.matched).toEqual(target.skills)
    expect(result.dimensions.every(d => d.evidence && d.required)).toBe(true)
  })
  it('未要求的维度不计分，重叠实习月份不重复累计', () => {
    const longer = clone(source)
    longer.content.experiences.push({ ...longer.content.experiences[0]!, id: 'parallel' })
    const result = match(longer, { ...target, experienceMonths: 12, degree: '不限', majors: [] })
    expect(result.dimensions.map(d => d.score)).toEqual([83, 70, 50, null, null])
    expect(result.score).toBe(Math.round((83 * 40 + 70 * 25 + 50 * 15) / 80))
  })
  it('自定义 JD 能提取技能、学历、经验，区分相似名称', () => {
    const job = jobFromText(' 开发实习生 ', '本科，1 年以上经验，熟悉 Vue.js、JavaScript、Spring Boot、MySQL、Docker。', '')
    expect(job.skills).toEqual(['Vue 3', 'JavaScript', 'Spring Boot', 'MySQL', 'Docker'])
    expect(job.degree).toBe('本科')
    expect(job.experienceMonths).toBe(12)
    expect(job.private).toBe(true)
    expect(job.title).toBe('开发实习生')
    expect(() => jobFromText('', '任意描述', '')).toThrow('岗位名称')
    expect(() => jobFromText('测试', '学'.repeat(20001), '')).toThrow('过长')
  })
  it('没有技能字段时不将未知要求当作已掌握', () => {
    const result = match({ ...source, content: blankContent() }, target)
    expect(result.matched).toEqual([])
    expect(result.score).toBe(0)
    const report = diagnose(resume, { ...source, content: blankContent() })
    expect(report.issues[0]?.level).toBe('优先处理')
    expect(report.metrics.every(m => m.score >= 0 && m.score <= 100)).toBe(true)
  })
})
describe('润色范围与原文保护', () => {
  it('限定项目范围，不改动个人简介或实习职责，不新增数字和技能', () => {
    const report = polish(resume, source, '突出成果', '项目经历', target)
    expect(report.changes.length).toBeGreaterThan(0)
    expect(report.changes.every(c => c.section === '项目经历')).toBe(true)
    for (const c of report.changes) {
      expect(c.after.match(/\d+/g)?.sort()).toEqual(c.before.match(/\d+/g)?.sort())
    }
    const next = applyChanges(source.content, report.changes, report.changes.map(c => c.id))
    expect(next.skills).toEqual(source.content.skills)
    expect(next.basics).toEqual(source.content.basics)
    expect(next.experiences).toEqual(source.content.experiences)
    expect(next.projects).not.toEqual(source.content.projects)
  })
  it('岗位要求只能重排已有技能，缺失技能不写入简历', () => {
    const report = polish(resume, source, '自然表达', '专业技能', target)
    expect(report.changes.map(c => c.id)).toEqual(['skills'])
    const result = applyChanges(source.content, report.changes, ['skills'])
    expect(result.skills.slice(0, target.skills.length)).toEqual(target.skills)
    expect([...result.skills].sort()).toEqual([...source.content.skills].sort())
    expect(result.basics).toEqual(source.content.basics)
    expect(polish(resume, source, '专业简洁', '专业技能').changes).toEqual([])
  })
  it('拒绝未知选项、空选择、无效改动及过期文本', () => {
    expect(() => polish(resume, source, '无效', '全部内容')).toThrow('选项')
    const items = polish(resume, source, '自然表达', '项目经历').changes
    expect(() => applyChanges(source.content, items, [])).toThrow('有效')
    expect(() => applyChanges(source.content, items, ['unknown'])).toThrow('有效')
    expect(() => applyChanges(blankContent(), items, [items[0]!.id])).toThrow('原始段落')
  })
})
describe('编辑器表单', () => {
  it('多种分隔符去重，保留输入顺序', () => {
    expect(parseTags('SQL，Python、ECharts, SQL\nGit ')).toEqual(['SQL','Python','ECharts','Git'])
  })
  it('验证必填、联系方式与日期区间', () => {
    const c = blankContent()
    expect(checkContent(c)).toContain('姓名')
    c.basics.name = '测试同学'
    expect(checkContent(c)).toContain('求职意向')
    c.basics.role = '测试岗位'
    c.basics.email = 'missing'
    expect(checkContent(c)).toContain('邮箱')
    c.basics.email = 'check@example.test'
    c.education.from = '2026-03'
    c.education.to = '2025-12'
    expect(checkContent(c)).toContain('月份')
    c.education.to = '2026-06'
    expect(checkContent(c)).toBe('')
  })
})
