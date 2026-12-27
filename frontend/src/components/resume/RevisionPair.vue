<script setup lang="ts">
import { computed } from 'vue'
import { diffChars } from 'diff'
import { Check, CheckCircle2, Undo2, X, CircleX } from '@lucide/vue'
import type { Change } from '../../types/platform'

const props = defineProps<{
  title: string; text: string; detail?: string; change?: Change
  decision?: 'accept' | 'reject'; readonly?: boolean
}>()
const emit = defineEmits<{ decide: [value?: 'accept' | 'reject'] }>()
const parts = computed(() => props.change
  ? diffChars(props.change.before, props.change.after)
  : [{ value: props.text, count: 1, added: false, removed: false }])
const label = computed(() => props.change?.kind === '新增' ? 'tag-success' :
  props.change?.kind === '删除' ? 'tag-danger' : 'tag-primary')
</script>

<template>
  <article class="pair" :class="{ unchanged: !change, accepted: decision === 'accept', rejected: decision === 'reject' }">
    <section class="original">
      <div class="spread"><h4>{{ title }}</h4><span class="mobile-only small muted">原始简历</span></div>
      <p v-if="detail" class="helper">{{ detail }}</p>
      <p v-if="text" class="copy"><template v-for="(part,i) in parts" :key="i"><del v-if="part.removed">{{ part.value }}</del><span v-else-if="!part.added">{{ part.value }}</span></template></p>
      <p v-else-if="change" class="helper missing">原文暂无此项</p>
    </section>
    <section class="suggested">
      <div class="spread">
        <div class="inline"><h4>{{ title }}</h4><span v-if="change" class="tag" :class="label">{{ change.kind }}</span></div>
        <span class="mobile-only small tint">润色结果</span>
      </div>
      <p v-if="detail" class="helper">{{ detail }}</p>
      <p v-if="decision === 'reject'" class="copy">{{ text || '保留原文，不添加此项。' }}</p>
      <p v-else-if="text || change" class="copy">
        <template v-for="(part,i) in parts" :key="i"><ins v-if="part.added" :class="{ modify: change?.kind === '修改' }">{{ part.value }}</ins><span v-else-if="!part.removed">{{ part.value }}</span></template>
      </p>
      <div v-if="change" class="decision">
        <span v-if="decision" class="inline small strong" :class="decision === 'accept' ? 'good' : 'muted'">
          <component :is="decision === 'accept' ? CheckCircle2 : CircleX" />{{ decision === 'accept' ? '已接受' : '已拒绝' }}
        </span>
        <p v-else class="helper">{{ change.reason }}</p>
        <template v-if="!readonly">
          <button v-if="decision" class="text-btn subtle" @click="emit('decide')"><Undo2 />撤销</button>
          <div v-else class="inline">
            <button class="btn btn-sm" :aria-label="'拒绝 · ' + title" @click="emit('decide', 'reject')"><X />拒绝</button>
            <button class="btn btn-sm btn-soft" :aria-label="'接受 · ' + title" @click="emit('decide', 'accept')"><Check />接受</button>
          </div>
        </template>
      </div>
    </section>
  </article>
</template>

<style scoped>
.pair { display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); border-top: 1px solid var(--line); }
.pair section { padding: 20px 24px; min-width: 0; overflow-wrap: anywhere; }
.pair .suggested { border-left: 1px solid var(--border); transition: background .2s; }
.pair:not(.unchanged) .suggested { background: #fcfcff; }
.pair.accepted .suggested { background: #f7fdfa; }
.pair.rejected .suggested { background: var(--page); }
h4 { font-weight: 630; font-size: 15px; }
.pair .spread { min-height: 25px; margin-bottom: 4px; }
.pair .inline { gap: 7px; }
.pair .tag { flex-shrink: 0; }
.copy { margin-top: 6px; color: #334155; white-space: pre-wrap; line-height: 1.9; }
.missing { margin-top: 6px; color: var(--quiet); }
del, ins { padding: 2px; border-radius: 3px; }
del { background: #ffe3e7; color: #b52c40; }
ins { background: #d9f9ea; color: #047156; text-decoration: none; }
ins.modify { color: var(--primary-hover); background: #e7e7ff; }
.decision { display: flex; flex-wrap: wrap; align-items: center; gap: 9px; margin-top: 14px; }
.decision > .helper { flex: 1 1 154px; font-size: 12px; }
.decision > :last-child:not(:first-child) { margin-left: auto; }
.decision svg { width: 15px; height: 15px; }
.mobile-only { display: none; }
@media (max-width: 1100px) {
  .pair section { padding: 16px; }
}
@media (max-width: 760px) {
  .pair { grid-template-columns: minmax(0,1fr); }
  .pair .suggested { border-left: 0; border-top: 1px dashed var(--border); }
  .pair.unchanged .suggested { display: none; }
  .pair:not(.unchanged) .mobile-only { display: inline; flex-shrink: 0; }
  .pair .copy { line-height: 1.8; }
  .decision > .helper { flex-basis: 100%; }
}
</style>
