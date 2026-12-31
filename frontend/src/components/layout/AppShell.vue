<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { Bell, BellDot, CheckCheck, ChevronDown, CircleHelp, FileText, LogOut, Menu, PanelLeft, Search, Settings2,
  ArrowRight, Activity, LogIn, ArrowUpRight } from '@lucide/vue'
import { useRoute, useRouter } from 'vue-router'
import { useWorkspace } from '../../stores/workspace'
import { additionalPages, adminNavigation, userNavigation } from '../../navigation'
import { confirmAction, notify } from '../../composables/feedback'
import { relativeTime } from '../../utils/format'
import type { Notification } from '../../types/platform'
import UiDialog from '../ui/UiDialog.vue'
import UiMenu from '../ui/UiMenu.vue'
import EmptyState from '../ui/EmptyState.vue'
import ModeBadge from './ModeBadge.vue'
import SideNav from './SideNav.vue'

const workspace = useWorkspace()
const route = useRoute()
const router = useRouter()
const desktop = window.matchMedia('(min-width: 981px)')
const compact = ref(sessionStorage.getItem('smart-resume:compact') === '1')
const drawer = ref<HTMLDialogElement>()
const help = ref(false)
const finder = ref(false)
const keyword = ref('')
const resultIndex = ref(0)
const user = computed(() => workspace.data.user)
const profileLabel = computed(() => user.value.displayName.slice(0, 1))
const activePath = computed(() => route.path.startsWith('/reports/') ? '/match' : route.path)
const matches = computed(() => {
  const all = [
    ...userNavigation.flat(), ...additionalPages.filter(item=>!item.path.includes(':')),
    ...workspace.data.resumes.map(r => ({ title: r.title, path: '/resumes/' + r.id + '/edit', icon: FileText })),
    ...workspace.data.jobs.map(j => ({ title: j.title + ' · ' + j.company, path: '/match?job=' + j.id, icon: Search })),
    ...(workspace.admin ? adminNavigation.flat() : []),
  ]
  const search = keyword.value.trim().toLowerCase()
  return all.filter(item => item.title.toLowerCase().includes(search)).slice(0, 14)
})
function toggleNavigation() {
  if (!desktop.matches) {
    drawer.value?.showModal()
    return
  }
  compact.value = !compact.value
  sessionStorage.setItem('smart-resume:compact', compact.value ? '1' : '0')
}
function closeDrawer() { drawer.value?.close() }
function openHelp() { closeDrawer(); help.value = true }
function showSearch() {
  keyword.value = ''
  resultIndex.value = 0
  finder.value = true
}
function pressShortcut(event: KeyboardEvent) {
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k' && !document.querySelector('dialog[open]')) {
    event.preventDefault()
    showSearch()
  }
}
function browse(dir: number) {
  const len = matches.value.length
  if (!len) return
  resultIndex.value = (resultIndex.value + dir + len) % len
  nextTick(() => document.getElementById('lookup-' + resultIndex.value)?.scrollIntoView({ block: 'nearest' }))
}
function choose(path?: string) {
  if (!path) return
  finder.value = false
  router.push(path)
}
async function visitMessage(n: Notification) {
  if (!n.read) await workspace.run({ type: 'read', id: n.id })
  router.push(n.to)
}
async function logout() {
  if (!await confirmAction('退出当前账号？', '退出后需要重新登录，已保存的内容会保留。', '退出登录')) return
  if (!await router.push('/login')) {
    try { await workspace.signOut() } catch { notify('本地已退出，服务器未确认撤销，请检查网络', 'error') }
  }
}
watch(keyword, () => { resultIndex.value = 0 })
watch(() => route.fullPath, closeDrawer)
onMounted(() => {
  window.addEventListener('keydown', pressShortcut)
  desktop.addEventListener('change', closeDrawer)
})
onBeforeUnmount(() => {
  window.removeEventListener('keydown', pressShortcut)
  desktop.removeEventListener('change', closeDrawer)
})
</script>

<template>
  <div v-if="workspace.ready" class="app-shell" :class="{ compact }">
    <a href="#main" class="skip">跳至主要内容</a>
    <div class="fixed-nav"><SideNav :compact="compact" @help="openHelp" /></div>
    <dialog ref="drawer" class="drawer" aria-label="主导航" @click.self="closeDrawer">
      <SideNav drawer @close="closeDrawer" @help="openHelp" />
    </dialog>
    <div class="app-body">
      <header class="app-top">
        <div class="left-area inline">
          <button class="icon-btn" type="button" aria-label="切换导航栏" @click="toggleNavigation">
            <PanelLeft class="large-screen" /><Menu class="mobile-trigger" />
          </button>
          <i class="separator large-screen"></i>
          <h1 class="truncate">{{ route.meta.title }}</h1>
          <span v-if="route.meta.admin" class="tag tag-primary desktop-only">管理端</span>
        </div>
        <div class="right-area inline">
          <button type="button" class="top-search" aria-label="搜索页面、简历和岗位" @click="showSearch">
            <Search /><span>搜索</span><kbd>Ctrl K</kbd>
          </button>
          <ModeBadge />
          <UiMenu label="消息通知" :width="340" class="inbox">
            <template #trigger>
              <span class="relative"><Bell /><i v-if="workspace.unread" class="unread-dot"></i></span>
            </template>
            <div class="spread inbox-heading" @click.stop>
              <strong>消息通知</strong>
              <button type="button" class="text-btn" :disabled="!workspace.unread" @click="workspace.run({ type: 'read' })"><CheckCheck /> 全部已读</button>
            </div>
            <EmptyState v-if="!workspace.data.notifications.length" :icon="Bell" title="暂无消息" />
            <button v-for="n in workspace.data.notifications" :key="n.id" type="button" class="notice-row" @click="visitMessage(n)">
              <BellDot v-if="!n.read" class="tint" /><Bell v-else class="muted" />
              <span class="flex-1 text-left min-w-0">
                <span class="spread"><strong>{{ n.title }}</strong><small>{{ relativeTime(n.createdAt) }}</small></span>
                <span class="block truncate helper">{{ n.text }}</span>
              </span>
            </button>
          </UiMenu>
          <i class="separator"></i>
          <UiMenu label="用户菜单" trigger-class="profile-trigger" :width="230">
            <template #trigger>
              <img v-if="user.avatar" class="headshot" :src="user.avatar" alt="" />
              <span v-else class="headshot fallback">{{ profileLabel }}</span>
              <span class="profile-name truncate">{{ user.displayName }}</span><ChevronDown class="profile-arrow" />
            </template>
            <div class="profile-card"><strong class="truncate block">{{ user.displayName }}</strong><p class="helper truncate">{{ user.email }}</p></div>
            <div class="menu-line"></div>
            <RouterLink class="menu-row" to="/settings"><Settings2 />个人设置</RouterLink>
            <RouterLink v-if="workspace.admin" class="menu-row" :to="route.meta.admin ? '/dashboard' : '/admin'">
              <ArrowUpRight />{{ route.meta.admin ? '返回工作台' : '管理中心' }}
            </RouterLink>
            <RouterLink class="menu-row" to="/status"><Activity />系统状态</RouterLink>
            <button type="button" class="menu-row" @click="openHelp"><CircleHelp />使用帮助</button>
            <div class="menu-line"></div>
            <RouterLink class="menu-row" to="/login"><LogIn />切换账号</RouterLink>
            <button type="button" class="menu-row danger" @click="logout"><LogOut />退出登录</button>
          </UiMenu>
        </div>
      </header>
      <main id="main" tabindex="-1" class="app-main" :class="{ 'chat-page': activePath === '/assistant' }">
        <RouterView v-slot="{ Component }"><component :is="Component" :key="route.path" /></RouterView>
      </main>
    </div>
    <UiDialog v-model="help" title="使用帮助" :width="510">
      <div class="help-body stack">
        <p>从一份简历开始，按目标岗位逐步优化。</p>
        <RouterLink v-for="item in [
          { title: '创建或编辑简历', path: '/resumes', hint: '完善基本信息、教育背景和项目经历。' },
          { title: '查看诊断与润色建议', path: '/diagnosis', hint: '逐项核对建议，接受后另存为新版本。' },
          { title: '匹配意向岗位', path: '/match', hint: '选择岗位或粘贴职位描述，查看匹配依据。' },
          { title: '咨询智能求职助手', path: '/assistant', hint: '添加简历附件，在同一会话里继续追问。' },
        ]" :key="item.path" :to="item.path" class="spread" @click="help = false">
          <div><strong>{{ item.title }}</strong><p class="helper">{{ item.hint }}</p></div><ArrowRight />
        </RouterLink>
        <p class="notice">按 Ctrl / ⌘ + K 搜索页面、简历和岗位。按 Esc 关闭弹窗。</p>
      </div>
    </UiDialog>
    <UiDialog v-model="finder" title="快速搜索" :width="535">
      <input v-model="keyword" data-autofocus class="control" placeholder="搜索页面、简历或岗位" aria-label="搜索页面、简历或岗位"
        @keydown.down.prevent="browse(1)" @keydown.up.prevent="browse(-1)" @keydown.enter.prevent="choose(matches[resultIndex]?.path)" />
      <div class="lookup-results">
        <button v-for="(entry, i) in matches" :id="'lookup-' + i" :key="entry.path" type="button"
          :class="['menu-row', { highlight: i === resultIndex }]" @click="choose(entry.path)" @mouseenter="resultIndex = i">
          <component :is="entry.icon" /><span class="truncate">{{ entry.title }}</span><ArrowRight v-if="i === resultIndex" class="ml-auto" />
        </button>
        <EmptyState v-if="!matches.length" title="未找到结果" text="试试其他关键词" />
      </div>
    </UiDialog>
  </div>
</template>

<style scoped>
.app-shell { --nav-width: var(--sidebar); }
.app-shell.compact { --nav-width: 70px; }
.skip { position: fixed; z-index: 200; top: -60px; left: 20px; background: white; padding: 10px; }
.skip:focus { top: 8px; }
.fixed-nav { position: fixed; top: 0; left: 0; bottom: 0; width: var(--nav-width); z-index: 40; }
.drawer { inset: 0 auto 0 0; border: none; max-height: none; height: 100dvh; max-width: 88vw; width: 258px; background: white; margin: 0; }
.drawer[open] { animation: slide-in .19s var(--ease); }
.drawer::backdrop { background: #0f172a52; }
@keyframes slide-in { from { transform: translateX(-100%); } }
.app-body { margin-left: var(--nav-width); }
.app-top {
  position: sticky; top: 0; z-index: 30; height: var(--header); padding: 0 var(--gutter);
  display: flex; align-items: center; justify-content: space-between; gap: 8px;
  background: #fff; border-bottom: 1px solid var(--border);
}
.app-top h1 { font-size: 18px; font-weight: 650; line-height: 1.4; }
.left-area { gap: 17px; margin-left: -8px; }
.left-area .icon-btn svg, .inbox svg { width: 19px; height: 19px; }
.inbox svg { width: 20px; height: 20px; color: #45526a; }
.right-area { gap: 19px; flex-shrink: 0; }
.separator { width: 1px; height: 21px; flex: none; background: var(--border); }
.top-search { display: inline-flex; gap: 7px; color: var(--muted); align-items: center; border: 1px solid #e6eaf2; background: #fafbfd; border-radius: 9px; padding: 5px 7px 5px 10px; font-size: 13px; }
.top-search svg { width: 15px; height: 15px; }
.top-search:hover { border-color: #d4daea; color: var(--ink); }
kbd { font-size: 11px; font-family: inherit; margin-left: 20px; border: 1px solid #e0e5ef; color: #748096; background: white; padding: 0 5px; border-radius: 4px; }
.unread-dot { position: absolute; width: 9px; height: 9px; background: #f35a68; border-radius: 50%; top: -2px; right: -1px; border: 1.5px solid #fff; }
.inbox-heading { padding: 10px 10px 12px; border-bottom: 1px solid var(--line); }
.inbox-heading strong { font-size: 16px; }
.notice-row { display: flex; width: 100%; padding: 13px 10px; gap: 10px; border-radius: 8px; }
.notice-row:hover { background: var(--page); }
.notice-row svg { width: 17px; height: 17px; margin-top: 3px; }
.notice-row small { color: var(--muted); font-size: 11px; }
.notice-row strong { font-weight: 550; font-size: 13px; }
.profile-card { padding: 9px 12px; }
.right-area :deep(.profile-trigger) { display: flex; align-items: center; gap: 10px; border-radius: 8px; }
.headshot { width: 34px; height: 34px; border-radius: 50%; object-fit: cover; flex: none; }
.fallback { display: grid; place-items: center; background: var(--tint); color: var(--primary); font-weight: 600; }
.profile-name { font-weight: 550; max-width: 94px; }
.profile-arrow { width: 15px; height: 15px; color: var(--muted); }
.mobile-trigger { display: none; }
.app-main { margin: 0 auto; max-width: 1460px; padding: 28px var(--gutter) 44px; outline: none; }
.app-main.chat-page { max-width: 1550px; padding-block: 20px; }
.lookup-results { margin-top: 12px; max-height: 45dvh; overflow-y: auto; }
.lookup-results .highlight { color: var(--primary); background: var(--tint); }
.help-body a { padding: 12px 14px; background: var(--page); border-radius: 10px; }
.help-body a:hover { color: var(--primary); }
@media (max-width: 980px) {
  .app-shell, .app-shell.compact { --nav-width: 0px; }
  .fixed-nav, .large-screen { display: none; }
  .mobile-trigger { display: block; }
  .left-area { gap: 8px; }
  .right-area { gap: 12px; }
  .app-main { padding-top: 21px; }
}
@media (max-width: 720px) {
  .right-area { gap: 9px; }
  .right-area .separator, .top-search span, kbd, .profile-name, .profile-arrow { display: none; }
  .top-search { padding: 6px; background: transparent; border: none; }
  .top-search svg { width: 18px; height: 18px; }
  .headshot { width: 31px; height: 31px; }
  .app-top h1 { font-size: 16px; }
  .app-main { padding-top: 16px; padding-bottom: 32px; }
  .app-main.chat-page { padding: 0; }
}
@media (max-width: 440px) {
  .top-search { display: none; }
  .left-area { gap: 4px; }
  .right-area { gap: 6px; }
}
</style>
