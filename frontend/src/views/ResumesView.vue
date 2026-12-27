<script setup lang="ts">
import { computed, ref } from 'vue'
import { ChevronDown, Files, LayoutGrid, List, PenLine, Plus, ScanText, Upload } from '@lucide/vue'
import { useWorkspace } from '../stores/workspace'
import { current, relativeTime } from '../utils/format'
import type { Resume } from '../types/platform'
import ResumeActions, { type ResumeAction } from '../components/resume/ResumeActions.vue'
import ResumeRows from '../components/resume/ResumeRows.vue'
import ResumePaper from '../components/resume/ResumePaper.vue'
import ResumeMenu from '../components/resume/ResumeMenu.vue'
import SearchBox from '../components/ui/SearchBox.vue'
import UiButton from '../components/ui/UiButton.vue'
import EmptyState from '../components/ui/EmptyState.vue'

const workspace = useWorkspace()
const mode = ref<'grid' | 'rows'>('grid')
const sort = ref('date')
const search = ref('')
const actions = ref<InstanceType<typeof ResumeActions>>()
const open = (type: ResumeAction, resume?: Resume) => actions.value?.open(type, resume)
const items = computed(() => workspace.data.resumes
  .filter(r => (r.title + ' ' + current(r).content.basics.role).toLowerCase().includes(search.value.trim().toLowerCase()))
  .sort((a, b) => sort.value === 'date' ? b.updatedAt.localeCompare(a.updatedAt) : a.title.localeCompare(b.title, 'zh-CN')))
</script>

<template>
  <div class="pile reveal">
    <div class="page-intro">
      <div><h2>简历库 <small>{{ workspace.data.resumes.length }}</small></h2>
        <p>针对不同岗位创建简历，保留每次修改的版本。</p>
      </div>
      <div class="actions">
        <UiButton :icon="Upload" @click="open('upload')">上传简历</UiButton>
        <UiButton variant="primary" :icon="Plus" @click="open('create')">新建简历</UiButton>
      </div>
    </div>
    <div v-if="workspace.data.resumes.length" class="library-bar spread">
      <SearchBox v-model="search" placeholder="搜索简历名称或求职意向" />
      <div class="inline">
        <span class="select-box">
          <select v-model="sort" aria-label="简历排序">
            <option value="date">最近更新</option><option value="name">名称排序</option>
          </select>
          <ChevronDown />
        </span>
        <div class="segmented" role="group" aria-label="切换视图">
          <button aria-label="网格视图" :aria-pressed="mode === 'grid'" @click="mode = 'grid'"><LayoutGrid /></button>
          <button aria-label="列表视图" :aria-pressed="mode === 'rows'" @click="mode = 'rows'"><List /></button>
        </div>
      </div>
    </div>
    <EmptyState v-if="!items.length" class="card" :icon="Files" :title="search ? '没有符合条件的简历' : '创建你的第一份简历'"
      :text="search ? '换一个关键词试试。' : '从空白模板开始，逐步填写经历与技能。'">
      <UiButton v-if="search" @click="search = ''">清空搜索</UiButton>
      <UiButton v-else :icon="Plus" variant="primary" @click="open('create')">新建简历</UiButton>
    </EmptyState>
    <ResumeRows v-else-if="mode === 'rows'" :resumes="items" class="card padded" @action="open" />
    <div v-else class="resume-grid">
      <article v-for="r in items" :key="r.id" class="resume-tile card">
        <button class="preview-zone" :class="r.templateId" :aria-label="'预览' + r.title" @click="open('preview',r)">
          <span v-if="workspace.data.primaryId === r.id" class="tag tag-primary">默认简历</span>
          <div class="mini-page"><ResumePaper :content="current(r).content" :template="r.templateId" miniature /></div>
          <span class="preview-tip">预览简历</span>
        </button>
        <div class="resume-body">
          <div class="spread">
            <h3 class="truncate" :title="r.title">{{ r.title }}</h3>
            <ResumeMenu :resume="r" @action="open" />
          </div>
          <p class="helper">{{ relativeTime(r.updatedAt) }}更新 · V{{ current(r).no }} ·
            {{ workspace.data.templates.find(t => t.id === r.templateId)?.name }}</p>
          <div class="inline commands">
            <RouterLink class="btn btn-soft" :to="'/resumes/' + r.id + '/edit'"><PenLine />编辑简历</RouterLink>
            <RouterLink class="btn" :to="'/diagnosis?resume=' + r.id"><ScanText />诊断</RouterLink>
          </div>
        </div>
      </article>
      <button class="add-resume" @click="open('create')"><Plus />新建简历</button>
    </div>
    <ResumeActions ref="actions" />
  </div>
</template>

<style scoped>
.page-intro small { vertical-align: middle; margin-left: 4px; font-size: 13px; font-weight: 550; padding: 3px 9px; border-radius: 20px; background: #e9ebf3; color: #526079; }
.library-bar { gap: 12px; margin-top: 3px; }
.library-bar .search-box { width: 315px; }
.library-bar .select-box select { height: 39px; }
.segmented button { min-height: 31px; min-width: 34px; padding: 7px 10px; }
.resume-grid { display: grid; grid-template-columns: repeat(auto-fill,minmax(min(298px,100%),1fr)); gap: var(--gap); align-items: stretch; }
.resume-tile { overflow: hidden; transition: box-shadow .2s, border-color .2s; }
.resume-tile:hover { border-color: #dbdeff; box-shadow: 0 6px 20px #29398a0a; }
.preview-zone { position: relative; text-align: left; display: block; width: 100%; background: #eef0fe; height: clamp(215px, 20vw, 289px); padding-top: 24px; overflow: hidden; border-bottom: 1px solid var(--border); }
.preview-zone.minimal { background: #e9f5f3; }
.preview-zone.modern { background: #eaf1fb; }
.mini-page { width: min(72%, 255px); margin-inline: auto; box-shadow: 0 5px 24px #15225912; transition: transform .25s var(--ease); }
.preview-zone:hover .mini-page { transform: translateY(-5px); }
.preview-zone .tag { position: absolute; z-index: 1; top: 14px; left: 14px; background: #fff; box-shadow: 0 2px 8px #26398c0f; }
.preview-tip { position: absolute; inset: auto auto 16px 50%; transform: translate(-50%, 5px); opacity: 0; transition: .2s var(--ease); background: #212942e6; color: white; font-size: 12px; padding: 5px 13px; border-radius: 24px; }
.preview-zone:is(:hover,:focus-visible) .preview-tip { opacity: 1; transform: translate(-50%, 0); }
.resume-body { padding: 14px 20px 20px; }
.resume-body .spread { margin-right: -8px; }
.resume-body h3 { font-size: 16px; font-weight: 620; }
.commands { margin-top: 17px; }
.commands .btn { flex: 1; font-size: 13px; padding: 8px; min-height: 36px; }
.add-resume { padding: 32px; display: grid; justify-items: center; gap: 9px; align-content: center; border: 1.5px dashed #cdd6e6; min-height: 132px; border-radius: var(--radius); color: var(--muted); background: #ffffff94; }
.add-resume:hover { border-color: var(--primary); color: var(--primary); }
.add-resume svg { width: 26px; height: 26px; }
@media (max-width: 580px) {
  .library-bar { flex-wrap: wrap; }
  .library-bar .search-box { width: 100%; }
  .library-bar .inline { width: 100%; justify-content: space-between; }
  .resume-body { padding: 11px 16px 16px; }
}
</style>
