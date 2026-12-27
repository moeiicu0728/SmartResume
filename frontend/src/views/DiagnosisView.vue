<script setup lang="ts">
import ReportAdvice from '../components/resume/ReportAdvice.vue'
import { computed, ref, watch } from 'vue'
import { ArrowRight, CheckCircle2, CircleAlert, Lightbulb, PenLine, RefreshCw, ScanText, WandSparkles } from '@lucide/vue'
import { useRouter } from 'vue-router'
import { useWorkspace } from '../stores/workspace'
import { useResumeContext } from '../composables/useResumeContext'
import { errorText, notify } from '../composables/feedback'
import { targetOf, formatDate } from '../utils/format'
import type { Diagnosis } from '../types/platform'
import ResumeSelect from '../components/resume/ResumeSelect.vue'
import ResumeEmpty from '../components/resume/ResumeEmpty.vue'
import UiButton from '../components/ui/UiButton.vue'
import EmptyState from '../components/ui/EmptyState.vue'
import ScoreRing from '../components/ui/ScoreRing.vue'

import { mockMode } from '../services/platform'
const workspace = useWorkspace()
const router = useRouter()
const { selected, resume, version, old, missing, valid, pinned, selectLatest } = useResumeContext('DIAGNOSIS')
const busy = ref(false)
const level = ref('全部')
const levels = ['全部', '优先处理', '建议优化', '可选改进']
const report = computed(() => pinned.value?.type === 'DIAGNOSIS' ? pinned.value :
  workspace.data.reports.find((r): r is Diagnosis => r.type === 'DIAGNOSIS' && r.versionId === version.value?.id))
const issues = computed(() => report.value?.issues.filter(i => level.value === '全部' || i.level === level.value) ?? [])
watch(() => report.value?.id, () => { level.value = '全部' })
async function start() {
  if (!resume.value || !version.value || busy.value) return
  busy.value = true
  try {
    const id = await workspace.run({ type: 'diagnose', ...targetOf(resume.value, version.value) })
    if (router.currentRoute.value.path !== '/diagnosis') return
    await router.replace({ path: '/diagnosis', query: { report: id } })
    notify('诊断完成，已加入历史记录')
  } catch (e) { notify(errorText(e), 'error') }
  finally { busy.value = false }
}
</script>

<template>
  <div class="pile reveal">
    <div class="page-intro">
      <div><h2>简历诊断</h2><p>逐项检查内容，找出最值得改进的地方。</p></div>
      <div v-if="resume" class="actions diagnose-controls">
        <ResumeSelect v-model="selected" :version-no="version?.no" :disabled="busy" />
        <UiButton v-if="report" :icon="RefreshCw" :busy="busy" :disabled="old" @click="start">
          {{ busy ? '诊断中' : '重新诊断' }}
        </UiButton>
      </div>
    </div>
    <EmptyState v-if="missing" title="找不到这份简历或诊断记录" class="card">
      <UiButton @click="selectLatest">返回当前简历</UiButton>
    </EmptyState>
    <template v-else-if="report">
      <div v-if="old" class="notice warn spread">
        <span>正在查看历史版本「{{ report.resumeTitle }} · V{{ report.versionNo }}」，原结果已保留。</span>
        <button class="text-btn" @click="selectLatest">返回当前版本</button>
      </div>
      <section class="score-card card padded">
        <div class="score-intro">
          <ScoreRing :score="report.score" :size="134" label="综合评分" />
          <div>
            <p class="helper">诊断结果 · V{{ report.versionNo }}</p>
            <h3>{{ report.score >= 90 ? '表现优秀' : report.score >= 75 ? '整体良好' : '还有提升空间' }}</h3>
            <p>发现 <strong class="tint">{{ report.issues.length }}</strong> 项优化建议</p>
            <p class="small muted">{{ formatDate(report.createdAt) }}</p>
          </div>
        </div>
        <div class="metrics">
          <div v-for="(metric, index) in report.metrics" :key="metric.label"
            :style="{ '--tone': ['#4F46E5','#8B5CF6','#3281ed','#12a18b'][index] }">
            <div class="spread"><span>{{ metric.label }}</span><strong>{{ metric.score }}</strong></div>
            <div class="progress"><span :style="{ width: metric.score + '%' }"></span></div>
          </div>
        </div>
      </section>
      <div class="diagnosis-grid">
        <section class="card issue-list padded">
          <h3 class="section-title">问题与建议</h3>
          <div class="tabs">
            <button v-for="item in levels" :key="item" :aria-pressed="level === item" @click="level = item">
              {{ item }} <small v-if="item === '全部'">{{ report.issues.length }}</small>
            </button>
          </div>
          <article v-for="item in issues" :key="item.field+item.title+item.location+issues.indexOf(item)" class="issue-row">
            <div class="spread">
              <div class="issue-name inline">
                <h4>{{ item.title }}</h4>
                <span class="tag" :class="item.level === '优先处理' ? 'tag-danger' : item.level === '建议优化' ? 'tag-warn' : 'tag-primary'">{{ item.level }}</span>
              </div>
              <RouterLink v-if="!old" :to="{ path: '/resumes/' + selected + '/edit', query: { section: item.field } }"
                class="text-btn"><PenLine />去修改</RouterLink>
            </div>
            <div class="issue-source">
              <span class="inline"><CircleAlert />{{ item.location }}</span>
              <p v-if="item.quote">{{ item.quote }}</p>
            </div>
            <p class="advice"><Lightbulb />{{ item.advice }}</p>
          </article>
          <EmptyState v-if="!issues.length" title="该分类下暂无问题" :icon="CheckCircle2" />
        </section>
        <aside class="stack">
          <div class="card padded next-step">
            <span class="icon-block"><WandSparkles /></span>
            <h3 class="section-title">把建议变成修改</h3>
            <p class="helper">核对润色前后的差异，只保留你认可的表达。原版本不会被覆盖。</p>
            <RouterLink v-if="!old" :to="'/polish?resume=' + selected" class="btn btn-primary w-full">去润色简历<ArrowRight /></RouterLink>
            <UiButton v-else class="w-full" @click="selectLatest">使用最新版本</UiButton>
          </div>
          <div class="card padded">
            <h3 class="strong">评分说明</h3>
            <p v-if="!mockMode" class="helper mt-3">本地检查信息完整度、经历描述、成果依据和技能佐证，四项等权。数字只反映可见证据，不代表录用概率。请勿为提分虚构成果。</p>
            <p v-else class="helper mt-3">本次 Mock 评分取四个维度的平均值，依据字段完整度、措辞和可量化信息做演示检查。仅供修改时参考。</p>
          </div>
          <div v-for="source in report.citations" :key="source.chunkId" class="card padded">
            <h3 class="strong">{{ source.title }}</h3>
            <p class="helper mt-3">{{ source.text }}</p>
            <small class="muted">{{ source.locator }} · 相关度 {{ source.score.toFixed(3) }}</small>
          </div>
        </aside>
      </div>
      <ReportAdvice v-if="!mockMode" :key="report.id" :id="report.id" type="DIAGNOSIS" />
    </template>
    <ResumeEmpty v-else-if="!valid" :resume="resume" />
    <EmptyState v-else class="card" :icon="ScanText" title="检查这份简历"
      text="从完整度、经历、成果和技能四个维度检查当前版本。">
      <UiButton variant="primary" :busy="busy" :icon="ScanText" @click="start">{{ busy ? '正在诊断' : '开始诊断' }}</UiButton>
    </EmptyState>
  </div>
</template>

<style scoped>
.score-card { display: grid; grid-template-columns: minmax(315px, .92fr) 1.5fr; align-items: center; }
.score-intro { display: flex; align-items: center; gap: 24px; padding: 5px 17px 5px 6px; border-right: 1px solid var(--line); }
.score-intro h3 { margin: 4px 0; font-size: 22px; font-weight: 660; }
.score-intro .small { margin-top: 7px; }
.metrics { display: grid; grid-template-columns: repeat(2, minmax(0,1fr)); gap: 25px 34px; padding-inline: 9% 3%; }
.metrics .spread { margin-bottom: 8px; font-size: 13px; color: var(--soft-ink); }
.metrics strong { color: var(--ink); font-size: 16px; }
.diagnosis-grid { display: grid; grid-template-columns: minmax(0,1fr) minmax(245px, 29%); align-items: start; gap: var(--gap); }
.tabs { margin-top: 8px; }
.tabs small { margin-left: 3px; font-size: 12px; }
.issue-list { padding-bottom: 6px; }
.issue-row { padding-block: 22px; }
.issue-row + .issue-row { border-top: 1px solid var(--line); }
.issue-name { flex-wrap: wrap; gap: 8px; }
.issue-name h4 { font-size: 15px; font-weight: 620; }
.issue-source { margin: 13px 0; background: var(--page); border-radius: 9px; padding: 12px 14px; color: var(--soft-ink); font-size: 13px; line-height: 1.8; }
.issue-source .inline { font-size: 12px; font-weight: 550; color: var(--muted); gap: 6px; }
.issue-source svg { width: 14px; height: 14px; }
.issue-source p { margin-top: 4px; }
.advice { display: flex; gap: 8px; color: #3b485c; line-height: 1.8; }
.advice svg { color: var(--primary); margin-top: 3px; width: 17px; }
.next-step h3 { margin: 14px 0 9px; }
.next-step p { margin-bottom: 18px; }
@media (max-width: 820px) {
  .diagnosis-grid { grid-template-columns: 1fr; }
  .score-card { grid-template-columns: 1fr; gap: 18px; }
  .score-intro { border: none; justify-content: center; gap: 22px; padding-inline: 0; }
  .metrics { padding: 15px 0 0; border-top: 1px solid var(--line); gap: 15px 23px; }
}
@media (max-width: 640px) {
  .diagnose-controls { width: 100%; flex-wrap: nowrap; }
  .diagnose-controls :deep(.resume-select) { min-width: 0; }
  .score-intro h3 { font-size: 19px; }
  .tabs { gap: 17px; font-size: 13px; }
  .issue-name { gap: 4px; }
  .issue-name h4 { font-size: 14px; }
  .issue-row { padding-block: 17px; }
}
</style>
