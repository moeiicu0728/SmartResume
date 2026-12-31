<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { CheckCircle2, Circle, FileSearch, History, Info, Target, ArrowRight, ListFilter, FilePenLine } from '@lucide/vue'
import { useWorkspace } from '../stores/workspace'
import { useResumeContext } from '../composables/useResumeContext'
import { confirmAction, notify, errorText } from '../composables/feedback'
import { queryString, targetOf } from '../utils/format'
import type { MatchReport } from '../types/platform'
import ResumeSelect from '../components/resume/ResumeSelect.vue'
import ResumeEmpty from '../components/resume/ResumeEmpty.vue'
import UiButton from '../components/ui/UiButton.vue'
import SearchBox from '../components/ui/SearchBox.vue'
import EmptyState from '../components/ui/EmptyState.vue'
import CompanyMark from '../components/jobs/CompanyMark.vue'
import JobDetails from '../components/jobs/JobDetails.vue'

import { mockMode } from '../services/platform'
const route = useRoute()
const router = useRouter()
const workspace = useWorkspace()
const { selected, resume, version, missing, old, valid, selectLatest } = useResumeContext()
const editing = ref<{jobId:string; revision:number}>()
function form(edit = false) {
  const job = edit ? chosen.value : undefined
  editing.value = job?.revision ? {jobId:job.id, revision:job.revision} : undefined
  title.value = job?.title || ''
  company.value = job?.company || ''
  description.value = job?.description || ''
  custom.value = true
}
async function remove() {
  const j = chosen.value
  if (!j?.revision || !await confirmAction('移除私人岗位？',j.title,'确认移除',true)) return
  try {
    await workspace.run({type:'removeJob',jobId:j.id,revision:j.revision})
    await router.replace('/match')
    notify('岗位已移除')
  } catch (e) { notify(errorText(e),'error') }
}
const custom = ref(route.query.mode === 'custom')
const keyword = ref('')
const busy = ref(false)
const title = ref('')
const company = ref('')
const description = ref('')
const recommended = computed(() => resume.value && valid.value ? workspace.recommendations(selected.value).filter(row=>row.job.bossKey) : [])
const jobs = computed(() => {
  const all = workspace.data.jobs.filter(j=>j.private || j.bossKey)
  const priority = new Set(recommended.value.map(r=>r.job.id))
  const list = [...all.filter(j=>j.private), ...recommended.value.map(r=>r.job), ...all.filter(j=>!j.private && !priority.has(j.id))]
  const text = keyword.value.trim().toLowerCase()
  return list.filter(j => [j.title,j.company,j.city,...j.skills].join(' ').toLowerCase().includes(text))
})
const jobId = computed(() => queryString(route.query.job))
const chosen = computed(() => jobId.value ? workspace.data.jobs.find(j => j.id === jobId.value) : jobs.value[0])
const previous = computed(() => workspace.data.reports.find((r): r is MatchReport =>
  r.type === 'MATCH' && r.versionId === version.value?.id && r.job.id === chosen.value?.id))
const canStart = computed(() => custom.value ? !!title.value.trim() && !!description.value.trim() : !!chosen.value)

function choose(id: string) {
  return router.replace({ path: '/match', query: { resume: selected.value, job: id } })
}
async function run() {
  if (busy.value || !canStart.value) return
  const origin = route.fullPath
  busy.value = true
  try {
    const id = custom.value ? await workspace.run({
      type: 'newJob', ...editing.value, title: title.value, company: company.value, description: description.value,
    }) : chosen.value?.id
    if (!id) throw new Error('请选择目标岗位')
    if (!mockMode && custom.value) {
      custom.value = false
      title.value = company.value = description.value = ''
      await choose(id)
      notify('私人岗位已保存')
      return
    }
    if (!resume.value || !version.value) return
    const target = targetOf(resume.value, version.value)
    const reportId = await workspace.run({ type: 'match', jobId: id, ...target })
    if (route.fullPath === origin) await router.push('/reports/' + reportId)
  } catch (e) { notify(errorText(e), 'error') }
  finally { busy.value = false }
}
</script>

<template>
  <div class="pile reveal">
    <div class="page-intro">
      <div><h2>选择目标岗位</h2><p>对照岗位要求，看看你的简历有哪些优势和差距。</p></div>
      <RouterLink to="/history?type=MATCH" class="text-btn subtle"><History />匹配记录</RouterLink>
    </div>
    <EmptyState v-if="missing" class="card" title="未找到指定的简历版本">
      <UiButton @click="selectLatest">重新选择</UiButton>
    </EmptyState>
    <template v-else>
      <section v-if="resume" class="card source actions">
        <h3 class="strong">用于匹配的简历</h3><ResumeSelect v-model="selected" :version-no="version?.no" :disabled="busy" />
        <RouterLink class="text-btn" :to="'/resumes/' + selected + '/edit'">编辑简历<ArrowRight /></RouterLink>
      </section>
      <ResumeEmpty v-if="mockMode && !valid" :resume="resume" />
      <div v-else-if="!custom && resume && old" class="notice warn spread">当前选中历史版本，请切换到最新版本分析。<button class="text-btn" @click="selectLatest">切换版本</button></div>
      <div v-else class="match-layout" :class="{ custom }">
        <section class="card padded choose-area">
          <div class="tabs">
            <button :aria-pressed="!custom" :disabled="busy" @click="custom = false"><ListFilter />从岗位库选择</button>
            <button :aria-pressed="custom" :disabled="busy" @click="form()"><FilePenLine />粘贴岗位 JD</button>
          </div>
          <div v-if="custom" class="custom-form stack">
            <div class="form-grid">
              <label class="field">岗位名称 *<input v-model="title" class="control" placeholder="填写岗位名称" maxlength="128" :disabled="busy" /></label>
              <label class="field">公司名称（选填）<input v-model="company" class="control" placeholder="填写公司名称" maxlength="128" :disabled="busy" /></label>
            </div>
            <label class="field"><span class="spread">岗位描述 * <small class="muted">{{ description.length }} / 20000</small></span>
              <textarea v-model="description" class="control" rows="11" maxlength="20000" :disabled="busy"
                placeholder="粘贴岗位职责、任职要求和加分项。请勿填写真实个人信息或公司保密信息。"></textarea>
            </label>
          </div>
          <template v-else>
            <SearchBox v-model="keyword" placeholder="搜索岗位、公司、城市或技能" />
            <div class="job-list">
              <button v-for="job in jobs" :key="job.id" class="job-option inline" :disabled="busy"
                :aria-pressed="chosen?.id === job.id" @click="choose(job.id)">
                <CompanyMark :job="job" />
                <div class="min-w-0 grow"><span class="block strong truncate">{{ job.title }}</span>
                  <p class="helper truncate">{{ job.company }} · {{ job.private ? '自定义' : job.city + ' · ' + job.salary }}</p>
                </div>
                <CheckCircle2 v-if="chosen?.id === job.id" class="tint" /><Circle v-else class="unchecked" />
              </button>
              <EmptyState v-if="!jobs.length" title="没有找到相关岗位" :icon="FileSearch">
                <UiButton @click="form()">粘贴自定义 JD</UiButton>
              </EmptyState>
            </div>
          </template>
        </section>
        <section class="card padded review">
          <div v-if="custom" class="stack">
            <span class="icon-block"><Target /></span>
            <h3 class="section-title">自定义岗位分析</h3>
            <p class="helper">保存的岗位描述仅当前账号可见。</p>
            <div v-if="mockMode" class="notice"><Info /><span>Mock 模式仅提取部分关键词、学历和年限，未注明的条件将跳过评分。</span></div>
          </div>
          <JobDetails v-else-if="chosen" :job="chosen" />
          <EmptyState v-else title="请选择一个岗位" :icon="Target" text="从列表选择，或直接粘贴岗位要求。" />
          <div class="run-box stack">
            <div v-if="!mockMode && !custom && chosen" class="actions">
              <RouterLink class="btn btn-soft" :to="{path:'/tracking',query:{job:chosen.id,version:version?.id}}">跟进岗位</RouterLink>
              <UiButton v-if="chosen.private" @click="form(true)">编辑私人岗位</UiButton>
              <UiButton v-if="chosen.private" @click="remove">移除</UiButton>
            </div>
            <p v-if="!mockMode && !custom" class="helper">匹配使用本地向量模型，按岗位明确要求计算五维得分，同时提供关键词和语义基线。</p>
            <RouterLink v-if="!custom && !valid" class="btn btn-primary" :to="resume ? '/resumes/'+selected+'/edit' : '/resumes'">先完善简历</RouterLink>
            <UiButton v-else :busy="busy" variant="primary" size="lg" :icon="Target" :disabled="!canStart" @click="run">
              {{ !mockMode && custom ? '保存私人岗位' : busy ? '正在匹配…' : '开始匹配分析' }}
            </UiButton>
            <RouterLink v-if="previous && !custom" class="text-btn" :to="'/reports/' + previous.id">查看上次分析报告<ArrowRight /></RouterLink>
          </div>
        </section>
      </div>
    </template>
  </div>
</template>

<style scoped>
.source { padding: 17px 23px; gap: 16px; }
.source a { margin-left: auto; }
.match-layout { display: grid; grid-template-columns: minmax(335px, .9fr) minmax(0,1.15fr); gap: var(--gap); align-items: start; }
.match-layout.custom { grid-template-columns: minmax(0,1.6fr) minmax(290px, .85fr); }
.choose-area .tabs { margin: -9px 0 17px; gap: 24px; }
.tabs button { display: inline-flex; gap: 7px; align-items: center; }
.tabs svg { width: 16px; }
.job-list { display: grid; grid-template-columns: minmax(0,1fr); gap: 5px; max-height: clamp(318px, 46vh, 585px); overflow-y: auto; margin: 13px -7px 0; padding: 0 5px 0 1px; }
.job-option { padding: 13px; gap: 13px; border-radius: 11px; border: 1px solid transparent; text-align: left; }
.job-option:hover { background: var(--page); }
.job-option[aria-pressed=true] { border-color: #b6b8fe; background: #f5f5ff; }
.unchecked { color: #d6dce8; }
.review { display: flex; flex-direction: column; gap: 30px; }
.run-box { margin-top: auto; border-top: 1px solid var(--line); padding-top: 21px; gap: 10px; }
@media (max-width: 850px) {
  .match-layout, .match-layout.custom { grid-template-columns: minmax(0,1fr); }
  .job-list { max-height: 265px; }
}
@media (max-width: 640px) {
  .source { padding: 15px 17px; gap: 9px; }
  .source :deep(.resume-select) { order: 3; }
  .choose-area .tabs { gap: 17px; }
  .job-list { max-height: 214px; }
  .job-option { padding: 10px; gap: 10px; }
  .review { gap: 20px; }
}
</style>
