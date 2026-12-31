<script setup lang="ts">
import ReportAdvice from '../components/resume/ReportAdvice.vue'
import { computed, defineAsyncComponent } from 'vue'
import { useRoute } from 'vue-router'
import { ArrowLeft, ArrowRight, Check, CircleDashed, Info, Lightbulb, Sparkles, Target, WandSparkles } from '@lucide/vue'
import { mockMode } from '../services/platform'
import { useWorkspace } from '../stores/workspace'
import { current, formatDate } from '../utils/format'
import type { MatchReport } from '../types/platform'
import ScoreRing from '../components/ui/ScoreRing.vue'
import CompanyMark from '../components/jobs/CompanyMark.vue'
import EmptyState from '../components/ui/EmptyState.vue'

const AbilityRadar = defineAsyncComponent(() => import('../components/jobs/AbilityRadar.vue'))
const route = useRoute()
const workspace = useWorkspace()
const report = computed(() => workspace.data.reports.find((r): r is MatchReport => r.type === 'MATCH' && r.id === route.params.id))
const resume = computed(() => workspace.data.resumes.find(r => r.id === report.value?.resumeId))
const old = computed(() => !resume.value || current(resume.value).id !== report.value?.versionId)
const unscored = computed(() => report.value?.dimensions.filter(d => d.score === null).map(d => d.name).join('、'))
const polishLink = computed(() => ({ path: '/polish', query: { resume: report.value?.resumeId, version: report.value?.versionId,
  job: report.value?.job.id, auto: '1' } }))
const retest = computed(() => ({ path: '/match', query: { resume: resume.value?.id, job: report.value?.job.id } }))
</script>

<template>
  <div v-if="report" class="pile reveal report">
    <div class="spread actions">
      <RouterLink class="text-btn subtle" :to="retest"><ArrowLeft />返回岗位匹配</RouterLink>
      <a v-if="report.job.bossKey" class="text-btn" :href="'https://www.zhipin.com/job_detail/'+report.job.bossKey+'.html'" target="_blank" rel="noopener noreferrer">核验原职位</a>
      <RouterLink v-if="!mockMode" class="text-btn" :to="{path:'/tracking',query:{job:report.job.id,version:report.versionId}}">跟进此岗位</RouterLink>
      <span class="helper">{{ formatDate(report.createdAt) }} 生成</span>
    </div>
    <p v-if="report.job.bossKey" class="notice">本次按公开摘要评分，未列出的要求不计分。请核对原职位后再决定是否投递。</p>
    <section class="job-head card padded spread">
      <div class="inline">
        <CompanyMark :job="report.job" />
        <div class="min-w-0"><h2>{{ report.job.title }}</h2>
          <p class="helper">{{ [report.job.private ? '自定义岗位' : report.job.company,report.job.city,report.job.salary].filter(Boolean).join(' · ') }}</p>
        </div>
      </div>
      <RouterLink v-if="!old" class="btn btn-primary" :to="polishLink"><WandSparkles />一键针对性润色</RouterLink>
      <RouterLink v-else class="btn btn-primary" :to="retest"><Target />重新匹配</RouterLink>
    </section>
    <div v-if="old" class="notice warn"><Info />此报告基于历史版本生成。请使用当前简历重新匹配后再润色。</div>
    <div class="insights">
      <section class="card padded summary">
        <h3 class="section-title">综合匹配度</h3>
        <div class="score-wrap">
          <ScoreRing :score="report.score" suffix="%" label="岗位匹配度" :size="155" />
          <div class="stack">
            <div><h4>{{ report.score >= 80 ? '匹配度较高' : report.score >= 60 ? '有一定匹配度' : '仍有提升空间' }}</h4>
              <p class="helper">{{ report.resumeTitle }} · V{{ report.versionNo }}</p>
            </div>
            <p v-if="report.matched.length || report.missing.length || report.lacking?.length">
              在 {{ report.matched.length + report.missing.length + (report.lacking?.length || 0) }} 项技能要求及加分项中，简历已体现 <b class="tint">{{ report.matched.length }}</b> 项。
            </p>
            <p v-else class="helper">岗位描述中未识别到明确的技能要求，专业技能维度未参与评分。</p>
          </div>
        </div>
        <RouterLink :to="retest" class="text-btn subtle">查看岗位描述<ArrowRight /></RouterLink>
      </section>
      <section class="card padded radar-panel">
        <h3 class="section-title">能力雷达图</h3>
        <div class="chart"><AbilityRadar :dimensions="report.dimensions" /></div>
      </section>
    </div>
    <section v-if="report.comparison" class="card padded stack">
      <div class="spread actions"><h3 class="section-title">三种算法对比</h3><p class="helper">{{ report.algorithm }} · {{ report.model }}</p></div>
      <div class="methods">
        <div><span>关键词匹配</span><b>{{ report.comparison.keyword ?? '未计分' }}</b><small>按技能名称直接命中</small></div>
        <div><span>语义匹配</span><b>{{ report.comparison.semantic ?? '未计分' }}</b><small>简历与岗位文本余弦相似度</small></div>
        <div><span>多维加权融合</span><b>{{ report.score }}</b><small>按有效维度的权重合成</small></div>
      </div>
      <p class="helper">三种方法独立计算，分值用于辅助自查，不能解释为录用概率。</p>
    </section>
    <section class="card padded evidence">
      <h3 class="section-title">岗位要求对比</h3>
      <div class="comparison table-head"><span>匹配维度</span><span>权重</span><span>岗位要求</span><span>简历依据</span><span>得分</span></div>
      <article v-for="item in report.dimensions" :key="item.name" class="comparison">
        <h4>{{ item.name }}</h4><span class="muted"><small>权重 </small>{{ item.score === null ? '—' : item.weight + '%' }}</span>
        <p><small>岗位要求</small>{{ item.required }}</p>
        <p><small>简历依据</small>{{ item.evidence }}</p>
        <div v-if="item.score !== null" class="inline" :class="item.score >= 80 ? 'tint' : 'subscore'">
          <div class="progress"><span :style="{ width: item.score + '%' }"></span></div><strong>{{ item.score }}</strong>
        </div>
        <span v-else class="muted small">未计分</span>
      </article>
      <p class="helper note">{{ mockMode?'Mock 评分使用本地规则。':'必备技能权重为优先技能的两倍。项目按每项职责与最相关项目的余弦相似度均值计分。' }}{{ unscored ? unscored + '未设置明确要求，不参与计算。' : '' }}仅供修改简历时参考。</p>
    </section>
    <div class="recommend">
      <section class="card padded gap-analysis">
        <h3 class="section-title">技能差距分析</h3>
        <h4 class="inline"><Check class="good" />简历已体现 · {{ report.matched.length }}</h4>
        <div v-if="report.matched.length" class="chips"><span v-for="skill in report.matched" :key="skill" class="tag tag-success">{{ skill }}</span></div>
        <p v-else class="helper">暂未发现与岗位要求重合的技能。</p>
        <template v-if="report.lacking?.length">
          <h4>明确未掌握 · {{ report.lacking.length }}</h4>
          <div class="chips"><span v-for="s in report.lacking" :key="s" class="tag tag-warn">{{ s }}</span></div>
        </template>
        <h4 class="inline"><CircleDashed />简历未体现 · {{ report.missing.length }}</h4>
        <div v-if="report.missing.length" class="chips"><span v-for="skill in report.missing" :key="skill" class="tag tag-warn">{{ skill }}
          <small v-if="report.job.bonus.includes(skill)">加分项</small></span></div>
        <p v-else class="helper">当前没有识别到未体现的技能。</p>
      </section>
      <section class="card padded advice">
        <h3 class="section-title inline"><Lightbulb class="tint" />优化建议</h3>
        <ol>
          <li v-for="(suggestion,index) in report.suggestions" :key="suggestion"><span>{{ index + 1 }}</span>{{ suggestion }}</li>
        </ol>
        <RouterLink v-if="!old" class="text-btn" :to="polishLink"><Sparkles />根据岗位润色简历<ArrowRight /></RouterLink>
      </section>
    </div>
    <ReportAdvice v-if="!mockMode" :key="report.id" :id="report.id" type="MATCH" />
  </div>
  <EmptyState v-else class="card" title="报告不存在或已被删除" text="请从历史记录查看其他报告，或开始新的匹配分析。">
    <RouterLink class="btn" to="/history">历史记录</RouterLink>
    <RouterLink class="btn btn-primary" to="/match">重新匹配</RouterLink>
  </EmptyState>
</template>

<style scoped>
.methods {display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}
.methods div {display:grid;gap:6px;padding:16px 20px;border-radius:12px;background:var(--page);font-size:14px}
.methods div:last-child {background:#eef2ff;color:#4f46e5}
.methods b {font-size:26px;font-variant-numeric:tabular-nums}
.methods small {color:var(--muted)}
.report :deep(.score-ring .center strong) {font-size:calc(var(--size) * .205)}
@media(max-width:650px){.methods {grid-template-columns:1fr}.methods div {grid-template-columns:1fr auto;align-items:center}.methods small {grid-column:1/-1}}
.report { overflow-wrap: anywhere; }
.job-head { flex-wrap: wrap; gap: 16px; }
.job-head .inline { gap: 15px; min-width: 0; }
.job-head :deep(.company-mark) { width: 50px; height: 50px; border-radius: 14px; }
.job-head h2 { font-size: 21px; font-weight: 660; margin-bottom: 1px; }
.insights, .recommend { display: grid; gap: var(--gap); grid-template-columns: minmax(0,1.3fr) minmax(310px,1fr); }
.summary { display: flex; flex-direction: column; align-items: flex-start; }
.score-wrap { display: flex; align-items: center; gap: clamp(18px,3vw,50px); margin-block: auto; padding-block: 20px; }
.score-wrap h4 { font-size: 21px; font-weight: 660; margin-bottom: 3px; }
.score-wrap p:not(.helper) { font-size: 14px; line-height: 1.85; color: var(--soft-ink); }
.radar-panel { padding-bottom: 13px; }
.chart { min-height: 240px; }
.comparison { display: grid; grid-template-columns: .85fr .5fr 1.85fr 2fr .9fr; align-items: center; gap: 14px; padding: 16px 13px; border-bottom: 1px solid var(--line); font-size: 13px; color: var(--soft-ink); }
.table-head { margin-top: 19px; padding-block: 11px; border-radius: 8px; border: 0; background: var(--page); color: var(--muted); }
.comparison p,.job-head h2,.advice li { overflow-wrap:anywhere; min-width:0 }
.comparison h4 { font-size: 14px; font-weight: 600; color: var(--ink); }
.comparison small { display: none; }
.comparison strong { min-width: 28px; text-align: right; font-size: 15px; }
.subscore { --tone: #e69a3e; color: #a66310; }
.note { margin-top: 16px; font-size: 12px; }
.recommend { grid-template-columns: minmax(0,1fr) minmax(0,1.1fr); }
.gap-analysis h4 { font-weight: 600; margin: 20px 0 10px; gap: 6px; }
.gap-analysis h4 svg:not(.good) { color: #d48b31; }
.gap-analysis .tag { padding: 4px 10px; font-size: 13px; }
.gap-analysis small { opacity: .9; }
.advice li { display: flex; align-items: flex-start; gap: 11px; color: var(--soft-ink); line-height: 1.8; margin-top: 14px; }
.advice li span { display: grid; place-items: center; width: 21px; height: 21px; margin-top: 2px; flex-shrink: 0; border-radius: 50%; background: var(--tint); color: var(--primary); font-size: 12px; }
.advice a { margin-top: 16px; }
@media (max-width: 880px) {
  .insights, .recommend { grid-template-columns: minmax(0,1fr); }
  .score-wrap { margin: auto; }
  .comparison { gap: 10px; padding-inline: 7px; }
}
@media (max-width: 720px) {
  .comparison { grid-template-columns: auto 1fr 80px; gap: 8px 14px; padding-inline: 0; }
  .comparison p { grid-column: 1/-1; display: grid; grid-template-columns: 63px 1fr; }
  .comparison > :last-child { grid-column: 3; grid-row: 1; text-align: right; }
  .comparison small { display: inline; color: var(--muted); font-size: 12px; }
  .table-head { display: none; }
  .job-head h2 { font-size: 18px; }
  .score-wrap :deep(.score-ring) { --size: 116px !important; }
  .score-wrap h4 { font-size: 18px; }
  .score-wrap .stack { gap: 8px; }
  .score-wrap p:not(.helper) { font-size: 13px; }
  .job-head .btn { width: 100%; }
}
</style>
