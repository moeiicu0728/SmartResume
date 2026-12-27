<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ChevronRight, History, ScanText, Target, Trash2, WandSparkles } from '@lucide/vue'
import { useWorkspace } from '../stores/workspace'
import { formatDate, queryString, reportPath } from '../utils/format'
import { confirmAction, errorText, notify } from '../composables/feedback'
import type { Report } from '../types/platform'
import SearchBox from '../components/ui/SearchBox.vue'
import EmptyState from '../components/ui/EmptyState.vue'
import Pager from '../components/ui/Pager.vue'
import UiSelect from '../components/ui/UiSelect.vue'

const route = useRoute()
const router = useRouter()
const workspace = useWorkspace()
const filters = {
  DIAGNOSIS: { title: '简历诊断', icon: ScanText, color: '#4262dd' },
  POLISH: { title: '简历润色', icon: WandSparkles, color: '#8652e5' },
  MATCH: { title: '岗位匹配', icon: Target, color: '#008878' },
}
const active = computed(() => {
  const type = queryString(route.query.type)
  return Object.hasOwn(filters, type) ? type : ''
})
const keyword = ref('')
const selected = ref('')
const page=ref(1)
const since=ref('')
const until=ref('')
watch([since,until,selected,active,keyword],()=>{page.value=1})
function clear(){
  since.value=until.value=keyword.value=selected.value=''
  filterBy()
}
const resumes = computed(() => Array.from(new Map(workspace.data.reports.map(r => [r.resumeId, r.resumeTitle]))))
const items = computed(() => workspace.data.reports.filter(r => {
  const search = [r.resumeTitle, filters[r.type].title, r.type !== 'DIAGNOSIS' ? r.job?.company : '',
    r.type !== 'DIAGNOSIS' ? r.job?.title : ''].join(' ').toLowerCase()
  const created=new Date(r.createdAt)
  const day=[created.getFullYear(), String(created.getMonth()+1).padStart(2,'0'), String(created.getDate()).padStart(2,'0')].join('-')
  return (!since.value || day>=since.value) && (!until.value || day<=until.value)
    && (!active.value || r.type === active.value) && (!selected.value || selected.value === r.resumeId)
    && search.includes(keyword.value.trim().toLowerCase())
}))
function filterBy(type?: string) {
  router.replace({ path: '/history', query: { type } })
}
async function remove(r: Report) {
  if (!await confirmAction('删除这条分析记录？', '该报告及相关通知将从当前账号移除，已保存的简历版本不受影响。', '删除记录', true)) return
  try {
    await workspace.run({ type: 'deleteReport', id: r.id })
    if (selected.value && !resumes.value.some(([id]) => id === selected.value)) selected.value = ''
    notify('已删除分析记录')
  } catch (e) { notify(errorText(e), 'error') }
}
</script>

<template>
  <div class="pile reveal">
    <div class="page-intro">
      <div><h2>分析记录</h2><p>回顾每份简历的诊断、润色与匹配结果。</p></div>
      <SearchBox v-model="keyword" placeholder="搜索简历、岗位或公司" />
    </div>
    <section class="card records">
      <div class="filter-row spread">
        <div class="tabs">
          <button :aria-pressed="!active" @click="filterBy()">全部记录</button>
          <button v-for="(filter,key) in filters" :key="key" :aria-pressed="active === key" @click="filterBy(key)">{{ filter.title }}</button>
        </div>
        <UiSelect v-model="selected" label="按简历筛选"><option value="">全部简历</option>
          <option v-for="[id,title] in resumes" :key="id" :value="id">{{ title }}</option>
        </UiSelect>
      </div>
      <div class="actions dates">
        <label class="field">起始日期<input class="control" type="date" v-model="since" :max="until||undefined"/></label>
        <label class="field">结束日期<input class="control" type="date" v-model="until" :min="since||undefined"/></label>
        <span class="helper">共 {{ items.length }} 条</span>
        <button class="text-btn" v-if="keyword || selected || active || since || until" @click="clear">重置筛选</button>
      </div>
      <article v-for="report in items.slice((page-1)*10,page*10)" :key="report.id" class="record inline">
        <RouterLink :to="reportPath(report)" class="report-link">
          <span class="icon-block" :style="{ '--tone': filters[report.type].color }"><component :is="filters[report.type].icon" /></span>
          <div class="subject">
            <h3>{{ filters[report.type].title }}<span v-if="report.type !== 'DIAGNOSIS' && report.job"> · {{ report.job.title }}</span></h3>
            <p class="helper">{{ report.resumeTitle }} · V{{ report.versionNo }}
              <template v-if="report.type !== 'DIAGNOSIS' && report.job"> · {{ report.job.company }}</template>
            </p>
          </div>
          <span v-if="report.type === 'POLISH'" class="tag">{{ report.changes.length }} 处建议</span>
          <span v-else class="tag" :class="report.type === 'MATCH' ? 'tag-success' : 'tag-primary'">
            {{ report.type === 'MATCH' ? '匹配度 ' + report.score + '%' : '诊断 ' + report.score + ' 分' }}
          </span>
          <time :datetime="report.createdAt" class="small muted numeric">{{ formatDate(report.createdAt) }}</time>
          <ChevronRight class="muted" />
        </RouterLink>
        <button class="icon-btn delete" :aria-label="'删除记录 · ' + filters[report.type].title + ' · ' + report.resumeTitle" @click="remove(report)"><Trash2 /></button>
      </article>
      <EmptyState v-if="!items.length" :icon="History" title="暂无对应记录" text="换个筛选条件，或完成一次新的简历分析。">
        <button v-if="keyword || selected || active || since || until" class="btn" @click="clear">清除条件</button>
        <RouterLink class="btn btn-primary" to="/match">前往匹配</RouterLink>
      </EmptyState>
      <Pager v-model="page" :total="items.length" :size="10"/>
    </section>
  </div>
</template>

<style scoped>
.dates { padding:16px 0;border-bottom:1px solid var(--line);align-items:flex-end }
.dates .field {flex:1 1 135px;max-width:185px}
.dates .helper,.dates button{padding-bottom:7px}
.records { padding: 9px 24px; }
.filter-row { border-bottom: 1px solid var(--border); }
.filter-row :deep(.select-box) { max-width: min(33%,265px); }
.tabs { border-bottom: 0; }
.tabs button { padding-block: 18px; }
.record + .record { border-top: 1px solid var(--line); }
.record .report-link { flex: 1; min-width: 0; display: grid; grid-template-columns: auto minmax(0,1fr) 120px 146px auto; gap: 18px; align-items: center; padding: 22px 0; }
.subject h3 { font-size: 15px; font-weight: 600; margin-bottom: 3px; }
.report-link:hover h3, .report-link:hover > svg { color: var(--primary); }
.record .tag { justify-self: start; }
.record time { text-align: right; }
.delete:hover { background: var(--danger-bg); color: var(--danger); }
.delete svg { width: 16px; }
@media (max-width: 910px) {
  .record .report-link { grid-template-columns: auto minmax(0,1fr) auto; gap: 8px 14px; }
  .report-link > svg { display: none; }
  .record time { grid-column: 2; text-align: left; }
}
@media (max-width: 720px) {
  .records { padding: 0 16px; }
  .filter-row { flex-direction: column; align-items: stretch; border-bottom: 1px solid var(--line); padding-bottom: 13px; }
  .filter-row :deep(.select-box) { max-width: none; }
  .tabs { gap: 19px; font-size: 13px; border-bottom: 1px solid var(--line); }
  .tabs button { padding-block: 15px; }
  .record .report-link { grid-template-columns: auto 1fr; padding-block: 17px; }
  .record .icon-block { display: none; }
  .subject { grid-column: 1/-1; }
  .record time { font-size: 11px; }
  .page-intro :deep(.search-box) { width: 100%; }
}
</style>
