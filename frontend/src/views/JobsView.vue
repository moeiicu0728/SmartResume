<script setup lang="ts">
import { Plus } from '@lucide/vue'
import { useWorkspace } from '../stores/workspace'
import { useResumeContext } from '../composables/useResumeContext'
import ResumeSelect from '../components/resume/ResumeSelect.vue'
import BossFinder from '../components/jobs/BossFinder.vue'

const workspace = useWorkspace()
const { selected, version, valid } = useResumeContext()
</script>

<template>
  <div class="pile reveal">
    <div class="page-intro">
      <div><h2>发现适合你的岗位</h2><p>根据简历筛选公开岗位，核对来源后再做匹配。</p></div>
      <div class="actions">
        <ResumeSelect v-if="workspace.data.resumes.length" v-model="selected" :version-no="version?.no"/>
        <RouterLink :to="{path:'/match',query:{mode:'custom',resume:selected || undefined}}" class="btn"><Plus/>自定义岗位</RouterLink>
      </div>
    </div>
    <BossFinder :key="selected" :resume-id="selected" :version="version" :valid="valid"/>
  </div>
</template>
