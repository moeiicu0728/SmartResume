<script setup lang="ts">
import { computed } from 'vue'
import { ArrowLeft, CircleHelp, ShieldCheck, X } from '@lucide/vue'
import { useRoute } from 'vue-router'
import { adminNavigation, userNavigation } from '../../navigation'
import { useWorkspace } from '../../stores/workspace'
import Brand from '../ui/Brand.vue'

const props = defineProps<{ compact?: boolean; drawer?: boolean }>()
const emit = defineEmits<{ help: []; close: [] }>()
const workspace = useWorkspace()
const route = useRoute()
const admin = computed(() => !!route.meta.admin)
const groups = computed(() => admin.value ? adminNavigation : userNavigation)
const active = computed(() => {
  if (route.path.startsWith('/reports/')) return '/match'
  if (route.path.startsWith('/resumes/')) return '/resumes'
  return route.path
})
const labels = computed(() => admin.value ? ['管理中心', 'AI 与配置'] : ['', '智能工具', '个人中心'])
</script>

<template>
  <aside class="sidebar" :class="{ compact: props.compact }">
    <div class="nav-brand">
      <Brand />
      <button v-if="drawer" type="button" aria-label="收起导航" class="icon-btn ml-auto" @click="emit('close')"><X /></button>
    </div>
    <nav :aria-label="admin ? '管理导航' : '工作区导航'">
      <section v-for="(group, i) in groups" :key="i" class="nav-section">
        <h2 v-if="labels[i]" class="nav-label">{{ labels[i] }}</h2>
        <RouterLink v-for="item in group" :key="item.path" :to="item.path" :title="compact ? item.title : undefined"
          :aria-label="item.title" :aria-current="active === item.path ? 'page' : undefined"
          class="nav-link" :class="{ selected: active === item.path }" @click="emit('close')">
          <component :is="item.icon" aria-hidden="true" /><span>{{ item.title }}</span>
        </RouterLink>
      </section>
    </nav>
    <footer class="nav-end">
      <RouterLink v-if="workspace.admin" :to="admin ? '/dashboard' : '/admin'" class="nav-link"
        :title="admin ? '返回工作台' : '管理中心'" @click="emit('close')">
        <ArrowLeft v-if="admin" /><ShieldCheck v-else /><span>{{ admin ? '返回工作台' : '管理中心' }}</span>
      </RouterLink>
      <button type="button" class="nav-link" title="使用帮助" @click="emit('help')"><CircleHelp /><span>使用帮助</span></button>
    </footer>
  </aside>
</template>

<style scoped>
.sidebar { height: 100dvh; display: flex; flex-direction: column; background: white; border-right: 1px solid var(--border); }
.nav-brand { padding: 0 22px; min-height: var(--header); display: flex; align-items: center; gap: 10px; }
nav { display: flex; flex-direction: column; gap: 26px; flex: 1; overflow-y: auto; padding: 24px 15px 20px; scrollbar-width: thin; }
.nav-section { display: grid; gap: 5px; }
.nav-label { margin: 0 13px 5px; color: #8590a5; font-size: 12px; font-weight: 500; letter-spacing: .04em; }
.nav-link {
  display: flex; align-items: center; gap: 13px; padding: 0 15px; width: 100%; min-height: 43px;
  font-size: 14.5px; font-weight: 500; color: #455269; border-radius: 9px; white-space: nowrap;
}
.nav-link svg { width: 19px; height: 19px; color: #69778e; stroke-width: 1.75; }
.nav-link:hover { color: #222e46; background: #f7f8fc; }
.nav-link.selected { color: var(--primary); font-weight: 620; background: #eef0ff; }
.nav-link.selected svg { color: var(--primary); stroke-width: 2; }
.nav-end { display: grid; gap: 3px; padding: 13px 0 19px; margin: auto 15px 0; border-top: 1px solid var(--line); }
.nav-end .nav-link { min-height: 39px; font-size: 14px; color: #62718a; }
.compact .nav-link span, .compact .nav-label, .compact :deep(.product-brand strong), .compact :deep(.product-brand span) { display: none; }
.compact .nav-brand, .compact .nav-link { padding: 0; justify-content: center; }
.compact :deep(.product-brand img) { margin: 0; }
.compact nav { padding-inline: 12px; gap: 15px; }
.compact .nav-section + .nav-section { border-top: 1px solid var(--line); padding-top: 14px; }
@media (max-width: 1280px) {
  .nav-brand { padding-inline: 16px; }
  .nav-brand :deep(.product-brand span) { font-size: 14px; }
}
@media (max-height: 770px) {
  nav { padding-top: 14px; gap: 14px; }
  .nav-link { min-height: 39px; }
  .nav-end { padding-block: 10px; }
}
</style>
