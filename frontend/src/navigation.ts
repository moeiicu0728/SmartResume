import { Activity, BookOpenText, BrainCircuit, BriefcaseBusiness, ChartNoAxesCombined, ClipboardList, Files,
  History, LayoutDashboard, LayoutTemplate, ListChecks, MessageCircleMore, ScanText, ScrollText,
  Settings2, SlidersHorizontal, Target, Users, WandSparkles, WholeWord } from '@lucide/vue'
import type { Component } from 'vue'

export type NavItem = { title: string; path: string; icon: Component }
export const userNavigation: NavItem[][] = [
  [
    { title: '工作台', path: '/dashboard', icon: LayoutDashboard },
    { title: '我的简历', path: '/resumes', icon: Files },
  ],
  [
    { title: '岗位匹配', path: '/match', icon: Target },
    { title: '岗位列表', path: '/jobs', icon: BriefcaseBusiness },
    { title: '投递跟进', path: '/tracking', icon: ClipboardList },
    { title: '求职助手', path: '/assistant', icon: MessageCircleMore },
  ],
  [
    { title: '个人设置', path: '/settings', icon: Settings2 },
  ],
]

export const adminNavigation: NavItem[][] = [
  [
    { title: '数据概览', path: '/admin', icon: ChartNoAxesCombined },
    { title: '用户管理', path: '/admin/users', icon: Users },
    { title: '岗位管理', path: '/admin/jobs', icon: BriefcaseBusiness },
    { title: '技能词典', path: '/admin/skills', icon: WholeWord },
    { title: '简历模板', path: '/admin/templates', icon: LayoutTemplate },
  ],
  [
    { title: '知识库', path: '/admin/knowledge', icon: BookOpenText },
    { title: '模型配置', path: '/admin/models', icon: BrainCircuit },
    { title: '提示词管理', path: '/admin/prompts', icon: ScrollText },
    { title: 'AI 调用日志', path: '/admin/logs', icon: ClipboardList },
    { title: '匹配权重', path: '/admin/weights', icon: SlidersHorizontal },
  ],
]

export const additionalPages: NavItem[] = [
  { title: 'AI 简历诊断', path: '/diagnosis', icon: ScanText },
  { title: 'AI 简历润色', path: '/polish', icon: WandSparkles },
  { title: '历史记录', path: '/history', icon: History },
  { title: '在线简历编辑器', path: '/resumes/:id/edit', icon: ListChecks },
  { title: '岗位匹配报告', path: '/reports/:id', icon: Target },
  { title: '系统状态', path: '/status', icon: Activity },
]
