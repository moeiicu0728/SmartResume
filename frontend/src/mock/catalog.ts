import type { AdminData, Job, TemplateInfo } from '../types/platform'

export const templates: TemplateInfo[] = [
  { id: 'classic', name: '经典求职', color: '#4F46E5', description: '简洁分栏，适合技术与产品岗位' },
  { id: 'minimal', name: '极简留白', color: '#0f766e', description: '清爽单栏，重点突出项目内容' },
  { id: 'modern', name: '现代商务', color: '#285092', description: '深色页眉，适合职场与管理岗位' },
]

const majors = ['计算机', '软件工程', '信息工程']
export const jobs: Job[] = [
  {
    id: '101', title: '前端开发工程师', company: '云帆科技', mark: 'layers', color: '#4263eb',
    city: '杭州', salary: '15–25K', industry: '企业服务', scale: '500–999 人',
    experienceMonths: 6, degree: '本科', majors, skills: ['Vue 3', 'TypeScript', 'JavaScript', 'CSS', 'Git'],
    bonus: ['单元测试', 'Node.js'],
    description: '负责企业协作平台的前端开发，参与组件库建设与性能优化。\n与产品和设计同事配合，完善复杂表单与数据看板的交互体验。',
  },
  {
    id: '102', title: 'Web 前端工程师', company: '星屿互动', mark: 'orbit', color: '#8656d8',
    city: '上海', salary: '16–24K', industry: '互联网', scale: '100–499 人',
    experienceMonths: 6, degree: '本科', majors, skills: ['Vue 3', 'JavaScript', 'HTML', 'CSS', 'Vite'],
    bonus: ['React', 'Webpack'],
    description: '参与创意工具的 Web 端研发，负责工作台和素材管理页面。\n持续改善首屏加载速度和多端适配表现，参与研发流程优化。',
  },
  {
    id: '103', title: '数据可视化前端工程师', company: '青禾数据', mark: 'leaf', color: '#059c7a',
    city: '深圳', salary: '14–22K', industry: '数据服务', scale: '150–499 人',
    experienceMonths: 0, degree: '本科', majors,
    skills: ['Vue 3', 'ECharts', 'JavaScript', 'TypeScript', '数据分析'], bonus: ['D3', 'SQL'],
    description: '开发面向业务团队的数据大屏与可视化报表，负责通用图表组件封装。\n参与数据分析需求沟通，完成跨浏览器的展示与交互。',
  },
  {
    id: '104', title: '前端开发实习生', company: '流光设计', mark: 'figures', color: '#ee7547',
    city: '北京', salary: '250–350 元/天', industry: '设计工具', scale: '100–499 人',
    experienceMonths: 0, degree: '本科', majors: [], skills: ['JavaScript', 'CSS', 'HTML', 'React'], bonus: ['Figma'],
    description: '和设计师共同打磨在线画布，开发页面交互与协同编辑能力。\n每周可到岗至少四天，实习周期三个月以上。',
  },
  {
    id: '105', title: '全栈开发工程师', company: '拓维空间', mark: 'box', color: '#197bae',
    city: '杭州', salary: '17–26K', industry: '企业服务', scale: '1000–2000 人',
    experienceMonths: 12, degree: '本科', majors, skills: ['Node.js', 'Vue 3', 'TypeScript', 'MySQL'], bonus: ['Docker', 'Redis'],
    description: '开发面向企业客户的业务应用，承担 Web 页面与后端接口实现，参与数据存储、接口文档与应用部署。',
  },
  {
    id: '106', title: 'AI 产品前端工程师', company: '时雨智能', mark: 'spark', color: '#4f46e5',
    city: '北京', salary: '18–28K', industry: '人工智能', scale: '50–149 人',
    experienceMonths: 12, degree: '本科', majors, skills: ['React', 'TypeScript', 'CSS', 'Git'], bonus: ['Next.js', 'Node.js'],
    description: '参与智能办公应用的前端研发，负责流式交互、富文本编辑和应用性能优化。',
  },
]
export const starters = ['帮我诊断这份简历', '怎样写好项目经历？', '推荐适合我的岗位', '帮我润色个人简介']

// 管理端为单独的匿名示例数据，无法查询工作区内的简历和对话。
export function adminData(now: number): AdminData {
  return {
    metrics: [
      { label: '注册用户', value: 1286, trend: 12.6 }, { label: '简历总数', value: 3420, trend: 8.2 },
      { label: '岗位匹配', value: 8904, trend: 15.3 }, { label: 'AI 调用次数', value: 18632, trend: 21.4 },
    ],
    visits: [32, 29, 36, 42, 39, 57, 63, 48, 57, 62, 49, 66, 74, 82].map((n, index) => {
      const t = new Date(now - (13 - index) * 86400000)
      return { date: (t.getMonth() + 1) + '/' + t.getDate(), accounts: n, reports: n * 3 + index * 5 }
    }),
    tables: {
      users: { title: '用户管理', description: '查看平台账号与角色状态', columns: ['用户', '账号', '角色', '状态'],
        rows: [['王同学', 'student@example.test', '求职者', '正常'], ['顾同学', 'gu@example.test', '求职者', '正常'],
          ['平台管理员', 'admin@example.test', '管理员', '正常'], ['陈同学', 'chen@example.test', '求职者', '已停用']] },
      jobs: { title: '岗位管理', description: '查看公共岗位与发布范围', columns: ['岗位', '企业', '城市', '状态'],
        rows: jobs.map(j => [j.title, j.company, j.city, '已发布']) },
      skills: { title: '技能词典', description: '规范名、别名与技能分类', columns: ['规范名', '常用别名', '分类', '状态'],
        rows: [['Vue 3', 'Vue.js 3', '前端框架', '已启用'], ['JavaScript', 'JS、ECMAScript', '编程语言', '已启用'],
          ['TypeScript', 'TS', '编程语言', '已启用'], ['Node.js', 'NodeJS', '运行环境', '已启用']] },
      templates: { title: '简历模板', description: '布局与公开版本', columns: ['模板名称', '适用场景', '版本', '状态'],
        rows: templates.map(t => [t.name, t.description, 'v1', '已发布']) },
      knowledge: { title: '知识库', description: '查看演示知识源与索引状态', columns: ['文档', '来源', '分块数', '状态'],
        rows: [['简历表达示例', '演示文档', '24', '就绪'], ['校招岗位术语', '演示文档', '36', '就绪'], ['面试准备提示', '演示文档', '12', '待更新']] },
      models: { title: '模型配置', description: '只展示模型代号，页面不包含密钥', columns: ['模型代号', '用途', '供应商', '状态'],
        rows: [['chat-demo', '对话与改写', 'Mock', '未连接'], ['vector-demo', '语义检索', 'Mock', '未连接']] },
      prompts: { title: '提示词管理', description: '查看场景与版本概览', columns: ['场景', '用途', '版本', '状态'],
        rows: [['简历诊断', '检查项目经历与表达', 'v3', '已发布'], ['岗位分析', '生成评分解释', 'v2', '已发布'], ['求职对话', '生成问答', 'v1', '草稿']] },
      logs: { title: 'AI 调用日志', description: '演示脱敏后的调用摘要', columns: ['任务', '模型代号', '耗时', '结果'],
        rows: [['简历诊断', 'chat-demo', '1.8 s', '成功'], ['岗位匹配', 'vector-demo', '460 ms', '成功'],
          ['简历润色', 'chat-demo', '2.4 s', '成功'], ['语义检索', 'vector-demo', '3.0 s', '超时'], ['求职对话', 'chat-demo', '920 ms', '成功']] },
      weights: { title: '匹配权重', description: '查看五个评分维度与当前比例', columns: ['维度', '权重', '版本', '状态'],
        rows: ['专业技能', '项目经历', '工作经验', '学历', '专业背景'].map((v, i) => [v, [40, 25, 15, 10, 10][i] + '%', 'v1', '已启用']) },
    },
  }
}
