<script setup lang="ts">
import { computed, defineAsyncComponent, ref } from 'vue'
import { useRoute } from 'vue-router'
import { Activity, ArrowRight, ArrowUpRight, ChevronRight, Eye, Files, SearchX, Target, Users } from '@lucide/vue'
import { useWorkspace } from '../../stores/workspace'
import UiDialog from '../../components/ui/UiDialog.vue'
import SearchBox from '../../components/ui/SearchBox.vue'
import EmptyState from '../../components/ui/EmptyState.vue'

const ActivityChart = defineAsyncComponent(() => import('../../components/ui/ActivityChart.vue'))
const route = useRoute()
const workspace = useWorkspace()
const admin = computed(() => workspace.data.admin!)
const key = computed(() => route.path.split('/')[2] || '')
const table = computed(() => admin.value.tables[key.value || 'logs']!)
const icons = [Users, Files, Target, Activity]
const days = ref(7)
const keyword = ref('')
const rows = computed(() => table.value.rows.filter(row => row.join(' ').toLowerCase().includes(keyword.value.trim().toLowerCase())))
const dialog = ref(false)
const record = ref<string[]>([])
function view(row: string[]) {
  record.value = row
  dialog.value = true
}
function tag(value: string) {
  if (['超时','未连接','待更新'].includes(value)) return 'tag-warn'
  if (['已启用','就绪','正常','已发布','成功'].includes(value)) return 'tag-success'
  return ''
}
</script>

<template>
  <div class="pile reveal admin">
    <div class="page-intro">
      <div><h2>{{ key ? table.title : '平台概览' }}</h2>
        <p>{{ key ? table.description : '了解用户增长、分析任务与服务使用情况。' }}</p>
      </div>
      <span class="tag tag-warn"><Eye />Mock · 仅供预览</span>
    </div>
    <template v-if="!key">
      <div class="metrics">
        <article v-for="(metric,i) in admin.metrics" :key="metric.label" class="card">
          <div class="spread"><h3>{{ metric.label }}</h3><component :is="icons[i]" /></div>
          <strong class="numeric">{{ metric.value.toLocaleString() }}</strong>
          <p class="inline small muted">较上周 <span class="good inline"><ArrowUpRight />{{ metric.trend }}%</span></p>
        </article>
      </div>
      <section class="card padded">
        <div class="card-top"><h3 class="section-title">使用趋势</h3>
          <div class="segmented">
            <button v-for="count in [7,14]" :key="count" :aria-pressed="days === count" @click="days = count">近 {{ count }} 天</button>
          </div>
        </div>
        <div class="legend inline"><span>分析报告</span><span>新增用户</span></div>
        <ActivityChart :items="admin.visits.slice(-days)" />
      </section>
    </template>
    <section class="card padded admin-list">
      <div class="card-top">
        <h3 class="section-title">{{ key ? '全部记录' : '近期 AI 调用' }} <span class="muted small">{{ rows.length }}</span></h3>
        <SearchBox v-if="key" v-model="keyword" placeholder="搜索当前列表" />
        <RouterLink v-else to="/admin/logs" class="text-btn subtle">查看日志<ArrowRight /></RouterLink>
      </div>
      <table v-if="rows.length">
        <thead><tr><th v-for="name in table.columns" :key="name">{{ name }}</th><th>操作</th></tr></thead>
        <tbody>
          <tr v-for="(row,n) in rows" :key="n">
            <td v-for="(item,i) in row" :key="i" :data-label="table.columns[i]">
              <span v-if="i === row.length - 1" class="tag" :class="tag(item)">{{ item }}</span>
              <span v-else>{{ item }}</span>
            </td>
            <td><button class="text-btn" :aria-label="'查看详情 · ' + row[0]" @click="view(row)">详情<ChevronRight /></button></td>
          </tr>
        </tbody>
      </table>
      <EmptyState v-else :icon="SearchX" title="没有找到符合条件的记录"><button class="btn" @click="keyword = ''">清空搜索</button></EmptyState>
    </section>
    <UiDialog v-model="dialog" :title="table.title + ' · 详情'">
      <dl>
        <div v-for="(item,index) in record" :key="index" class="spread">
          <dt class="muted">{{ table.columns[index] }}</dt><dd>{{ item }}</dd>
        </div>
      </dl>
      <p class="helper mt-4">当前列表使用独立的演示数据，暂未开放管理操作。</p>
    </UiDialog>
  </div>
</template>

<style scoped>
.metrics { display: grid; grid-template-columns: repeat(4,minmax(0,1fr)); gap: var(--gap); }
.metrics article { padding: 19px 22px; }
.metrics h3 { font-size: 14px; color: var(--soft-ink); font-weight: 500; }
.metrics .spread svg { color: var(--primary); }
.metrics strong { font-size: 29px; font-weight: 660; display: block; line-height: 1.45; margin-block: 7px; }
.metrics span { gap: 2px; }
.metrics span svg { width: 15px; }
.legend { gap: 20px; font-size: 12px; color: var(--muted); margin-bottom: 9px; }
.legend span::before { content: ""; width: 9px; height: 9px; border-radius: 3px; background: var(--primary); display: inline-block; margin-right: 7px; }
.legend span + span::before { background: #11a786; }
.section-title .small { margin-left: 7px; font-weight: 450; }
table { width: 100%; text-align: left; color: var(--soft-ink); table-layout: fixed; }
th { font-weight: 540; background: var(--page); color: var(--muted); font-size: 13px; }
th, td { padding: 13px 14px; }
th:first-child { border-radius: 9px 0 0 9px; }
th:last-child { border-radius: 0 9px 9px 0; }
th:last-child, td:last-child { width: 90px; text-align: right; }
th:nth-child(2) { width: 31%; }
th:nth-child(4) { width: 16%; }
td:first-child { color: var(--ink); font-weight: 530; }
tr + tr { border-top: 1px solid var(--line); }
tbody tr:hover { background: #fafbff; }
dl .spread { padding: 12px 0; border-bottom: 1px solid var(--line); align-items: flex-start; }
dt { flex-shrink: 0; }
dd { text-align: right; }
@media (max-width: 1050px) {
  .metrics article { padding: 14px; }
  .metrics .inline { gap: 3px; }
}
@media (max-width: 760px) {
  .metrics { grid-template-columns: repeat(2,minmax(0,1fr)); }
  .metrics h3 { font-size: 13px; }
  .metrics strong { font-size: 24px; margin-block: 5px; }
  .admin-list .card-top { flex-wrap: wrap; }
  .card-top :deep(.search-box) { width: 100%; }
  thead { display: none; }
  table, tbody, tr { display: block; }
  tr { padding-block: 10px; }
  td { display: flex; padding: 5px 0; line-height: 1.7; gap: 12px; text-align: right; justify-content: space-between; }
  td::before { content: attr(data-label); color: var(--muted); flex-shrink: 0; }
  td:last-child { width: 100%; }
}
</style>
