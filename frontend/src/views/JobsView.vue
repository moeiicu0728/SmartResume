<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ArrowRight, Bookmark, BriefcaseBusiness, GraduationCap, MapPin, Plus, SearchX, Target } from '@lucide/vue'
import { useWorkspace } from '../stores/workspace'
import { useResumeContext } from '../composables/useResumeContext'
import { errorText, notify } from '../composables/feedback'
import { monthsLabel, queryString } from '../utils/format'
import type { Job } from '../types/platform'
import UiButton from '../components/ui/UiButton.vue'
import Pager from '../components/ui/Pager.vue'
import EmptyState from '../components/ui/EmptyState.vue'
import UiSelect from '../components/ui/UiSelect.vue'
import UiDialog from '../components/ui/UiDialog.vue'
import SearchBox from '../components/ui/SearchBox.vue'
import ResumeSelect from '../components/resume/ResumeSelect.vue'
import JobDetails from '../components/jobs/JobDetails.vue'
import CompanyMark from '../components/jobs/CompanyMark.vue'

import { mockMode } from '../services/platform'
import { rankJobs, type Ranking } from '../services/business'
const workspace = useWorkspace()
const route = useRoute()
const { selected, version, valid, resume } = useResumeContext()
const dialog = ref(false)
const detail = ref<Job>()
const keyword = ref(queryString(route.query.q))
const city = ref('')
const saved = ref(route.query.saved==='1')
const catalog = computed(() => workspace.data.jobs.filter(j => !j.private))
const cities = computed(() => [...new Set(catalog.value.map(j => j.city))])
const favorites = computed(() => workspace.data.favorites.filter(id => catalog.value.some(j => j.id === id)))
const page=ref(1)
const scores=ref<Ranking[]>()
const loading=ref(false)
const matchingJobs=computed(()=>{
  const needle=keyword.value.trim().toLowerCase()
  return catalog.value.filter(job=>(!city.value || job.city===city.value) && (!saved.value || favorites.value.includes(job.id))
    && [job.title,job.company,job.city,job.description,...job.skills,...job.bonus].join(' ').toLowerCase().includes(needle))
})
const batch=computed(()=>matchingJobs.value.slice(0,50))
const filterKey=computed(()=>[version.value?.id,...batch.value.map(j=>j.id+'@'+j.revision)].join('|'))
watch(filterKey,()=>{ scores.value=undefined })
watch([keyword,city,saved,scores,selected],()=>{page.value=1})
async function rank() {
  if(loading.value || !valid.value || !version.value || !batch.value.length) return
  const key=filterKey.value
  loading.value=true
  try {
    const rows=await rankJobs(selected.value,version.value.id,batch.value.map(j=>j.id))
    if (filterKey.value===key) scores.value=rows
  } catch(e) {notify(errorText(e),'error')}
  finally { loading.value=false }
}
const items = computed(() => {
  const index=new Map((scores.value||[]).map(r=>[r.job,r]))
  const initial=mockMode && valid.value ? workspace.recommendations(selected.value) : []
  const list=matchingJobs.value.map(job=>{
    const hit=index.get(job.id)
    const prev=initial.find(r=>r.job.id===job.id)
    return {job,score:hit?.total_score ?? prev?.score ?? null, matched:hit?.matched_skills || prev?.matched || []}
  })
  if (scores.value || initial.length) {
    list.sort((a,b)=>(b.score??-1)-(a.score??-1) || b.matched.length-a.matched.length ||
      a.job.id.localeCompare(b.job.id,undefined,{numeric:true}))
  }
  return list
})
function view(job: Job) {
  detail.value = job
  dialog.value = true
}
function matchPath(job: Job) {
  return valid.value || !mockMode ? { path: '/match', query: { job: job.id, resume: selected.value } } :
    { path: resume.value ? '/resumes/' + resume.value.id + '/edit' : '/resumes' }
}
async function toggle(job: Job) {
  try {
    await workspace.run({ type: 'favorite', jobId: job.id })
    notify(favorites.value.includes(job.id) ? '已收藏岗位' : '已取消收藏')
  } catch (e) { notify(errorText(e), 'error') }
}
function clear() {
  keyword.value = ''
  city.value = ''
  saved.value = false
}
</script>

<template>
  <div class="pile reveal">
    <div class="page-intro">
      <div><h2>发现适合你的岗位</h2><p>{{ !mockMode ? '浏览已发布岗位，按城市、技能或公司筛选。' : valid ? '根据简历中的技能与经历，按匹配度排序。' : '先浏览岗位，完成简历后可查看匹配度。' }}</p></div>
      <div class="actions">
        <ResumeSelect v-if="workspace.data.resumes.length" v-model="selected" :version-no="version?.no" />
        <RouterLink :to="{ path: '/match', query: { mode: 'custom', resume: selected || undefined } }" class="btn"><Plus />自定义岗位</RouterLink>
      </div>
    </div>
    <div class="spread job-filters">
      <div class="segmented">
        <button :aria-pressed="!saved" @click="saved = false">{{ mockMode ? '为你推荐' : '全部岗位' }}</button>
        <button :aria-pressed="saved" @click="saved = true">我的收藏 <span>{{ favorites.length }}</span></button>
      </div>
      <div class="inline">
        <SearchBox v-model="keyword" placeholder="搜索岗位、公司或技能" />
        <UiSelect v-model="city" label="工作城市"><option value="">全部城市</option>
          <option v-for="item in cities" :key="item">{{ item }}</option>
        </UiSelect>
      </div>
    </div>
    <div v-if="!mockMode && items.length" class="spread flex-wrap gap-3">
      <p class="helper">{{ valid ? (scores ? '共 '+scores.length+' 个岗位有明确评分依据，按匹配度排序。' : '按当前筛选计算前 '+batch.length+' 个岗位的匹配度，不写入历史。') : '保存简历内容后即可查看个性化推荐。' }}</p>
      <UiButton v-if="valid" variant="soft" :icon="Target" :busy="loading" @click="rank">{{ loading?'正在计算':scores?'重新推荐':'按简历推荐' }}</UiButton>
    </div>
    <div v-if="items.length" class="jobs-grid">
      <article v-for="item in items.slice((page-1)*12,page*12)" :key="item.job.id" class="card job-card">
        <div class="inline head">
          <CompanyMark :job="item.job" />
          <div class="grow min-w-0">
            <button class="job-title" @click="view(item.job)">{{ item.job.title }}</button>
            <p class="helper">{{ item.job.company }} · {{ item.job.industry }}</p>
          </div>
          <button class="icon-btn favorite" :aria-pressed="favorites.includes(item.job.id)"
            :aria-label="(favorites.includes(item.job.id) ? '取消收藏 ' : '收藏 ') + item.job.title" @click="toggle(item.job)">
            <Bookmark />
          </button>
        </div>
        <div class="actions meta">
          <strong>{{ item.job.salary }}</strong><span><MapPin />{{ item.job.city }}</span>
          <span><BriefcaseBusiness />{{ monthsLabel(item.job.experienceMonths) }}</span>
          <span><GraduationCap />{{ item.job.degree }}</span>
        </div>
        <div class="chips">
          <span v-for="skill in item.job.skills" :key="skill" class="tag" :class="{ 'tag-primary': item.matched.includes(skill) }">{{ skill }}</span>
        </div>
        <p v-if="!mockMode && item.score!==null" class="helper">{{ item.matched.length ? '已体现 '+item.matched.join('、') : '技能未体现或岗位未要求，请核对其他维度。' }}</p>
        <footer class="spread">
          <span v-if="item.score !== null" class="match-label"><strong>{{ item.score }}<small>%</small></strong> 匹配度</span>
          <span v-else class="helper">暂无匹配度</span>
          <div class="inline">
            <button class="text-btn subtle" @click="view(item.job)">岗位详情</button>
            <RouterLink class="btn btn-sm btn-soft" :to="matchPath(item.job)">{{ !mockMode ? '去匹配' : valid ? '去匹配' : '完善简历' }}<ArrowRight /></RouterLink>
          </div>
        </footer>
      </article>
    </div>
    <EmptyState v-else class="card" :icon="SearchX" :title="saved && !favorites.length ? '还没有收藏的岗位' : '没有符合条件的岗位'"
      text="试试其他关键词或城市，也可以选择更多岗位。"><UiButton @click="clear">查看全部岗位</UiButton></EmptyState>
    <Pager v-model="page" :total="items.length" :size="12"/>
    <UiDialog v-model="dialog" title="岗位详情" :width="570">
      <JobDetails v-if="detail" :job="detail" />
      <template v-if="detail" #footer>
        <UiButton :icon="Bookmark" @click="toggle(detail)">{{ favorites.includes(detail.id) ? '取消收藏' : '收藏岗位' }}</UiButton>
        <RouterLink :to="matchPath(detail)" class="btn btn-primary"><Target />{{ !mockMode ? '去匹配' : valid ? '去匹配' : '完善简历' }}</RouterLink>
      </template>
    </UiDialog>
  </div>
</template>

<style scoped>
.job-filters { gap: 14px; flex-wrap: wrap; }
.job-filters .inline { min-width: 0; }
.job-filters :deep(.search-box) { width: 255px; min-width: 0; }
.job-filters :deep(.select-box) { flex-shrink: 0; }
.segmented span { margin-left: 3px; font-size: 12px; }
.jobs-grid { display: grid; grid-template-columns: repeat(auto-fill,minmax(min(100%,412px),1fr)); gap: var(--gap); }
.job-card { display: flex; flex-direction: column; padding: 23px 23px 18px; gap: 17px; transition: transform .18s var(--ease), border-color .18s; }
.job-card:hover { border-color: #caccfb; transform: translateY(-2px); }
.head { gap: 13px; }
.head :deep(.company-mark) { width: 45px; height: 45px; border-radius: 13px; }
.job-title { text-align: left; font-size: 17px; font-weight: 640; }
.job-title:hover { color: var(--primary); }
.favorite { margin: -5px -6px 0 0; align-self: start; }
.favorite[aria-pressed=true] { color: var(--primary); }
.favorite[aria-pressed=true] svg { fill: #dfdeff; }
.meta { gap: 7px 14px; color: var(--muted); font-size: 13px; }
.meta strong { font-size: 16px; color: var(--ink); }
.meta span { display: inline-flex; align-items: center; gap: 4px; }
.meta svg { width: 14px; height: 14px; }
.chips .tag { padding: 3px 9px; }
footer { padding-top: 15px; border-top: 1px solid var(--line); margin-top: auto; flex-wrap: wrap; }
footer > .inline { gap: 16px; }
.match-label { font-size: 12px; color: var(--muted); }
.match-label strong { color: var(--primary); font-size: 22px; letter-spacing: -.4px; line-height: 1; margin-right: 2px; }
.match-label small { font-size: 14px; }
@media (max-width: 640px) {
  .page-intro .actions { width: 100%; }
  .page-intro :deep(.resume-select) { flex: 1 1 140px; min-width: 0; }
  .job-filters .inline { width: 100%; }
  .job-filters :deep(.search-box) { flex: 1; }
  .job-card { padding: 17px; gap: 14px; }
  .meta { gap: 5px 10px; }
  .meta strong { font-size: 15px; }
  .job-title { font-size: 16px; }
  footer > .inline { gap: 11px; }
}
</style>
