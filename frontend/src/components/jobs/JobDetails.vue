<script setup lang="ts">
import { BriefcaseBusiness, GraduationCap, MapPin } from '@lucide/vue'
import { monthsLabel } from '../../utils/format'
import type { Job } from '../../types/platform'
import CompanyMark from './CompanyMark.vue'

defineProps<{ job: Job }>()
</script>

<template>
  <div class="job-details">
    <div class="inline">
      <CompanyMark :job="job" />
      <div class="grow min-w-0"><h3>{{ job.title }}</h3>
        <p class="helper">{{ [job.company,job.industry,job.scale].filter(Boolean).join(' · ') }}</p>
      </div>
    </div>
    <div class="meta actions">
      <strong v-if="!job.private">{{ job.salary }}</strong>
      <span v-if="!job.private"><MapPin />{{ job.city }}</span>
      <span><BriefcaseBusiness />{{ monthsLabel(job.experienceMonths) }}</span>
      <span><GraduationCap />{{ job.degree }}</span>
    </div>
    <a v-if="job.bossKey" class="text-btn" :href="'https://www.zhipin.com/job_detail/'+job.bossKey+'.html'" target="_blank" rel="noopener noreferrer">核验 BOSS 直聘原职位（公开摘要）</a>
    <h4>岗位描述</h4><p class="description">{{ job.description }}</p>
    <template v-if="job.skills.length">
      <h4>{{ job.private ? '识别到的关键词' : '技能要求' }}</h4>
      <div class="chips"><span v-for="skill in job.skills" :key="skill" class="tag tag-primary">{{ skill }}</span></div>
    </template>
    <template v-if="job.bonus.length">
      <h4>加分项</h4>
      <div class="chips"><span v-for="skill in job.bonus" :key="skill" class="tag">{{ skill }}</span></div>
    </template>
  </div>
</template>

<style scoped>
.job-details { overflow-wrap: anywhere; }
.job-details .inline { gap: 14px; }
.job-details :deep(.company-mark) { width: 48px; height: 48px; border-radius: 13px; }
h3 { font-weight: 650; font-size: 19px; line-height: 1.5; margin-bottom: 2px; }
.meta { gap: 9px 16px; margin-top: 18px; padding-bottom: 18px; border-bottom: 1px solid var(--line); }
.meta span { display: inline-flex; align-items: center; gap: 5px; color: var(--muted); font-size: 13px; }
.meta svg { width: 15px; height: 15px; }
.meta strong { color: var(--primary); font-size: 16px; }
h4 { font-weight: 620; margin: 19px 0 9px; }
.description { white-space: pre-wrap; line-height: 1.95; color: var(--soft-ink); max-height: min(35vh,320px); overflow: auto; }
.tag { padding: 4px 10px; }
</style>
