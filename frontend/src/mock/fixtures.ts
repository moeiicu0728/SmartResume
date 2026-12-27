import type { Profile, Resume, ResumeContent, Workspace } from '../types/platform'
import { clone, current, reportPath } from '../utils/format'
import { adminData, jobs, starters, templates } from './catalog'
import { diagnose, makeMatch, polish } from './evaluation'
import demoAvatar from './avatar.webp'

const content: ResumeContent = {
  basics: {
    name: '林知夏', email: 'zhixia@example.test', phone: '13800000000', city: '杭州', role: '前端开发工程师',
    summary: '本人具有前端开发实习经验，比较熟悉 Vue 3 和 TypeScript，关注页面性能和用户体验。',
  },
  education: { school: '江南理工大学', major: '软件工程', degree: '本科', from: '2022-09', to: '2026-06' },
  skills: ['Vue 3', 'TypeScript', 'JavaScript', 'HTML', 'CSS', 'Vite', 'Git', 'ECharts', 'Pinia'],
  experiences: [{
    id: 'exp-1', title: '知行网络技术有限公司', subtitle: '前端开发实习生', from: '2025-07', to: '2025-12',
    description: '主要负责企业协作平台的前端页面开发，使用了 Vue 3 和 TypeScript。参与了 6 个通用表单组件的封装，支持多个业务模块复用。',
  }],
  projects: [{
    id: 'proj-1', title: '校园活动管理平台', subtitle: '前端开发负责人', from: '2025-02', to: '2025-06',
    description: '使用了 Vue 3、TypeScript 和 Pinia 开发活动管理页面。完成了活动发布、在线报名和状态筛选功能。',
  }, {
    id: 'proj-2', title: '数据可视化看板', subtitle: '个人项目', from: '2024-10', to: '2024-12',
    description: '基于 ECharts 和 JavaScript 进行了看板开发，完成了 8 种常用图表的封装。',
  }],
}

function sampleResumes(now: number): Resume[] {
  const second = clone(content)
  second.basics.role = 'Web 前端工程师'
  second.basics.city = '上海'
  second.skills = ['JavaScript', 'Vue 3', 'TypeScript', 'HTML', 'CSS', 'Vite', 'Git']
  second.projects = second.projects.slice(0, 1)
  const third = clone(content)
  third.basics.role = '数据可视化工程师'
  third.basics.city = '深圳'
  third.projects.reverse()
  third.skills = ['ECharts', 'JavaScript', 'TypeScript', 'Vue 3', '数据分析', 'SQL']
  const examples = [
    { id: '1', title: '前端开发工程师 · 校招版', templateId: 'classic', hours: 2, content },
    { id: '2', title: 'Web 前端开发 · 实习版', templateId: 'minimal', hours: 26, content: second },
    { id: '3', title: '数据可视化工程师', templateId: 'modern', hours: 75, content: third },
  ] as const
  return examples.map(r => {
    const date = new Date(now - 3_600_000 * r.hours).toISOString()
    const first = clone(r.content)
    first.basics.summary = ''
    return {
      id: r.id, title: r.title, templateId: r.templateId, updatedAt: date,
      versions: [
        { id: r.id + '-2', templateId: r.templateId, no: 2, createdAt: date, content: clone(r.content), source: '编辑' },
        { id: r.id + '-1', templateId: r.templateId, no: 1, createdAt: new Date(now - 864000000).toISOString(), content: first, source: '新建' },
      ],
    }
  })
}

export function emptyWorkspace(user: Profile): Workspace {
  return {
    user, preferences: { roles: [], cities: [], writingStyle: '专业简洁', memoryEnabled: false, externalAiEnabled: false },
    jobs: clone(jobs), templates: clone(templates), favorites: [], primaryId: '', resumes: [], notifications: [],
    reports: [], conversations: [], starters: [...starters],
  }
}

export function exampleWorkspace(now = Date.now()): Workspace {
  const state = emptyWorkspace({
    id: 'demo', displayName: '林知夏', email: 'zhixia@example.test', role: 'ADMIN', avatar: demoAvatar,
  })
  state.preferences.roles = ['前端开发工程师']
  state.preferences.cities = ['杭州', '上海']
  state.resumes = sampleResumes(now)
  state.primaryId = state.resumes[0]!.id
  const [resume, other] = state.resumes as [Resume, Resume]
  const version = current(resume)
  const before = (minutes: number) => new Date(now - minutes * 60_000).toISOString()
  const check = diagnose(resume, version, before(70))
  const report = makeMatch(resume, version, jobs[0]!, before(42))
  const draft = polish(resume, version, '专业简洁', '全部内容')
  draft.createdAt = before(58)
  state.reports = [report, draft, check, makeMatch(other, current(other), jobs[1]!, before(1920)),
    diagnose(other, current(other), before(2100))]
  state.notifications = [
    { id: '1', title: '岗位匹配报告已生成', text: report.job.company + ' · ' + report.job.title, read: false, createdAt: report.createdAt, to: reportPath(report) },
    { id: '2', title: '简历诊断已完成', text: check.resumeTitle, read: false, createdAt: check.createdAt, to: reportPath(check) },
    { id: '3', title: '简历已保存新版本', text: resume.title + ' · V2', read: true, createdAt: resume.updatedAt, to: '/resumes/1/edit' },
  ]
  state.conversations = [
    { id: '1', title: '校招简历的项目经历怎么写？', updatedAt: before(120), messages: [
      { id: '1', role: 'user', text: '校招简历的项目经历怎么写？', createdAt: before(123) },
      { id: '2', role: 'assistant', text: '先说清项目解决的问题，再说明你负责的部分和具体做法。结尾可以写交付范围和验证方法。\n\n如果暂时没有可核实的数字，写出你独立交付的功能即可。', createdAt: before(120), status: 'complete' },
    ] },
    { id: '2', title: '如何准备前端岗位面试', updatedAt: before(1800), messages: [
      { id: '3', role: 'user', text: '如何准备前端岗位面试？', createdAt: before(1802) },
      { id: '4', role: 'assistant', text: '选择最近完成的一个项目，准备一段两分钟介绍。重点讲清技术选型、遇到的问题和验证结果，再对照岗位要求整理需要补习的知识点。', createdAt: before(1800), status: 'complete' },
    ] },
  ]
  state.admin = adminData(now)
  return state
}
