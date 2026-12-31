<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { onBeforeRouteLeave, onBeforeRouteUpdate, useRoute } from 'vue-router'
import { ArrowLeft, BriefcaseBusiness, Check, ChevronDown, Code2, Eye, FolderKanban, GraduationCap,
  LayoutTemplate, PenLine, Printer, Save, UserRound, WandSparkles } from '@lucide/vue'
import { useWorkspace } from '../stores/workspace'
import { blankContent, checkContent, clone, current, parseTags, sectionOptions } from '../utils/format'
import { confirmAction, errorText, notify } from '../composables/feedback'
import { mergeDraft, type Draft } from '../utils/draftMerge'
import UiDialog from '../components/ui/UiDialog.vue'
import UiButton from '../components/ui/UiButton.vue'
import UiSelect from '../components/ui/UiSelect.vue'
import EmptyState from '../components/ui/EmptyState.vue'
import TemplatePicker from '../components/resume/TemplatePicker.vue'
import EntryEditor from '../components/resume/EntryEditor.vue'
import ResumePaper from '../components/resume/ResumePaper.vue'

import { mockMode } from '../services/platform'
import { download, parseResume, downloadResume, type Parsed, VersionConflict } from '../services/business'
async function original() {
  try { await download(resume.value!.id, resume.value!.sourceFormat!) }
  catch (e) { notify(errorText(e),'error') }
}
const route = useRoute()
const workspace = useWorkspace()
const resume = computed(() => workspace.data.resumes.find(r => r.id === route.params.id))
const source = resume.value && current(resume.value)
const versionId = ref(source?.id || '')
const content = ref(source ? clone(source.content) : blankContent())
// 旧版本的工作列表只支持实习。
for(const entry of content.value.experiences) entry.type ??= 'intern'
const title = ref(resume.value?.title ?? '')
const template = ref(resume.value?.templateId ?? 'classic')
const skills = ref(content.value.skills.join('，'))
const pending = ref(false)
const error = ref('')
const preview = ref(false)
const sectionKeys = ['basics', 'education', 'experiences', 'projects', 'skills']
const sectionIcons = [UserRound, GraduationCap, BriefcaseBusiness, FolderKanban, Code2]
const open = ref(Math.max(0, sectionKeys.indexOf(String(route.query.section))))
const draft = ():Draft => ({title:title.value,template:template.value,content:content.value})
const savedState = () => JSON.stringify(draft())
const saved = ref(savedState())
const outdated = computed(() => !!resume.value && current(resume.value).id !== versionId.value)
const dirty = computed(() => outdated.value || savedState() !== saved.value)
const merging = ref(false)
const choices = ref<Record<string,'local'|'remote'>>({})
const latest = computed<Draft | undefined>(()=> {
  if(!resume.value) return
  const saved = current(resume.value)
  const data = clone(saved.content)
  for(const item of data.experiences) item.type ??= 'intern'
  return {title:resume.value.title,template:saved.templateId,content:data}
})
const comparison = computed(()=>latest.value && mergeDraft(JSON.parse(saved.value),draft(),latest.value,choices.value))
const resolved = computed(()=>comparison.value?.conflicts.every(c=>choices.value[c.field]))
function combine() {
  if(!resume.value || !latest.value || !comparison.value || !resolved.value) return
  const merged=comparison.value.draft
  versionId.value=current(resume.value).id
  saved.value=JSON.stringify(latest.value)
  title.value=merged.title
  template.value=merged.template
  content.value=merged.content
  skills.value=merged.content.skills.join('，')
  error.value=''
  merging.value=false
  notify(dirty.value?'已合并到编辑区，请核对后保存':'已同步到最新版本')
}
watch(savedState, () => {
  if (error.value) error.value = title.value.trim() ? checkContent(content.value) : '请输入简历名称'
})
const previewTitle = computed(() => title.value.trim() || '未命名简历')
watch(skills, text => { content.value.skills = parseTags(text) })

const parsing = ref(false)
const exporting = ref(false)
const parsed = ref<Parsed>()
const selectedParts = ref<string[]>([])
const candidates = computed(() => {
  const c=parsed.value?.content
  if(!c) return []
  return [
    ...Object.entries(c.basics).map(([key,value],i)=>({id:'basics.'+key,label:({name:'姓名',role:'求职意向',city:'期望城市',phone:'电话',email:'邮箱',summary:'个人简介'} as Record<string,string>)[key] || String(i),value})),
    ...Object.entries(c.education).map(([key,value])=>({id:'education.'+key,label:({school:'学校',degree:'学历',major:'专业',from:'入学月份',to:'毕业月份'} as Record<string,string>)[key] || key,value})),
    {id:'skills',label:'专业技能',value:c.skills.join('、')},
    ...(['projects','experiences'] as const).flatMap(k=>c[k].map(row=>({id:k+'/'+row.id,label:k==='projects'?'项目经历':'工作与实习',value:[row.title,row.description].join(' · ')}))),
  ].filter(item=>item.value)
})
async function parseFile() {
  if (!resume.value || parsing.value) return
  parsing.value=true
  error.value=''
  try {
    parsed.value=await parseResume(resume.value.id)
    selectedParts.value=candidates.value.map(c=>c.id)
  } catch(e) { error.value=errorText(e) }
  finally { parsing.value=false }
}
async function insertFields() {
  const input=parsed.value?.content
  if (!input || !selectedParts.value.length) return
  if(dirty.value && !await confirmAction('填入选中字段？','会替换同名字段和已导入的同一条经历，其他编辑会保留。','确认填入')) return
  const selected=new Set(selectedParts.value)
  for(const key of ['basics','education'] as const) {
    for (const [name,value] of Object.entries(input[key])) {
      if(selected.has(key+'.'+name)) Object.assign(content.value[key],{[name]:value})
    }
  }
  for(const k of ['projects','experiences'] as const) {
    for(const e of input[k]) {
      if(!selected.has(k+'/'+e.id)) continue
      const existing=content.value[k].find(row=>row.id===e.id)
      if(existing) Object.assign(existing,e)
      else content.value[k].push(clone(e))
    }
  }
  if(selected.has('skills')) skills.value=input.skills.join('，')
  parsed.value=undefined
  notify('已填入编辑区，请核实后保存版本')
}
async function exportPdf() {
  if(!resume.value || dirty.value || exporting.value) return
  const v=current(resume.value)
  if(!await confirmAction('导出 PDF？','使用「'+resume.value.title+'」V'+v.no+' 的已保存内容和模板生成 PDF。','确认导出')) return
  exporting.value=true
  try {await downloadResume(resume.value.id,v)}
  catch(e){notify(errorText(e),'error')}
  finally{exporting.value=false}
}
function focusError() {
  preview.value = false
  if (error.value.includes('月份')) {
    if (content.value.experiences.some(p => p.to && p.from > p.to)) open.value = 2
    else if (content.value.projects.some(p => p.to && p.from > p.to)) open.value = 3
    else open.value = 1
  } else if (error.value.includes('公司')) {
    open.value = content.value.experiences.some(p => !p.title.trim()) ? 2 : 3
  } else open.value = 0
  document.querySelector('#editor-top')?.scrollIntoView({ block: 'start' })
}
async function save() {
  if (!resume.value || pending.value) return
  error.value = title.value.trim() ? checkContent(content.value) : '请输入简历名称'
  if (error.value) { focusError(); return }
  if (!dirty.value) { notify('已是最新版本', 'info'); return }
  pending.value = true
  try {
    await workspace.run({
      type: 'save', resumeId: resume.value.id, versionId: versionId.value,
      content: content.value, title: title.value, templateId: template.value,
    })
    versionId.value = current(resume.value).id
    title.value = resume.value.title
    saved.value = savedState()
    notify('已保存为 V' + current(resume.value).no + '，可在历史版本中回看')
  } catch (e) {
    error.value = errorText(e)
    if (e instanceof VersionConflict) {
      try {
        await workspace.refreshResume(resume.value.id)
        choices.value={}
        merging.value=true
      } catch (reloadError) { error.value=errorText(reloadError) }
    }
  }
  finally { pending.value = false }
}
function print() { window.print() }
function warnBeforeExit(event: BeforeUnloadEvent) {
  if (dirty.value) event.preventDefault()
}
function keyboard(event: KeyboardEvent) {
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 's') {
    event.preventDefault()
    if (!document.querySelector('dialog[open]')) void save()
  }
}
function permitLeave() {
  return !dirty.value || confirmAction('放弃未保存的修改？', '此页还有未保存的内容。离开后，这些修改将丢失。', '放弃并离开', true)
}
onBeforeRouteLeave(permitLeave)
onBeforeRouteUpdate((to, from) => to.params.id === from.params.id || permitLeave())
onMounted(() => {
  window.addEventListener('beforeunload', warnBeforeExit)
  window.addEventListener('keydown', keyboard)
})
onBeforeUnmount(() => {
  window.removeEventListener('beforeunload', warnBeforeExit)
  window.removeEventListener('keydown', keyboard)
})
</script>

<template>
  <div v-if="resume" class="pile reveal">
    <div id="editor-top" class="editor-top spread">
      <div class="editor-name inline">
        <RouterLink to="/resumes" class="icon-btn" aria-label="返回我的简历"><ArrowLeft /></RouterLink>
        <div class="name-field">
          <input v-model="title" aria-label="简历名称" placeholder="输入简历名称" maxlength="128" />
          <span class="helper inline"><Check v-if="!dirty" class="good" />
            V{{ current(resume).no }} · {{ outdated ? '其他窗口已有更新' : dirty ? '有未保存的修改' : '已保存' }}
          </span>
        </div>
      </div>
      <div class="actions">
        <RouterLink v-if="!dirty" :to="'/polish?resume=' + resume.id" class="btn"><WandSparkles />AI 润色</RouterLink>
        <UiButton v-if="resume.sourceFormat" @click="original">下载原件</UiButton>
        <UiButton v-if="!mockMode && !dirty && content.basics.name" @click="exportPdf" :busy="exporting">导出 PDF</UiButton>
        <UiButton :icon="Printer" title="使用浏览器打印或另存为 PDF" @click="print">打印预览</UiButton>
        <RouterLink v-if="!mockMode && !dirty && content.basics.name" class="btn btn-soft" :to="{path:'/jobs',query:{resume:resume.id}}">找 BOSS 直聘岗位</RouterLink>
        <UiButton :icon="Save" variant="primary" :busy="pending" @click="save">保存版本</UiButton>
      </div>
    </div>
    <div v-if="error" class="notice error" role="alert">{{ error }}</div>
    <UiDialog v-model="merging" :width="680" title="合并其他窗口的修改">
      <div v-if="comparison" class="stack">
        <p>服务器已保存 V{{ current(resume).no }}。不同字段的修改会自动合并，双方都修改的内容请逐项选择。合并后请核对并手动保存。</p>
        <fieldset v-for="row in comparison.conflicts" :key="row.field" class="stack">
          <legend class="strong">{{ row.field }}</legend>
          <label v-for="option in (['local','remote'] as const)" :key="option" class="merge-option">
            <input type="radio" :name="'merge-'+row.field" :value="option" v-model="choices[row.field]" />
            <span>{{ option==='local'?'本窗口草稿':'服务器版本' }}<br/>{{ row[option] }}</span>
          </label>
        </fieldset>
      </div>
      <template #footer>
        <UiButton @click="merging=false">保留草稿</UiButton>
        <UiButton variant="primary" :disabled="!resolved" @click="combine">合并到编辑区</UiButton>
      </template>
    </UiDialog>
    <section v-if="resume.sourceFormat && !mockMode" class="card padded stack">
      <div class="spread flex-wrap gap-3">
        <div><h3 class="strong">{{ resume.sourceFormat }} 原件</h3>
          <p class="helper">本地提取候选字段，核对后再填入。未识别或不准确的内容可手动修改。</p></div>
        <UiButton variant="soft" :busy="parsing" @click="parseFile">{{ parsing?'解析中…':'解析原件' }}</UiButton>
      </div>
      <template v-if="parsed">
        <details class="helper"><summary class="cursor-pointer">查看提取正文与来源</summary>
          <p v-for="(row,index) in parsed.sections" :key="index" class="whitespace-pre-wrap break-all my-2">第 {{ row.page || row.paragraph }} {{ row.page?'页':'段' }} · {{ row.text }}</p>
        </details>
        <p v-if="!candidates.length" class="notice warn">没有识别到明确标注的字段，请参考正文填写。</p>
        <label v-for="item in candidates" :key="item.id" class="candidate">
          <input type="checkbox" v-model="selectedParts" :value="item.id" />
          <strong>{{ item.label }}</strong><span>{{ item.value }}</span>
          <small>{{ parsed.evidence[item.id.split('.')[1] || item.id] || (item.id.startsWith('education.') ? parsed.evidence.education : '') }}</small>
        </label>
        <div class="actions">
          <UiButton variant="primary" :disabled="!selectedParts.length" @click="insertFields">填入选中字段（{{ selectedParts.length }}）</UiButton>
          <UiButton @click="parsed=undefined">取消导入</UiButton>
        </div>
      </template>
    </section>
    <div v-else-if="current(resume).source === '导入草稿'" class="notice warn">Mock 模式只创建草稿，请手动填写。</div>
    <div class="segmented device-view">
      <button :aria-pressed="!preview" @click="preview = false"><PenLine />编辑内容</button>
      <button :aria-pressed="preview" @click="preview = true"><Eye />查看预览</button>
    </div>
    <div class="edit-grid" :class="{ 'show-preview': preview }">
      <form class="edit-pane" @submit.prevent="save">
        <div class="card edit-form">
          <section v-for="(label, index) in sectionOptions" :key="label">
            <button class="section-control" type="button" :aria-expanded="open === index" @click="open = open === index ? -1 : index">
              <component :is="sectionIcons[index]" />{{ label }}<ChevronDown class="ml-auto" />
            </button>
            <div v-show="open === index" class="section-body">
              <div v-if="index === 0" class="form-grid">
                <label class="field phone-wide">姓名<input v-model="content.basics.name" class="control" maxlength="64" placeholder="姓名" /></label>
                <label class="field phone-wide">求职意向<input v-model="content.basics.role" class="control" maxlength="80" placeholder="意向岗位" /></label>
                <label class="field phone-wide">联系电话<input v-model="content.basics.phone" class="control" maxlength="25" type="tel" placeholder="联系电话" /></label>
                <label class="field phone-wide">邮箱地址<input v-model="content.basics.email" class="control" maxlength="254" type="email" placeholder="邮箱地址" /></label>
                <label class="field wide">期望城市<input v-model="content.basics.city" class="control" maxlength="64" placeholder="期望工作地" /></label>
                <label class="field wide">个人简介<textarea v-model="content.basics.summary" class="control" maxlength="1000"
                  placeholder="简述你的方向、经验和优势" rows="4"></textarea></label>
              </div>
              <div v-else-if="index === 1" class="form-grid">
                <label class="wide"><input type="checkbox" v-model="content.freshGraduate" /> 应届毕业生</label>
                <label class="field wide">学校<input v-model="content.education.school" class="control" maxlength="100" /></label>
                <label class="field phone-wide">专业<input v-model="content.education.major" class="control" maxlength="80" /></label>
                <label class="field phone-wide">学历
                  <UiSelect v-model="content.education.degree" label="学历">
                    <option value="">请选择</option>
                    <option v-for="d in ['高中','专科','本科','硕士','博士']" :key="d">{{ d }}</option>
                  </UiSelect>
                </label>
                <label class="field phone-wide">入学月份<input v-model="content.education.from" class="control" type="month" /></label>
                <label class="field phone-wide">毕业月份<input v-model="content.education.to" class="control" type="month" /></label>
              </div>
              <EntryEditor v-else-if="index === 2" v-model="content.experiences" />
              <EntryEditor v-else-if="index === 3" v-model="content.projects" project />
              <div v-else class="stack">
                <label class="field">技能清单<textarea v-model="skills" rows="4" class="control" maxlength="600"
                  placeholder="填写实际掌握的技能，用逗号分隔"></textarea><span class="helper">用逗号、顿号或换行分隔各项技能。</span></label>
                <div class="chips"><span v-for="item in content.skills" :key="item" class="tag tag-primary">{{ item }}</span></div>
              </div>
            </div>
          </section>
          <section>
            <button class="section-control" type="button" :aria-expanded="open === 5" @click="open = open === 5 ? -1 : 5">
              <LayoutTemplate />简历模板<ChevronDown class="ml-auto" />
            </button>
            <div v-show="open === 5" class="section-body"><TemplatePicker v-model="template" /></div>
          </section>
        </div>
        <p class="helper">按 Ctrl / ⌘ + S 保存为新版本，或点击右上方的保存按钮。</p>
      </form>
      <div class="preview-pane card">
        <div class="spread">
          <h3 class="inline strong"><Eye />实时预览</h3>
          <UiSelect v-model="template" label="预览模板">
            <option v-for="t in workspace.data.templates" :key="t.id" :value="t.id">{{ t.name }}</option>
          </UiSelect>
        </div>
        <div class="page-area">
          <div :aria-label="previewTitle" class="document"><ResumePaper :content="content" :template="template" /></div>
        </div>
      </div>
    </div>
    <Teleport to="body">
      <div id="print-resume"><ResumePaper :content="content" :template="template" /></div>
    </Teleport>
  </div>
  <EmptyState v-else class="card" title="找不到这份简历"><RouterLink class="btn" to="/resumes">返回我的简历</RouterLink></EmptyState>
</template>

<style scoped>
.merge-option{display:flex;align-items:baseline;gap:10px;padding:12px;border:1px solid var(--border);border-radius:10px;cursor:pointer;white-space:pre-wrap;overflow-wrap:anywhere}
.merge-option:has(:checked){background:#eef2ff;border-color:#818cf8}
.merge-option input{flex-shrink:0}
.candidate { display: grid; grid-template-columns: 16px 70px minmax(0,1fr) auto; align-items: baseline; gap: 10px; font-size: 13px; cursor: pointer; overflow-wrap: anywhere; }
.candidate input { accent-color: var(--primary); }
.candidate small { color: var(--muted); }
@media (max-width:560px) { .candidate { grid-template-columns: 16px minmax(0,1fr) auto; } .candidate span { grid-area: 2/2/3/4; } }
.editor-top { flex-wrap: wrap; scroll-margin-top: calc(var(--header) + 12px); }
.editor-name { flex: 1; gap: 10px; min-width: 230px; }
.name-field input { font-size: 20px; font-weight: 630; padding: 2px 6px; width: 100%; min-width: 0; border-radius: 6px; }
.name-field input:hover, .name-field input:focus { background: #fff; }
.name-field .helper { padding-left: 6px; font-size: 12px; gap: 4px; }
.name-field svg { width: 14px; height: 14px; }
.edit-grid { display: grid; grid-template-columns: minmax(0,.94fr) minmax(0,1.06fr); align-items: start; gap: var(--gap); }
.edit-form { padding-inline: 22px; }
.edit-form section + section { border-top: 1px solid var(--line); }
.section-control { width: 100%; display: flex; align-items: center; gap: 10px; padding: 18px 0; font-size: 15px; font-weight: 600; }
.section-control svg:first-child { color: var(--primary); width: 18px; }
.section-control svg:last-child { transition: .2s; color: var(--muted); }
.section-control[aria-expanded='true'] svg:last-child { transform: rotate(180deg); }
.section-body { padding: 3px 0 24px; }
.edit-pane > p { margin: 13px 2px; font-size: 12px; }
.preview-pane { overflow: hidden; position: sticky; top: calc(var(--header) + 16px); }
.preview-pane > .spread { padding: 14px 20px; }
.preview-pane .inline > svg { color: var(--primary); }
.preview-pane :deep(select) { font-size: 13px; height: 33px; }
.page-area { padding: 21px; background: #edf0f7; max-height: calc(100dvh - var(--header) - 105px); overflow: auto; }
.document { box-shadow: 0 4px 13px #1a245414; max-width: 720px; margin: 0 auto; }
.device-view { display: none; }
@media (max-width: 1090px) {
  .edit-grid { grid-template-columns: 1fr 1fr; }
  .edit-form { padding-inline: 17px; }
  .page-area { padding: 14px; }
  .form-grid { gap: 12px; }
}
@media (max-width: 849px) {
  .device-view { display: flex; align-self: stretch; }
  .device-view button { flex: 1; padding-block: 8px; }
  .edit-grid { display: block; }
  .edit-grid:not(.show-preview) .preview-pane, .edit-grid.show-preview .edit-pane { display: none; }
  .page-area { max-height: none; }
}
@media (max-width: 650px) {
  .editor-top { gap: 14px; }
  .editor-name { flex-basis: 100%; }
  .name-field { flex: 1; }
  .name-field input { font-size: 17px; }
  .editor-top .actions { width: 100%; }
  .editor-top .actions > .btn { flex: 1; padding-inline: 7px; font-size: 12px; gap: 5px; }
}
@media (max-width: 355px) {
  .editor-top .actions > .btn svg { display: none; }
}
</style>

<style>
#print-resume { display: none; }
@media print {
  @page { size: A4; margin: 10mm; }
  body:has(#print-resume) { min-width: 0; background: white; }
  body:has(#print-resume) > :not(#print-resume) { display: none !important; }
  #print-resume { display: block; width: 100%; }
}
</style>
