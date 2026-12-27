<script setup lang="ts">
import { PenLine } from '@lucide/vue'
import type { Resume } from '../../types/platform'
import { current, relativeTime } from '../../utils/format'
import { useWorkspace } from '../../stores/workspace'
import type { ResumeAction } from './ResumeActions.vue'
import ResumeMenu from './ResumeMenu.vue'

defineProps<{ resumes: Resume[] }>()
const emit = defineEmits<{ action: [type: ResumeAction, resume: Resume] }>()
const workspace = useWorkspace()
</script>
<template>
  <ul class="resume-rows">
    <li v-for="r in resumes" :key="r.id" class="resume-row">
      <button type="button" class="row-preview" :aria-label="'预览' + r.title" @click="emit('action','preview',r)">
        <span class="row-file" :class="r.templateId" aria-hidden="true">
          <i></i><b></b><em></em><b></b><em></em>
        </span>
        <span class="info">
          <span class="row-name"><strong class="truncate">{{ r.title }}</strong>
            <span v-if="r.id === workspace.data.primaryId" class="tag tag-primary">默认</span>
          </span>
          <span class="row-sub">{{ relativeTime(r.updatedAt) }}更新 <i></i> V{{ current(r).no }}</span>
        </span>
      </button>
      <RouterLink :to="'/resumes/' + r.id + '/edit'" class="edit-link" :aria-label="'编辑' + r.title"><PenLine /><span>编辑</span></RouterLink>
      <ResumeMenu :resume="r" @action="(type, resume) => emit('action', type, resume)" />
    </li>
  </ul>
</template>
<style scoped>
.resume-row { min-height: 82px; display: flex; align-items: center; gap: 17px; padding-block: 13px; }
.resume-row + .resume-row { border-top: 1px solid var(--line); }
.row-preview { display: flex; align-items: center; gap: 15px; flex: 1; min-width: 0; text-align: left; }
.row-preview:hover strong, .edit-link:hover { color: var(--primary); }
.row-file { --tone: #635de8; display: block; flex-shrink: 0; width: 38px; height: 48px; border-radius: 5px; background: #fff; padding: 6px 5px; border: 1px solid #dbe1ed; box-shadow: 0 2px 4px #17245208; }
.row-file i { display: block; width: 48%; height: 3px; background: var(--tone); margin: 0 0 6px; }
.row-file b { display: block; width: 40%; height: 2px; background: var(--tone); opacity: .67; margin: 3px 0 2px; }
.row-file em { display: block; height: 8px; background: repeating-linear-gradient(#c4cbda 0px 1.3px,transparent 1.3px 3px); }
.row-file.minimal { --tone: #199f8d; }
.row-file.minimal i { margin-inline: auto; }
.row-file.modern { --tone: #3274cf; }
.row-file.modern i { width: calc(100% + 10px); margin: -6px -5px 4px; border-radius: 4px 4px 0 0; height: 10px; }
.info { display: grid; gap: 5px; min-width: 0; }
.row-name { display: flex; align-items: center; gap: 9px; min-width: 0; }
.row-name strong { font-weight: 600; font-size: 14.5px; transition: color .16s; }
.row-name .tag { font-size: 11px; line-height: 16px; padding: 2px 6px; flex-shrink: 0; }
.row-sub { display: flex; gap: 9px; align-items: center; color: var(--muted); font-size: 12.5px; }
.row-sub i { width: 3px; height: 3px; background: #a5adbf; border-radius: 50%; }
.edit-link { display: inline-flex; gap: 6px; align-items: center; font-size: 13px; color: #53627a; padding: 5px 0; }
.edit-link svg { width: 15px; height: 15px; }
@media (max-width: 1150px) {
  .resume-row { gap: 11px; }
  .row-preview { gap: 10px; }
}
@media (max-width: 550px) {
  .resume-row { gap: 3px; min-height: 73px; margin-right: -7px; }
  .edit-link { padding-inline: 6px; }
  .edit-link span { display: none; }
  .row-name { gap: 5px; }
  .row-name strong { font-size: 13.5px; }
  .row-file { width: 31px; height: 42px; padding: 5px 4px; }
  .row-sub { font-size: 12px; }
}
</style>
