<script setup lang="ts">
import { computed, ref } from 'vue'
import { BookOpenText, Sparkles } from '@lucide/vue'
import UiButton from '../ui/UiButton.vue'
import { useWorkspace } from '../../stores/workspace'
import { confirmAction, errorText } from '../../composables/feedback'
import { getAdvice, type AdviceResult } from '../../services/knowledge'

const props=defineProps<{id:string;type:'MATCH'|'DIAGNOSIS'|'POLISH'}>()
const workspace=useWorkspace()
const authorized=computed(()=>workspace.data.preferences.externalAiEnabled)
const data=ref<AdviceResult>()
const busy=ref<'lookup'|'model'>()
const error=ref('')
const sources=computed(()=>{
  const result=data.value?.result
  if(!result) return []
  return result.citations.filter((_,i)=>!result.references.length || result.references.includes(i+1))
})

async function load(generate:boolean) {
  if(busy.value) return
  if(generate && !await confirmAction('生成改进建议？','将向已配置的模型发送通用问题和公开知识片段，可能产生费用。简历、岗位原文和分数不会发送。','确认生成')) return
  busy.value=generate?'model':'lookup'
  error.value=''
  try {
    data.value=await getAdvice(props.id,props.type,generate)
  } catch(e) { error.value=errorText(e) }
  finally { busy.value=undefined }
}
</script>

<template>
  <section class="card padded stack guidance" aria-label="针对性写作参考">
    <div class="spread flex-wrap gap-3">
      <div class="min-w-0">
        <h3 class="section-title">针对性写作参考</h3>
        <p class="helper mt-2">{{ data?.focus || '根据这份报告选择写作主题，检索已发布的知识资料。' }}</p>
      </div>
      <div class="actions">
        <UiButton :icon="BookOpenText" :disabled="!!busy" :busy="busy==='lookup'" @click="load(false)">查找参考资料</UiButton>
        <UiButton v-if="authorized" variant="soft" :icon="Sparkles" :disabled="!!busy" :busy="busy==='model'" @click="load(true)">生成改进建议</UiButton>
      </div>
    </div>
    <div v-if="error" class="notice error" role="alert">{{ error }}</div>
    <div v-if="data" class="stack" aria-live="polite">
      <p v-if="data.result.mode==='empty'" class="helper">暂无符合相关度要求的参考资料。</p>
      <template v-else>
        <div v-if="data.result.mode==='generated'" class="insight">
          <p class="helper">模型建议 · 仅供参考，未更改简历或评分</p>
          <p class="whitespace-pre-wrap">{{ data.result.answer }}</p>
        </div>
        <p v-else-if="data.result.mode==='generation_failed'" class="notice warn">生成不可用，已保留检索到的原文。</p>
        <details v-for="source in sources" :key="source.chunkId">
          <summary class="cursor-pointer">《{{ source.title }}》 · {{ source.locator }} · 相关度 {{ source.score.toFixed(3) }}</summary>
          <p class="helper mt-2 whitespace-pre-wrap">{{ source.text }}</p>
          <small class="muted">V{{ source.revision }} · {{ source.chunkId }}</small>
        </details>
      </template>
    </div>
    <p v-if="!authorized" class="helper">本地检索无需密钥。如需外部模型归纳资料，可在<RouterLink to="/settings" class="tint">个人设置</RouterLink>中授权。</p>
  </section>
</template>

<style scoped>
.guidance{overflow-wrap:anywhere}
.guidance summary{font-size:14px;line-height:1.7}
.insight{background:var(--page);border-radius:12px;padding:16px;line-height:1.8}
</style>
