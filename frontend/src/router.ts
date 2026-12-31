import { createRouter, createWebHistory } from 'vue-router'
import type { RouteRecordRaw } from 'vue-router'
import { additionalPages, adminNavigation, userNavigation } from './navigation'
import { useWorkspace } from './stores/workspace'
import { mockMode } from './services/platform'
import { notices, notify } from './composables/feedback'

const views = {
  '/dashboard': () => import('./views/DashboardView.vue'),
  '/resumes': () => import('./views/ResumesView.vue'),
  '/resumes/:id/edit': () => import('./views/EditorView.vue'),
  '/diagnosis': () => import('./views/DiagnosisView.vue'),
  '/polish': () => import('./views/PolishView.vue'),
  '/match': () => import('./views/MatchView.vue'),
  '/reports/:id': () => import('./views/ReportView.vue'),
  '/tracking': () => import('./views/TrackingView.vue'),
  '/jobs': () => import('./views/JobsView.vue'),
  '/assistant': () => import('./views/AssistantView.vue'),
  '/history': () => import('./views/HistoryView.vue'),
  '/settings': () => import('./views/SettingsView.vue'),
} as const

const workspaceRoutes: RouteRecordRaw[] = [...userNavigation.flat(), ...additionalPages.filter(item => item.path in views)]
  .map(({ path, title }) => ({
    path, component: views[path as keyof typeof views], meta: { title },
  }))
const adminRoutes: RouteRecordRaw[] = adminNavigation.flat().map(({ path, title }) => ({
  path, component: mockMode ? () => import('./views/admin/AdminView.vue')
    : path === '/admin/knowledge' ? () => import('./views/admin/KnowledgeView.vue')
    : path === '/admin/templates' || path === '/admin/weights' ? () => import('./views/admin/PublicationView.vue')
    : ['/admin/models','/admin/prompts','/admin/logs'].includes(path) ? () => import('./views/admin/AiSettingsView.vue')
    : () => import('./views/admin/Management.vue'), meta: { title, admin: true },
}))

export const router = createRouter({
  history: createWebHistory(),
  scrollBehavior: (_to, _from, saved) => saved || { top: 0 },
  routes: [
    { path: '/', redirect: '/dashboard' },
    { path: '/login', component: () => import('./views/AuthView.vue'), meta: { title: '登录' } },
    { path: '/register', component: () => import('./views/AuthView.vue'), meta: { title: '注册' } },
    { path: '/status', component: () => import('./views/StatusView.vue'), meta: { title: '系统状态' } },
    { path: '/workspace', component: () => import('./components/layout/AppShell.vue'), meta: { secured: true },
      redirect: '/dashboard', children: [...workspaceRoutes, ...adminRoutes] },
    { path: '/:pathMatch(.*)*', component: () => import('./views/NotFound.vue'), meta: { title: '未找到页面' } },
  ],
})
router.beforeEach(to => {
  const workspace = useWorkspace()
  if (to.meta.secured && !workspace.ready) {
    return { path: '/login', query: to.path === '/dashboard' ? {} : { redirect: to.fullPath }, replace: true }
  }
  if (to.meta.admin && !workspace.admin) {
    notify('当前账号无管理端访问权限', 'error')
    return '/dashboard'
  }
})
router.afterEach((to,from) => {
  if (to.path!==from.path) notices.value=notices.value.filter(n=>n.type==='error')
  document.title = to.meta.title + ' · 智历 SmartResume'
})
