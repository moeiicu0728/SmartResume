<script setup lang="ts">
import { computed, ref } from 'vue'
import { FileText, Upload, Search, RefreshCw, Trash2, Replace, BookOpenText } from '@lucide/vue'
import { knowledge, type KnowledgeDoc, type SearchResult } from '../../services/knowledge'
import { confirmAction, notify, errorText } from '../../composables/feedback'
import UiButton from '../../components/ui/UiButton.vue'
import UiDialog from '../../components/ui/UiDialog.vue'
import SearchBox from '../../components/ui/SearchBox.vue'

const docs = ref<KnowledgeDoc[]>([])
const categories = ref<string[]>([])
const filter = ref('')
const shown = computed(()=>docs.value.filter(d=>(d.title+d.category).toLowerCase().includes(filter.value.trim().toLowerCase())))
const error = ref('')
const busy = ref(false)
const loading = ref(true)
const dialog = ref(false)
const current = ref<KnowledgeDoc>()
const reindex = ref(false)
const category = ref('')
const license = ref('')
const size = ref(360)
const overlap = ref(60)
const query = ref('')
const scope = ref('')
const topK = ref(4)
const threshold = ref(0.54)
const generate = ref(false)
const result = ref<SearchResult>()
const searching = ref(false)
const title = computed(()=>reindex.value?'重新索引':current.value?'替换文档':'上传文档')

async function load() {
  error.value=''
  loading.value=true
  try {
    const data=await knowledge.list()
    docs.value=data.items
    categories.value=data.categories
  } catch(e) { error.value=errorText(e) }
  finally { loading.value=false }
}
void load()

function open(doc?:KnowledgeDoc, rebuild=false) {
  current.value=doc
  reindex.value=rebuild
  category.value=doc?.category || categories.value[0] || ''
  license.value=doc?.licenseNote || ''
  size.value=doc?.chunkSize ?? 360
  overlap.value=doc?.chunkOverlap ?? 60
  dialog.value=true
}

async function mutate(action:()=>Promise<unknown>,message:string) {
  if (busy.value) return
  busy.value=true
  try {
    await action()
    dialog.value=false
    notify(message)
  } catch(e) { notify(errorText(e),'error') }
  finally {
    result.value=undefined
    await load()
    busy.value=false
  }
}

function publish(event: Event) {
  const doc=current.value
  if (overlap.value>=size.value) return notify('重叠长度应小于分块大小','error')
  if (doc && reindex.value) return mutate(()=>knowledge.reindex(doc,size.value,overlap.value),'索引已更新')
  const data=new FormData(event.target as HTMLFormElement)
  const file=data.get('file')
  if (!(file instanceof File) || !file.size || file.size>10485760) return notify('请选择非空且不超过 10 MB 的文档','error')
  if (doc) {
    data.set('replaceId',doc.id)
    data.set('revision',String(doc.revision))
  }
  return mutate(()=>knowledge.upload(data),'文档已发布')
}
async function remove(doc:KnowledgeDoc) {
  if (await confirmAction('删除文档？',doc.title+' 的原文件和索引将一并删除。','删除'))
    await mutate(()=>knowledge.remove(doc),'文档已删除')
}
async function test() {
  if (!query.value.trim() || searching.value) return
  searching.value=true
  result.value=undefined
  try { result.value=await knowledge.search(query.value.trim(),scope.value,topK.value,threshold.value,generate.value) }
  catch(e) { notify(errorText(e),'error') }
  finally { searching.value=false }
}
</script>

<template>
  <div class="pile reveal">
    <div class="page-intro">
      <div><h2>知识库</h2><p>{{ docs.filter(d=>d.status==='READY').length }} 份已发布文档 · {{ categories.length }} 个分类</p></div>
      <UiButton variant="primary" :disabled="busy || loading || searching || !!error" :icon="Upload" @click="open()">上传文档</UiButton>
    </div>
    <div v-if="error" class="notice error">{{ error }} <button @click="load">重试</button></div>
    <div class="library">
      <section class="card">
        <header class="spread"><h3 class="section-title">文档列表</h3><SearchBox v-model="filter" placeholder="搜索名称或分类" /></header>
        <p v-if="loading || !shown.length" class="padded helper">{{ loading?'正在加载…':filter?'没有匹配的文档':'暂无文档，请先上传公开资料。' }}</p>
        <article v-for="d in shown" :key="d.id" class="doc">
          <span class="file"><FileText :size="19"/></span>
          <div class="info">
            <strong>{{ d.title }}</strong>
            <p class="helper">{{ d.category }} · v{{ d.revision }} · {{ d.chunks }} 个片段 <span v-if="d.status!=='READY'"> · 已停用</span></p>
            <details><summary>来源与索引</summary><p>{{ d.licenseNote }}</p><p>{{ d.model }} · {{ d.chunkSize }} 字 / 重叠 {{ d.chunkOverlap }} 字</p><p>{{ d.sourceId }}</p></details>
          </div>
          <div class="tools">
            <button v-if="d.status==='READY'" class="icon-btn" title="替换文档" :aria-label="'替换 '+d.title" :disabled="busy || searching" @click="open(d)"><Replace/></button>
            <button v-if="d.status==='READY'" class="icon-btn" title="重新索引" :aria-label="'重新索引 '+d.title" :disabled="busy || searching" @click="open(d,true)"><RefreshCw/></button>
            <button class="icon-btn remove" title="删除" :aria-label="'删除 '+d.title" :disabled="busy || searching" @click="remove(d)"><Trash2/></button>
          </div>
        </article>
      </section>
      <section class="card padded stack tester">
        <h3 class="section-title"><BookOpenText :size="18"/> 检索测试</h3>
        <form class="stack" @submit.prevent="test" @input="result=undefined">
          <fieldset class="stack" :disabled="searching || busy">
            <label class="field">检索问题<textarea class="control" rows="3" placeholder="输入想验证的求职问题" maxlength="240" v-model="query" required /></label>
            <label class="field">知识分类<select class="control" v-model="scope"><option value="">全部分类</option><option v-for="c in categories" :key="c">{{ c }}</option></select></label>
            <div class="pair">
              <label class="field">返回条数<input class="control" type="number" min="1" max="10" required v-model.number="topK"/></label>
              <label class="field">相似度阈值<input class="control" type="number" step="0.01" min="0" max="1" required v-model.number="threshold"/></label>
            </div>
            <label class="check"><input type="checkbox" v-model="generate"/>允许向外部模型发送脱敏问题和命中片段，生成建议</label>
          </fieldset>
          <UiButton type="submit" :busy="searching" :disabled="busy || !query.trim()" :icon="Search" variant="soft">开始检索</UiButton>
        </form>
        <div v-if="result" class="stack" aria-live="polite">
          <p class="helper">{{ result.model }} · 命中 {{ result.citations.length }} 个片段</p>
          <p v-if="!result.citations.length">未检索到符合阈值的知识依据。</p>
          <p v-if="result.mode==='generation_failed'">生成失败，保留检索原文。</p>
          <p v-if="result.answer" class="answer">{{ result.answer }} <small>依据 [{{ result.references.join('、') }}]</small></p>
          <article v-for="(hit,i) in result.citations" :key="hit.chunkId" class="hit">
            <div class="spread"><strong>[{{ i+1 }}] {{ hit.title }}</strong><span class="tag">{{ hit.score.toFixed(3) }}</span></div>
            <p>{{ hit.text }}</p>
            <small>v{{ hit.revision }} · {{ hit.locator }}<br/>{{ hit.chunkId }}</small>
          </article>
        </div>
      </section>
    </div>
    <UiDialog v-model="dialog" :title="title" :busy="busy" :width="510">
      <form class="stack" @submit.prevent="publish">
        <p v-if="current" class="helper">{{ current.title }} · v{{ current.revision }}，成功后切换至新版。</p>
        <template v-if="!reindex">
          <label class="field">公开文档 · 最大 10 MB<input class="control" name="file" type="file" required accept=".md,.txt,.pdf,.docx" data-autofocus/></label>
          <p class="helper">支持 Markdown、TXT（UTF-8）、PDF 和 DOCX。</p>
          <label class="field">知识分类<select name="category" class="control" v-model="category" required><option v-for="c in categories" :key="c">{{ c }}</option></select></label>
          <label class="field">来源及授权说明<input name="licenseNote" class="control" v-model.trim="license" maxlength="255" placeholder="填写作者、来源和使用范围" required/></label>
        </template>
        <div class="pair">
          <label class="field">分块大小（字）<input name="chunkSize" class="control" type="number" required min="64" max="480" v-model.number="size"/></label>
          <label class="field">重叠长度（字）<input name="chunkOverlap" class="control" type="number" required min="0" :max="size-1" v-model.number="overlap"/></label>
        </div>
        <label v-if="!reindex" class="check"><input type="checkbox" name="approved" value="true" required/>确认有权公开、索引及用于模型检索，文档不含个人信息或密钥。</label>
        <UiButton variant="primary" type="submit" :busy="busy">{{ busy?'正在建立索引…':title }}</UiButton>
      </form>
    </UiDialog>
  </div>
</template>

<style scoped>
.library { display:grid; grid-template-columns:minmax(0,1.5fr) minmax(315px,1fr); gap:20px; align-items:start }
.library > *, fieldset, .pair > * { min-width:0 }
header { padding:18px 22px; flex-wrap:wrap; gap:12px }
.doc,.hit { border-top:1px solid #e8edf5; padding:18px 22px; font-size:14px }
.doc,.tools,.tester h3,.check { display:flex; align-items:center; gap:12px }
.tools { gap:2px; margin-left:auto }
.info,.hit,.answer { min-width:0; overflow-wrap:anywhere }
.file { display:grid; place-items:center; flex:none; width:38px; height:42px; border-radius:10px; color:#4f46e5; background:#eef2ff }
details,small,.check { font-size:12px; color:#64748b; line-height:1.6 }
summary { cursor:pointer; margin-top:3px }
.remove:hover { color:#be123c }
.pair { display:grid; grid-template-columns:1fr 1fr; gap:12px }
.check { align-items:start; gap:8px }
input[type=checkbox] { margin-top:3px; accent-color:#4f46e5 }
input[type=file] { height:auto; padding:10px; max-width:100% }
.hit { padding:14px 0 0; line-height:1.7 }
.hit p { margin:8px 0; white-space:pre-line }
.answer { background:#eef2ff; padding:14px; border-radius:12px; line-height:1.7; font-size:14px }
@media(max-width:1050px){ .library {grid-template-columns:100%} .tester {grid-row:1} }
@media(max-width:550px){ .file {display:none} .doc,header {padding:14px} .doc {gap:6px} }
</style>
