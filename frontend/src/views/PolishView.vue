<script setup lang="ts">
import ReportAdvice from '../components/resume/ReportAdvice.vue'
import { computed, onMounted, ref, watch } from 'vue'
import { onBeforeRouteLeave, onBeforeRouteUpdate, useRoute, useRouter } from 'vue-router'
import { CheckCheck, FileText, Save, Sparkles, WandSparkles, BriefcaseBusiness, History } from '@lucide/vue'
import { useWorkspace } from '../stores/workspace'
import { useResumeContext } from '../composables/useResumeContext'
import { confirmAction, errorText, notify } from '../composables/feedback'
import { dateRange, queryString, scopeOptions, styleOptions, targetOf } from '../utils/format'
import type { PolishReport } from '../types/platform'
import UiButton from '../components/ui/UiButton.vue'
import UiSelect from '../components/ui/UiSelect.vue'
import EmptyState from '../components/ui/EmptyState.vue'
import ResumeEmpty from '../components/resume/ResumeEmpty.vue'
import ResumeSelect from '../components/resume/ResumeSelect.vue'
import RevisionPair from '../components/resume/RevisionPair.vue'

import { mockMode } from '../services/platform'
const scopes=mockMode ? scopeOptions : scopeOptions.map(v=>v==='实习经历'?'工作与实习':v)
const workspace = useWorkspace()
const router = useRouter()
const route = useRoute()
const { selected, resume, version, old, missing, valid, pinned, selectLatest } = useResumeContext('POLISH')
const busy = ref(false)
const saving = ref(false)
const changesOnly = ref(false)
const style = ref(workspace.data.preferences.writingStyle)
const scope = ref(scopeOptions[0]!)
const job = computed(() => pinned.value?.type === 'POLISH' ? pinned.value.job :
  workspace.data.jobs.find(j => j.id === queryString(route.query.job)))
const unknownJob = computed(() => !!route.query.job && !job.value)
const report = computed(() => pinned.value?.type === 'POLISH' ? pinned.value :
  workspace.data.reports.find((r): r is PolishReport => r.type === 'POLISH' && r.versionId === version.value?.id
    && r.job?.id === job.value?.id && r.scope === scopeOptions[0] && r.style === workspace.data.preferences.writingStyle))
const choices = ref<Record<string, 'accept' | 'reject'>>({})
const accepted = computed(() => Object.keys(choices.value).filter(id => choices.value[id] === 'accept'))
const pending = computed(() => (report.value?.changes.length || 0) - Object.keys(choices.value).length)
const rows = computed(() => {
  if (!version.value || !report.value) return []
  const c = version.value.content
  const row = (id: string, title: string, text: string, detail = '') => ({
    id, title, text, detail, change: report.value!.changes.find(item => item.id === id),
  })
  const entries = (key: 'projects' | 'experiences', label: string) => c[key].map(e =>
    row(key + '/' + e.id, label + ' · ' + e.title, e.description, [e.subtitle, dateRange(e.from, e.to)].filter(Boolean).join('   /   ')))
  return [
    row('basics', c.basics.name, [c.basics.city, c.basics.email, c.basics.phone].filter(Boolean).join('  ·  '), c.basics.role),
    row('summary', '个人简介', c.basics.summary),
    row('focus', '技能摘要', ''),
    row('education', '教育背景', [c.education.school, c.education.major, c.education.degree].filter(Boolean).join(' · '),
      dateRange(c.education.from, c.education.to)),
    ...entries('experiences', '工作与实习'), ...entries('projects', '项目经历'),
    row('skills', '专业技能', c.skills.join('、')),
  ].filter(r => r.change || (!changesOnly.value && (r.text || r.detail)))
})
watch(() => report.value?.id, () => {
  choices.value = {}
  style.value = report.value?.style || workspace.data.preferences.writingStyle
  scope.value = report.value?.scope || scopeOptions[0]!
  changesOnly.value = false
}, { immediate: true })

function decide(id: string, value?: 'accept' | 'reject') {
  if (value) choices.value[id] = value
  else delete choices.value[id]
}
function acceptAll() {
  for (const item of report.value?.changes || []) choices.value[item.id] ??= 'accept'
}
async function permitLeave() {
  if (saving.value) return false
  return !Object.keys(choices.value).length || await confirmAction('放弃本次选择？', '尚未保存的接受和拒绝记录将丢失，原始简历不受影响。', '放弃选择', true)
}
onBeforeRouteUpdate(permitLeave)
onBeforeRouteLeave(permitLeave)

async function generate() {
  if (busy.value || !valid.value || !resume.value || !version.value || old.value || unknownJob.value) return
  if (!await permitLeave()) return
  const url = route.fullPath
  busy.value = true
  try {
    const id = await workspace.run({ type: 'polish', ...targetOf(resume.value, version.value), style: style.value, scope: scope.value, jobId: job.value?.id })
    if (route.fullPath !== url) return
    choices.value = {}
    await router.replace({ path: '/polish', query: { report: id, job: job.value?.id } })
    if (report.value?.changes.length) notify('已生成润色建议，请逐条核对')
    else notify('没有可安全采纳的修改，原文已保留','info')
  } catch (e) { notify(errorText(e), 'error') }
  finally { busy.value = false }
}
onMounted(() => { if (route.query.auto === '1' && !pinned.value) void generate() })

async function save() {
  if (old.value || saving.value || !report.value || !accepted.value.length) return
  if (!await confirmAction('保存为新版本？', '将写入已接受的 ' + accepted.value.length + ' 处修改，其他段落保留原文。请确认所有表述都符合实际经历。', '确认保存')) return
  saving.value = true
  try {
    const id = await workspace.run({ type: 'apply', reportId: report.value.id, accepted: accepted.value })
    choices.value = {}
    saving.value = false
    await router.push('/resumes/' + id + '/edit')
    notify('已保存为新版本，原版可在历史版本中查看')
  } catch (e) { notify(errorText(e), 'error') }
  finally { saving.value = false }
}
</script>

<template>
  <div class="pile reveal polish">
    <div class="page-intro">
      <div><h2>简历润色</h2><p>对照原文逐条核实，只采纳适合你的修改。</p></div>
      <RouterLink class="text-btn subtle" to="/history?type=POLISH"><History />润色记录</RouterLink>
    </div>
    <EmptyState v-if="missing || unknownJob" class="card" title="找不到指定的简历、岗位或记录">
      <RouterLink class="btn" to="/polish">返回简历润色</RouterLink>
    </EmptyState>
    <template v-else-if="resume && version">
      <div class="card padded setup stack">
        <div v-if="job" class="job-line inline">
          <BriefcaseBusiness /><span>针对 <strong>{{ job.company }} · {{ job.title }}</strong> 润色</span>
          <RouterLink class="text-btn" :to="{ path: '/polish', query: { resume: selected } }">取消针对性</RouterLink>
        </div>
        <div class="settings-row">
          <div class="field"><span>待润色简历</span><ResumeSelect v-model="selected" :version-no="version.no" :disabled="busy || saving" /></div>
          <label class="field">润色范围<UiSelect v-model="scope" label="润色范围" :disabled="busy || old">
            <option v-for="item in scopes" :key="item">{{ item }}</option>
          </UiSelect></label>
          <label class="field">表达风格<UiSelect v-model="style" label="表达风格" :disabled="busy || old">
            <option v-for="item in styleOptions" :key="item">{{ item }}</option>
          </UiSelect></label>
          <UiButton variant="primary" :busy="busy" :disabled="old || !valid || saving" :icon="WandSparkles" @click="generate">
            {{ busy ? '正在润色' : report ? '重新润色' : '开始润色' }}
          </UiButton>
        </div>
      </div>
      <div v-if="old" class="notice warn spread"><span>此处为历史版本 V{{ version.no }}，仅供核对。</span>
        <button class="text-btn" @click="selectLatest">使用最新版本</button>
      </div>
      <ResumeEmpty v-if="!valid" :resume="resume" />
      <EmptyState v-else-if="!report || busy" class="card" :icon="Sparkles"
        :title="busy ? '正在分析简历内容…' : '准备好后，点击上方开始润色'"
        :text="mockMode ? 'Mock 模式只演示本地精简措辞和技能重排。' : '本地工具核对原句、数字、技能和岗位证据。不会发送正文到外部模型，确认后才会另存新版本。'" />
      <EmptyState v-else-if="!report.changes.length" class="card" :icon="CheckCheck" title="本次没有建议改动"
        :text="report.warnings?.[0] || '当前范围内未找到适合调整的表达，可以更换范围或直接编辑简历。'">
        <RouterLink :to="'/resumes/' + selected + '/edit'" class="btn">查看简历</RouterLink>
      </EmptyState>
      <template v-else>
        <div v-if="report.verified" class="card padded">
          <strong class="good">逐句核验通过</strong>
          <span class="helper"> · 已复查原句、数字及技能，请再次核对实际经历。</span>
          <p v-if="report.matched?.length" class="helper mt-2">岗位已体现技能 · {{ report.matched.join('、') }}</p>
          <details v-if="report.warnings?.length || report.citations?.length" class="mt-2 helper">
            <summary class="cursor-pointer">查看保留原文的原因与知识参考</summary>
            <p v-for="(note,i) in report.warnings" :key="i">{{ note }}</p>
            <p v-for="source in report.citations" :key="source.chunkId">《{{ source.title }}》{{ source.locator }} · {{ source.text }}</p>
          </details>
        </div>
        <section class="card compare">
          <div class="review-header">
            <div class="spread toolbar">
              <div class="spread summary">
                <div><h3 class="section-title">{{ report.changes.length }} 处润色建议</h3>
                  <p class="helper">{{ report.scope }} · {{ report.style }}</p>
                </div>
                <div class="segmented">
                  <button :aria-pressed="!changesOnly" @click="changesOnly = false">完整简历</button>
                  <button :aria-pressed="changesOnly" @click="changesOnly = true">仅看改动</button>
                </div>
              </div>
              <div v-if="!old" class="action-bar inline">
                <p aria-live="polite">已接受 <strong class="tint">{{ accepted.length }}</strong> 处<span class="muted"> · 待处理 {{ pending }} 处</span></p>
                <UiButton :disabled="!pending || saving" :icon="CheckCheck" @click="acceptAll">{{ pending === report.changes.length ? '全部接受' : '接受剩余' }}</UiButton>
                <UiButton variant="primary" :busy="saving" :disabled="!accepted.length || busy" :icon="Save" @click="save">保存为新版本</UiButton>
              </div>
            </div>
            <p v-if="style !== report.style || scope !== report.scope" class="notice">当前展示上一次的结果，点击「重新润色」应用新选项。</p>
            <header class="pair-head">
            <h3><FileText />原始简历 <span class="tag">V{{ version.no }}</span></h3>
            <h3 class="tint"><Sparkles />AI 润色结果
              <span class="legend"><span>新增</span><span>删除</span><span>修改</span></span>
            </h3>
            </header>
          </div>
          <RevisionPair v-for="row in rows" :key="row.id" v-bind="row" :readonly="old || saving || busy"
            :decision="choices[row.id]" @decide="value => decide(row.id, value)" />
        </section>
      </template>
      <ReportAdvice v-if="report && !mockMode" :key="report.id" :id="report.id" type="POLISH" />
    </template>
    <section v-else-if="pinned?.type === 'POLISH'" class="pile">
      <p class="notice warn">原简历「{{ pinned.resumeTitle }} · V{{ pinned.versionNo }}」已移除，只能查看历史建议。</p>
      <div v-if="pinned.changes.length" class="card compare">
        <header class="pair-head"><h3>原始简历</h3><h3 class="tint">AI 润色结果</h3></header>
        <RevisionPair v-for="change in pinned.changes" :key="change.id" :change="change"
          :title="change.label" :text="change.before" readonly />
      </div>
      <EmptyState v-else title="这次润色没有建议改动" class="card" />
    </section>
    <ResumeEmpty v-else />
  </div>
</template>

<style scoped>
.settings-row { display: grid; grid-template-columns: minmax(0,1.7fr) repeat(2,minmax(130px,1fr)) auto; gap: 16px; align-items: end; }
.settings-row :deep(.select-box) { min-width: 0; max-width: 100%; width: 100%; }
.settings-row :deep(.select-box select) { height: 40px; }
.job-line { gap: 8px; font-size: 13px; align-items: center; padding-bottom: 14px; border-bottom: 1px solid var(--line); color: var(--soft-ink); }
.job-line > svg { color: var(--primary); }
.job-line a { margin-left: auto; }
.summary { gap: 23px; }
.summary .helper { font-size: 12px; margin-top: 2px; }
.review-header { position: sticky; top: var(--header); z-index: 3; background: white; box-shadow: 0 1px var(--line), 0 4px 15px #1c215605; border-radius: var(--radius) var(--radius) 0 0; }
.toolbar { padding: 15px 23px; }
.action-bar { font-size: 13px; }
.action-bar > p { margin-right: 6px; }
.pair-head { display: grid; grid-template-columns: 1fr 1fr; background: #fafbfd; border-top: 1px solid var(--line); }
.pair-head h3 { display: flex; align-items: center; gap: 9px; min-height: 51px; padding-inline: 24px; font-weight: 620; font-size: 15px; }
.pair-head h3:first-child svg { color: var(--muted); }
.pair-head h3 + h3 { border-left: 1px solid var(--border); background: #f5f5ff; }
.legend { display: inline-flex; gap: 13px; margin-left: auto; font-size: 12px; font-weight: 500; }
.legend span::before { content: ""; display: inline-block; width: 7px; height: 7px; border-radius: 2px; background: currentColor; margin-right: 5px; }
.legend span:first-child { color: var(--success); }
.legend span:nth-child(2) { color: var(--danger); }
.compare :deep(.pair:last-child section) { border-bottom-right-radius: var(--radius); }
.compare :deep(button) { scroll-margin-top: calc(var(--header) + 190px); }
@media (max-width: 1130px) {
  .action-bar p span { display: none; }
  .summary { gap: 12px; }
  .toolbar { padding-inline: 16px; }
}
@media (max-width: 1030px) {
  .action-bar .btn { padding-inline: 10px; }
}
@media (max-width: 900px) {
  .settings-row { grid-template-columns: 1fr 1fr; }
  .settings-row .field:first-child, .settings-row > button { grid-column: 1/-1; }
}
@media (max-width: 800px) {
  .toolbar { display: grid; grid-template-columns: minmax(0,1fr); gap: 11px; padding: 13px 16px; }
  .action-bar { gap: 8px; }
  .action-bar > p { margin-right: auto; white-space: nowrap; }
  .action-bar .btn { font-size: 13px; padding: 7px 10px; min-height: 34px; }
}
@media (max-width: 760px) {
  .pair-head { display: none; }
  .summary { flex-wrap: wrap; gap: 5px; }
  .summary h3 { font-size: 15px; }
}
@media (max-width: 419px) {
  .action-bar .btn :deep(svg:not(.turn)) { display: none; }
  .summary .segmented button { padding-inline: 7px; font-size: 12px; }
}
@media (max-width: 360px) {
  .toolbar { padding-inline: 11px; }
  .action-bar .btn { padding-inline: 6px; font-size: 12px; }
  .action-bar > p { font-size: 12px; }
}
@media (max-height: 550px) {
  .review-header { position: static; }
}
</style>
