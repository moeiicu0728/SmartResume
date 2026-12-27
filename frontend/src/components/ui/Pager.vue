<script setup lang="ts">
import { computed, watch } from 'vue'
import { ChevronLeft, ChevronRight } from '@lucide/vue'
import UiButton from './UiButton.vue'

const page=defineModel<number>({ required:true })
const props=defineProps<{total:number;size:number}>()
const last=computed(()=>Math.max(1,Math.ceil(props.total/props.size)))
watch(last,limit=>{page.value=Math.min(page.value,limit)})
</script>
<template>
  <nav v-if="last>1" class="actions pagination" aria-label="列表分页">
    <UiButton size="sm" :icon="ChevronLeft" :disabled="page<=1" @click="page--">上一页</UiButton>
    <span class="helper numeric" aria-live="polite">{{ page }} / {{ last }}</span>
    <UiButton size="sm" :disabled="page>=last" @click="page++">下一页 <ChevronRight /></UiButton>
  </nav>
</template>
<style scoped>.pagination{justify-content:center;padding:15px 0;gap:12px}</style>
