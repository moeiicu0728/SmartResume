<script setup lang="ts">
import { FilePlus2, PenLine } from '@lucide/vue'
import EmptyState from '../ui/EmptyState.vue'
import type { Resume } from '../../types/platform'
defineProps<{ resume?: Resume }>()
</script>
<template>
  <EmptyState class="card" :icon="resume ? PenLine : FilePlus2"
    :title="resume ? '先补充简历内容' : '先准备一份简历'"
    :text="resume ? '填写个人简介、教育背景、项目经历或技能后继续。' : '在我的简历中创建或导入一份简历后即可开始。'">
    <RouterLink :to="resume ? '/resumes/' + resume.id + '/edit' : '/resumes'" class="btn btn-primary">
      {{ resume ? '编辑简历' : '前往我的简历' }}
    </RouterLink>
  </EmptyState>
</template>
