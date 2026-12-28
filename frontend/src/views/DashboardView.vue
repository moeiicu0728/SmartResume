<script setup lang="ts">
import { computed, ref } from 'vue'
import { ArrowRight, ArrowUpRight, ChevronRight, FileText, MessageCircleMore, Plus, ScanText, Target, Upload, WandSparkles } from '@lucide/vue'
import { useWorkspace } from '../stores/workspace'
import { current, hasEvidence, reportPath } from '../utils/format'
import type { Diagnosis, Resume } from '../types/platform'
import ResumeActions, { type ResumeAction } from '../components/resume/ResumeActions.vue'
import ResumeRows from '../components/resume/ResumeRows.vue'
import UiButton from '../components/ui/UiButton.vue'
import ScoreRing from '../components/ui/ScoreRing.vue'
import CompanyMark from '../components/jobs/CompanyMark.vue'
import EmptyState from '../components/ui/EmptyState.vue'

import ChatSettings from '../components/ChatSettings.vue'
import { mockMode } from '../services/platform'
const workspace = useWorkspace()
const actions = ref<InstanceType<typeof ResumeActions>>()
const open = (type: ResumeAction, resume?: Resume) => actions.value?.open(type, resume)
const resume = computed(() => workspace.primary)
const complete = computed(() => resume.value && hasEvidence(current(resume.value).content))
const latest = computed(() => resume.value && workspace.data.reports.find((r): r is Diagnosis =>
  r.type === 'DIAGNOSIS' && r.versionId === current(resume.value!).id))
const recommendations = computed(() => resume.value ? workspace.recommendations(resume.value.id).slice(0, 3) : [])
const tools = [
  { title: 'AI 简历诊断', text: '发现简历问题', icon: ScanText, to: '/diagnosis', color: '#4f50dc' },
  { title: 'AI 简历润色', text: '优化内容表达', icon: WandSparkles, to: '/polish', color: '#8B5CF6' },
  { title: '岗位匹配', text: '分析岗位契合度', icon: Target, to: '/match', color: '#008f85' },
  { title: '智能求职助手', text: '解答求职疑问', icon: MessageCircleMore, to: '/assistant', color: '#397ae6' },
]
</script>

<template>
  <div class="dashboard pile reveal">
    <section class="welcome">
      <div class="welcome-copy">
        <h2>你好，<span class="truncate">{{ workspace.data.user.displayName }}</span>
          <svg class="greeting" aria-hidden="true" viewBox="0 0 32 32" fill="none">
            <path d="M4 17c3-6 6-11 9-12 1 0 2 1 2 2l-4 7 7-10c1-2 4 0 3 2l-6 10 8-9c1.5-1.5 3.5.7 2.1 2.6L18 19l6.8-6.3c1.5-1.3 3.7.6 2.2 2.6l-8.3 10C15 30 9 29 5 25c-3-3-4-6-4-10 0-2 2-2 3 2Z" fill="#ffc953" stroke="#f3a52e" stroke-width=".8" stroke-linejoin="round"/>
            <path d="M7 5 6 2m-2 6L1 6m23 20 4 1m-2-5 4-1" stroke="#e89d25" stroke-linecap="round" stroke-width="1.8"/>
          </svg>
        </h2>
        <p>让每一份简历，更接近理想岗位。</p>
        <div class="actions">
          <UiButton variant="primary" :icon="Upload" @click="open('upload')">上传简历</UiButton>
          <UiButton :icon="Plus" @click="open('create')">新建简历</UiButton>
          <ChatSettings v-if="!mockMode" />
        </div>
      </div>
    </section>

    <section class="tools" aria-label="快捷操作">
      <RouterLink v-for="item in tools" :key="item.to" :to="item.to" class="quick card" :style="{ '--tone': item.color }">
        <span class="icon-block"><component :is="item.icon" /></span>
        <span class="tool-label"><strong>{{ item.title }}</strong><span>{{ item.text }}</span></span>
        <ArrowUpRight class="quick-arrow" />
      </RouterLink>
    </section>

    <div class="overview">
      <section class="card recent padded">
        <div class="card-top">
          <h3 class="section-title">最近简历</h3>
          <RouterLink class="text-btn subtle" to="/resumes">查看全部<ChevronRight /></RouterLink>
        </div>
        <ResumeRows v-if="workspace.data.resumes.length" :resumes="workspace.data.resumes.slice(0, 3)" @action="open" />
        <EmptyState v-else :icon="FileText" title="还没有简历" text="从空白模板开始，或导入一份简历草稿。">
          <UiButton :icon="Plus" size="sm" variant="soft" @click="open('create')">创建第一份简历</UiButton>
        </EmptyState>
      </section>
      <section v-if="!mockMode && !latest" class="card padded">
        <h3 class="section-title">求职概览</h3>
        <RouterLink v-for="item in [
          { label:'我的简历', value:workspace.data.resumes.length, path:'/resumes' },
          { label:'收藏岗位', value:workspace.data.favorites.length, path:'/jobs?saved=1' },
          { label:'私人岗位', value:workspace.data.jobs.filter(j=>j.private).length, path:'/match' }
        ]" :key="item.path" :to="item.path" class="spread py-4">
          <span class="helper">{{ item.label }}</span><strong class="inline">{{ item.value }} <ChevronRight /></strong>
        </RouterLink>
      </section>
      <section v-else class="card health padded">
        <div class="card-top">
          <h3 class="section-title">简历健康度</h3>
          <RouterLink v-if="latest" :to="reportPath(latest)" class="text-btn subtle">查看报告<ChevronRight /></RouterLink>
        </div>
        <template v-if="latest">
          <div class="health-score">
            <ScoreRing :score="latest.score" label="综合评分" :size="116" :thickness="9" />
            <div class="health-detail">
              <p class="truncate">{{ resume?.title }}</p>
              <strong>{{ latest.score >= 90 ? '表现优秀' : latest.score >= 75 ? '状态良好' : '有提升空间' }}</strong>
              <p v-if="latest.issues.length">有 <b>{{ latest.issues.length }}</b> 项内容可优化</p>
              <p v-else>未发现明显问题</p>
            </div>
          </div>
          <div class="health-bottom">
            <div v-if="latest.issues.length" class="top-issue"><span class="issue-dot"></span>
              <span class="truncate">{{ latest.issues[0]?.title }}</span>
              <span class="tag tag-warn">优先建议</span>
            </div>
            <RouterLink :to="'/polish?resume=' + latest.resumeId" class="btn btn-soft w-full">
              <WandSparkles />去润色简历<ArrowRight />
            </RouterLink>
          </div>
        </template>
        <EmptyState v-else :icon="ScanText" :title="complete ? '新版本还没有诊断' : '等待简历内容'"
          :text="complete ? '检查默认简历，了解当前优化空间。' : '先完善一份简历，再查看健康度。'">
          <RouterLink class="btn btn-soft btn-sm" :to="complete ? '/diagnosis' : '/resumes'">
            {{ complete ? '前往诊断' : '管理简历' }}<ArrowRight />
          </RouterLink>
        </EmptyState>
      </section>
    </div>

    <section v-if="recommendations.length && resume" class="card padded recommended">
      <div class="card-top">
        <h3 class="section-title">{{ mockMode?'为你推荐的岗位':'已匹配岗位 · 按得分排序' }}</h3>
        <RouterLink class="text-btn subtle" to="/jobs">查看更多<ChevronRight /></RouterLink>
      </div>
      <div class="recommendations">
        <RouterLink v-for="item in recommendations" :key="item.job.id" class="job-brief"
          :to="{ path: '/match', query: { resume: resume.id, job: item.job.id }}">
          <div class="inline">
            <CompanyMark :job="item.job" />
            <div><strong class="truncate block">{{ item.job.title }}</strong><p class="helper truncate">{{ item.job.company }} · {{ item.job.city }}</p></div>
          </div>
          <div class="spread">
            <strong class="salary">{{ item.job.salary }}</strong>
            <span class="tag tag-success">{{ item.score }}% 匹配</span>
          </div>
        </RouterLink>
      </div>
    </section>
    <ResumeActions ref="actions" />
  </div>
</template>

<style scoped>
.welcome { position: relative; isolation: isolate; overflow: hidden; border-radius: 17px; background: #eeefff; box-shadow: inset 0 0 0 1px #4f46e510; }
.welcome::after { content: ''; position: absolute; z-index: -1; inset: 0 0 0 auto; width: 78%; background: url('/brand/flight.webp') right 54% / 100% auto no-repeat; mask-image: linear-gradient(90deg, transparent, black 24%); }
.welcome-copy { padding: 26px 32px 27px; width: 61%; }
.welcome-copy h2 { display: flex; align-items: center; white-space: nowrap; font-size: clamp(25px, 2.05vw, 33px); font-weight: 680; letter-spacing: -.02em; color: #161c3b; }
.greeting { width: 29px; height: 29px; flex-shrink: 0; margin-left: 11px; transform: rotate(2deg); }
.welcome-copy p { margin: 5px 0 21px; font-size: 14px; color: #5a6686; letter-spacing: .04em; }
.welcome .actions { gap: 12px; flex-wrap:wrap; }
.welcome .btn { padding-inline: 17px; min-height: 38px; }
.welcome .btn-base { border-color: #d7dcf4; color: #3d4664; }
.tools { display: grid; grid-template-columns: repeat(4,minmax(0,1fr)); gap: 17px; }
.quick { display: flex; align-items: center; gap: 14px; padding: 21px 19px; }
.quick:hover, .job-brief:hover { border-color: #cccdf9; transform: translateY(-2px); box-shadow: 0 5px 16px #3337850a; }
.quick .icon-block { width: 45px; height: 45px; border-radius: 13px; }
.quick .icon-block svg { width: 23px; height: 23px; }
.tool-label { display: grid; gap: 3px; }
.tool-label strong { font-weight: 630; font-size: 15px; letter-spacing: -.1px; }
.tool-label > span { font-size: 12.5px; color: var(--muted); }
.quick-arrow { margin-left: auto; width: 16px; height: 16px; align-self: flex-start; color: #9aa7bc; }
.quick:hover .quick-arrow { color: var(--tone); }
.overview { display: grid; grid-template-columns: 1.6fr 1fr; gap: var(--gap); }
.recent, .health { padding-bottom: 12px; }
.recent .card-top { margin-bottom: 6px; }
.health { display: flex; flex-direction: column; padding-bottom: 22px; }
.health-score { display: flex; align-items: center; justify-content: center; gap: clamp(14px, 1.7vw, 27px); margin: 1px 0 19px; }
.health-detail { flex: 1; }
.health-detail p { color: var(--muted); font-size: 13px; }
.health-detail strong { display: block; font-size: 20px; letter-spacing: -.4px; font-weight: 660; margin: 3px 0; }
.health-detail b { color: var(--primary); font-weight: 600; }
.health-bottom { margin-top: auto; }
.top-issue { padding: 12px 0 15px; display: flex; align-items: center; gap: 9px; border-top: 1px solid var(--line); font-size: 13px; color: var(--soft-ink); }
.top-issue .tag { margin-left: auto; font-size: 11px; flex-shrink: 0; padding: 3px 7px; }
.issue-dot { width: 6px; height: 6px; border-radius: 50%; background: #eca02b; }
.health-bottom .btn :last-child { width: 15px; }
.recommendations { display: grid; grid-template-columns: repeat(3,minmax(0,1fr)); gap: 17px; }
.job-brief { display: grid; gap: 17px; padding: 17px 18px; border: 1px solid var(--border); border-radius: 12px; }
.job-brief .inline { gap: 12px; }
.job-brief strong { font-size: 14.5px; font-weight: 600; }
.job-brief .salary { color: var(--primary); font-size: 16px; }
@media (max-width: 1230px) {
  .tools { gap: 13px; }
  .quick { padding: 18px 15px; gap: 10px; }
  .quick .icon-block { width: 41px; height: 41px; }
  .quick-arrow { width: 14px; }
  .overview { grid-template-columns: 1.43fr 1fr; }
  .overview .padded { padding-inline: 20px; }
  .job-brief { padding: 15px; }
}
@media (max-width: 1110px) {
  .quick-arrow { display: none; }
  .quick { padding-inline: 13px; }
  .tool-label strong { font-size: 14px; }
  .tool-label > span { font-size: 12px; }
  .welcome::after { width: 85%; background-size: cover; background-position: center; }
}
@media (max-width: 820px) {
  .tools { grid-template-columns: repeat(2,minmax(0,1fr)); }
  .quick-arrow { display: block; }
  .overview { grid-template-columns: 1fr; }
  .health-score { gap: 24px; }
  .recommendations { grid-template-columns: 1fr; gap: 10px; }
  .job-brief { display: flex; justify-content: space-between; align-items: center; gap: 12px; }
  .job-brief .spread { flex-direction: column; align-items: flex-end; gap: 3px; flex-shrink: 0; }
  .welcome-copy { padding-inline: 24px; width:100%; }
}
@media (max-width: 550px) {
  .welcome { border-radius: 14px; }
  .welcome-copy { padding: 20px 17px; width: 100%; }
  .welcome-copy h2 { font-size: 22px; max-width: 75%; }
  .greeting { width: 23px; height: 23px; margin-left: 7px; }
  .welcome-copy p { font-size: 12px; margin: 6px 0 18px; letter-spacing: 0; }
  .welcome::after { width: 59%; background-position: 78% 45%; mask-image: linear-gradient(90deg, transparent 2%, black 70%); }
  .welcome .actions { gap: 6px; }
  .welcome .btn { font-size: 13px; padding: 7px 8px; min-height: 35px; }
  .quick { gap: 9px; padding: 14px 11px; }
  .quick-arrow { display: none; }
  .quick .icon-block { width: 35px; height: 35px; border-radius: 10px; }
  .quick .icon-block svg { width: 19px; height: 19px; }
  .tool-label { gap: 1px; }
  .tool-label strong { font-size: 13px; }
  .tool-label > span { font-size: 11px; }
  .tools { gap: 10px; }
  .overview .padded { padding-inline: 16px; }
  .recent { padding-bottom: 7px; }
  .health-score { gap: 15px; }
  .job-brief { padding: 11px; }
  .job-brief .inline { gap: 8px; }
  .job-brief strong { font-size: 13px; }
  .job-brief .salary { font-size: 13px; }
  .job-brief .helper { font-size: 11.5px; }
  .job-brief .tag { font-size: 11px; padding: 2px 6px; }
}
@media (max-width: 360px) {
  .welcome::after { background-position: 67% 45%; mask-image: linear-gradient(90deg, transparent 19%, black 73%); }
  .welcome-copy h2 { max-width: 78%; }
  .quick { padding-inline: 8px; gap: 6px; }
  .quick .icon-block { width: 28px; height: 33px; }
}
</style>
