<script setup lang="ts">
import { computed, ref } from 'vue'
import { mockMode } from '../../services/platform'
import { useRouter } from 'vue-router'
import { Check, FileText, History, PenLine, RotateCcw, UploadCloud, X } from '@lucide/vue'
import { useWorkspace } from '../../stores/workspace'
import type { Resume, TemplateId } from '../../types/platform'
import { current, formatDate, targetOf } from '../../utils/format'
import { confirmAction, errorText, notify } from '../../composables/feedback'
import UiDialog from '../ui/UiDialog.vue'
import UiButton from '../ui/UiButton.vue'
import TemplatePicker from './TemplatePicker.vue'
import ResumePaper from './ResumePaper.vue'

export type ResumeAction = 'create' | 'upload' | 'rename' | 'preview' | 'versions' | 'archive' | 'primary' | 'duplicate'
const headings = { create: '新建简历', upload: '上传简历', rename: '重命名简历', preview: '简历预览', versions: '历史版本' }
const workspace = useWorkspace()
const router = useRouter()
const visible = ref(false)
const action = ref<keyof typeof headings>('create')
const title = ref('')
const template = ref<TemplateId>('classic')
const error = ref('')
const busy = ref(false)
const file = ref<File>()
const dragging = ref(false)
const selectedId = ref('')
const versionId = ref('')
const selected = computed(() => workspace.data.resumes.find(r => r.id === selectedId.value))
const version = computed(() => selected.value?.versions.find(v => v.id === versionId.value))
const preview = computed(() => action.value === 'preview' || action.value === 'versions')

async function open(type: ResumeAction, resume?: Resume) {
  if (type === 'archive' || type === 'primary' || type === 'duplicate') {
    if (!resume) return
    if (type === 'archive' && !await confirmAction('移除简历？', '将移除「' + resume.title + '」及所有版本，关联的分析记录将不再显示。此操作无法撤销。', '确认移除', true)) return
    try {
      await workspace.run({ type, resumeId: resume.id })
      notify({ archive: '简历已移除', primary: '已设为默认简历', duplicate: '已创建简历副本' }[type])
    } catch (e) { notify(errorText(e), 'error') }
    return
  }
  action.value = type
  selectedId.value = resume?.id ?? ''
  versionId.value = resume ? current(resume).id : ''
  title.value = resume?.title ?? ''
  template.value = resume?.templateId || workspace.data.templates[0]?.id || 'classic'
  file.value = undefined
  error.value = ''
  dragging.value = false
  visible.value = true
}
defineExpose({ open })

function selectFile(files?: FileList | null) {
  dragging.value = false
  if (!files?.length) return
  file.value = undefined
  const item = files[0]!
  if (files.length > 1) error.value = '一次只能选择一份简历'
  else if (!/\.(pdf|docx)$/i.test(item.name)) error.value = '仅支持 PDF、DOCX 格式'
  else if (!item.size || item.size > 10 * 1024 * 1024) error.value = '文件不能为空或超过 10 MB'
  else {
    file.value = item
    error.value = ''
    title.value = item.name.replace(/\.[^.]+$/, '').slice(0, 128)
  }
}

async function submit() {
  if (busy.value) return
  if (!title.value.trim()) { error.value = '请输入简历名称'; return }
  if (action.value === 'upload' && !file.value) { error.value = '请选择要导入的文件'; return }
  busy.value = true
  error.value = ''
  try {
    if (action.value === 'rename' && selected.value) {
      await workspace.run({ type: 'rename', resumeId: selected.value.id, title: title.value })
      notify('已更新简历名称')
    } else {
      const id = await workspace.run({ type: 'create', title: title.value, templateId: template.value, file: file.value })
      await router.push('/resumes/' + id + '/edit')
    }
    visible.value = false
  } catch (e) { error.value = errorText(e) }
  finally { busy.value = false }
}

async function restore() {
  if (!selected.value || !version.value || busy.value) return
  const resume = selected.value
  const old = version.value
  if (!await confirmAction('恢复至 V' + old.no + '？', '将使用所选版本的内容和模板创建新版本，现有版本全部保留。', '确认恢复')) return
  try {
    busy.value = true
    await workspace.run({ type: 'restore', ...targetOf(resume), selectedId: old.id })
    visible.value = false
    notify('已恢复并创建新版本')
  } catch (e) { error.value = errorText(e) }
  finally { busy.value = false }
}
</script>

<template>
  <UiDialog v-model="visible" :title="headings[action]" :width="preview ? 790 : 480" :busy="busy">
    <div v-if="preview && selected && version" class="version-preview">
      <div v-if="action === 'versions'" class="version-list">
        <button v-for="v in selected.versions" :key="v.id" type="button"
          :aria-pressed="v.id === version.id" @click="versionId = v.id">
          <span class="inline">V{{ v.no }} · {{ v.source }} <Check v-if="v.id === version.id" /></span>
          <span class="small muted">{{ formatDate(v.createdAt) }}</span>
        </button>
      </div>
      <div class="version-paper">
        <ResumePaper :content="version.content" :template="version.templateId" />
      </div>
    </div>
    <form v-else id="resume-form" class="stack" @submit.prevent="submit">
      <template v-if="action === 'upload'">
        <div v-if="file" class="spread file-row">
          <FileText class="tint" /><strong class="truncate flex-1">{{ file.name }}</strong>
          <button type="button" class="icon-btn" aria-label="移除附件" @click="file = undefined; title = ''"><X /></button>
        </div>
        <label v-else class="dropzone" :class="{ dragging }"
          @drop.prevent="selectFile($event.dataTransfer?.files)" @dragover.prevent="dragging = true" @dragleave="dragging = false">
          <input type="file" aria-label="选择简历文件" accept=".docx,.pdf"
            @change="selectFile(($event.target as HTMLInputElement).files); ($event.target as HTMLInputElement).value = ''" />
          <UploadCloud /><strong>点击选择或拖入简历文件</strong><span class="helper">PDF / DOCX，最大 10 MB</span>
        </label>
        <p v-if="mockMode" class="notice warn">Mock 模式仅使用文件名创建空白草稿，不会上传或解析正文。请在编辑器中手动填写。</p>
        <p v-else class="notice">原件将保存在私人简历库。创建草稿后可在编辑器解析原件，逐项核对后再保存。</p>
      </template>
      <label v-if="action !== 'upload' || file" class="field">
        简历名称
        <input v-model="title" type="text" maxlength="128" class="control" data-autofocus placeholder="例如，前端开发工程师 · 校招版" />
      </label>
      <div v-if="action === 'create' || file" class="field">选择模板<TemplatePicker v-model="template" /></div>
    </form>
    <p v-if="error" class="danger mt-3" role="alert">{{ error }}</p>
    <template #footer>
      <template v-if="preview && selected">
        <UiButton v-if="action === 'preview'" :icon="History" @click="action = 'versions'">版本记录</UiButton>
        <UiButton v-if="version && version.id !== current(selected).id" :icon="RotateCcw" variant="primary" :busy="busy" @click="restore">恢复此版本</UiButton>
        <RouterLink v-else class="btn btn-primary" :to="'/resumes/' + selected.id + '/edit'" @click="visible = false">
          <PenLine />编辑简历
        </RouterLink>
      </template>
      <template v-else>
        <UiButton :disabled="busy" @click="visible = false">取消</UiButton>
        <UiButton variant="primary" type="submit" form="resume-form" :busy="busy" :disabled="action === 'upload' && !file">
          {{ action === 'rename' ? '保存' : action === 'upload' ? '创建草稿' : '开始编辑' }}
        </UiButton>
      </template>
    </template>
  </UiDialog>
</template>

<style scoped>
.dropzone { cursor: pointer; position: relative; display: grid; place-items: center; gap: 5px; padding: 33px 10px; border-radius: 13px; border: 1.5px dashed #c9ccfa; background: #fafaff; color: #33415e; }
.dropzone:hover, .dropzone.dragging, .dropzone:focus-within { border-color: var(--primary); background: var(--tint); }
.dropzone input { cursor: pointer; position: absolute; inset: 0; width: 100%; opacity: 0; }
.dropzone svg { width: 34px; height: 34px; color: var(--primary); margin-bottom: 8px; }
.file-row { background: var(--page); border-radius: 10px; padding: 12px; }
.version-preview { display: flex; align-items: start; gap: 14px; }
.version-paper { flex: 1; padding: 18px; background: #eef1f7; border-radius: 10px; }
.version-list { flex: none; display: grid; gap: 9px; width: 161px; position: sticky; top: 0; max-height: 56dvh; overflow: auto; }
.version-list button { text-align: left; border: 1px solid var(--border); border-radius: 9px; padding: 9px 12px; white-space: nowrap; }
.version-list button[aria-pressed='true'] { background: #f6f6ff; border-color: #bcb9fc; color: var(--primary); }
.version-list svg { width: 15px; }
@media (max-width: 640px) {
  .version-preview { flex-direction: column; }
  .version-paper { width: 100%; padding: 8px; }
  .version-list { width: 100%; display: flex; background: white; top: -6px; padding-block: 4px; z-index: 1; }
}
</style>
