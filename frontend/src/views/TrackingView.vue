<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ExternalLink, Plus, Inbox } from '@lucide/vue'
import UiButton from '../components/ui/UiButton.vue'
import UiDialog from '../components/ui/UiDialog.vue'
import EmptyState from '../components/ui/EmptyState.vue'
import { useWorkspace } from '../stores/workspace'
import { mockMode } from '../services/platform'
import { importJobs, jobUrl, inbox, type Draft } from '../services/boss'
import { stages, tracking, type Progress, type TrackedJob } from '../services/tracking'
import { confirmAction, errorText, notify } from '../composables/feedback'
import { formatDate, queryString } from '../utils/format'

const desktop = window as Window & {smartResumeBoss?:boolean; chrome?:{webview?:{postMessage:(msg:string)=>void}}}
const bridge = desktop.smartResumeBoss ? desktop.chrome?.webview : undefined
const store=useWorkspace(), route=useRoute()
const rows=ref<TrackedJob[]>([]), ready=ref(false), saving=ref(false), open=ref(false)
const filter=ref(''), jobId=ref(''), step=ref<Progress>({stage:'SAVED'})
const draft=ref<Draft>({title:'',company:'',description:'',sourceUrl:''})
const choices=ref<Draft[]>([]), pick=ref(0), issue=ref('')
const versions=computed(()=>store.data.resumes.flatMap(r=>r.versions.map(v=>({id:v.id,name:r.title+' · V'+v.no}))))
const version=(id?:string)=>versions.value.find(v=>v.id===id)?.name
const visible=computed(()=>rows.value.filter(r=>!filter.value || r.stage===filter.value))
const selected=computed(()=>store.data.jobs.find(j=>j.id===jobId.value))

function edit(id='',versionId='') {
  const prev=rows.value.find(r=>r.jobId===id)
  jobId.value=id
  choices.value=[]
  issue.value=''
  draft.value={title:'',company:'',description:'',sourceUrl:prev?.sourceUrl||(selected.value?.bossKey?'https://www.zhipin.com/job_detail/'+selected.value.bossKey+'.html':'')}
  step.value={stage:prev?.stage||'SAVED',note:prev?.note||'',versionId:prev ? prev.versionId||'' : versionId}
  open.value=true
}
async function load() {
  try { rows.value=await tracking.list(); ready.value=true }
  catch(e) { ready.value=false; notify(errorText(e),'error') }
}
onMounted(async()=>{
  if (mockMode) return
  await load()
  const id=queryString(route.query.job)
  if (ready.value && id && store.data.jobs.some(j=>j.id===id)) edit(id,queryString(route.query.version))
})
async function readFile(e:Event) {
  const input=e.target as HTMLInputElement
  const file=input.files?.[0]
  input.value=''
  if (!file) return
  issue.value=''
  choices.value=[]
  try {
    if(file.size>2*1024*1024) throw new Error('文件不能超过 2 MB')
    choices.value=importJobs(await file.text())
    pick.value=0
    choose()
  } catch(e) { issue.value=errorText(e) }
}
function choose() { draft.value={...choices.value[pick.value]!} }
async function save() {
  if (saving.value) return
  saving.value=true
  issue.value=''
  try {
    if (step.value.versionId && !version(step.value.versionId)) throw new Error('请选择有效简历版本或暂不关联')
    const {title,company,description}=draft.value
    const sourceUrl=jobUrl(draft.value.sourceUrl)
    if(sourceUrl && rows.value.some(r=>r.sourceUrl===sourceUrl && r.jobId!==jobId.value))
      throw new Error('这个职位已在跟进列表中，请直接编辑原记录')
    if(!jobId.value) {
      if(!title.trim() || !description.trim()) throw new Error('请补充岗位名称和岗位描述')
      if(title.length>128 || company.length>128 || description.length>20000) throw new Error('名称或描述过长，请精简后保存')
      const id=await store.run({type:'newJob',title,company,description})
      if(!id) throw new Error('未获取到私人岗位编号')
      jobId.value=id
    }
    await tracking.save(jobId.value,{...step.value,versionId:step.value.versionId||undefined,sourceUrl:sourceUrl||undefined})
    open.value=false
    filter.value=''
    await load()
    notify('跟进记录已保存')
  } catch(e) { issue.value=errorText(e) }
  finally { saving.value=false }
}
async function remove(row:TrackedJob) {
  if (!await confirmAction('移除跟进记录？','将移除这条记录和备注，保留岗位和简历。','移除',true)) return
  try { await tracking.remove(row.jobId); await load() }
  catch(e) { notify(errorText(e),'error') }
}
</script>

<template>
  <div class="pile reveal tracker">
    <div class="page-intro">
      <div><h2>投递跟进</h2><p>记录投给哪家公司、用的哪版简历，以及对方的回复。</p></div>
      <div v-if="!mockMode" class="actions">
        <UiButton v-if="bridge" @click="bridge.postMessage('boss-follow')">查看回复与发送附件</UiButton>
        <a v-else :href="inbox" target="_blank" rel="noopener noreferrer" class="btn"><ExternalLink/>查看 BOSS 消息</a>
        <UiButton variant="primary" :icon="Plus" :disabled="!ready" @click="edit()">添加岗位</UiButton>
      </div>
    </div>
    <p class="notice">投递与回复在 BOSS 直聘完成。这里的进度由你确认，打开链接不会自动发送简历。</p>
    <p v-if="mockMode">演示模式不支持投递跟进。</p>
    <UiButton v-else-if="!ready" @click="load">重新加载跟进记录</UiButton>
    <template v-else>
      <div class="actions">
        <select v-model="filter" class="control" aria-label="筛选进度">
          <option value="">全部进度（{{rows.length}}）</option>
          <option v-for="(label,key) in stages" :key="key" :value="key">{{label}}（{{rows.filter(r=>r.stage===key).length}}）</option>
        </select>
      </div>
      <EmptyState v-if="!visible.length" class="card" :icon="Inbox" :title="filter?'暂无该进度的岗位':'还没有跟进记录'"
        text="添加职位描述或导入 boss-cli 岗位 JSON，也可以从匹配报告开始跟进。">
        <RouterLink class="btn" to="/jobs">浏览岗位</RouterLink>
      </EmptyState>
      <article v-for="row in visible" :key="row.jobId" class="card padded">
        <div class="spread actions">
          <div><h3>{{row.title}} <span class="tag tag-primary">{{stages[row.stage]}}</span></h3>
            <p class="helper">{{[row.company,version(row.versionId) || (row.versionId?'简历已归档':''),formatDate(row.updatedAt)].filter(Boolean).join(' · ')}}</p>
          </div>
          <div class="actions">
            <a v-if="row.sourceUrl" :href="row.sourceUrl" target="_blank" rel="noopener noreferrer" class="text-btn">原职位<ExternalLink/></a>
            <template v-if="row.status==='PUBLISHED'">
              <RouterLink class="btn btn-sm" :to="{path:'/match',query:{job:row.jobId}}">匹配简历</RouterLink>
              <UiButton size="sm" variant="soft" @click="edit(row.jobId)">更新进度</UiButton>
            </template>
            <span v-else class="helper">岗位已下架</span>
            <button class="text-btn subtle" @click="remove(row)">移除</button>
          </div>
        </div>
        <p v-if="row.note" class="memo">{{row.note}}</p>
      </article>
    </template>
    <UiDialog v-model="open" :title="jobId?'更新投递进度':'添加跟进岗位'" :busy="saving" :width="570">
      <form class="track-form" @submit.prevent="save">
        <template v-if="!jobId">
          <label class="field">从 boss-cli 导入（可选，只在本机预览）<input type="file" accept=".json" @change="readFile"/></label>
          <select v-if="choices.length>1" v-model="pick" class="control" aria-label="选择导入的职位" @change="choose">
            <option v-for="(job,i) in choices" :key="i" :value="i">{{job.title}} · {{job.company}}</option>
          </select>
          <div class="pair">
            <label class="field">岗位名称<input v-model.trim="draft.title" class="control" required maxlength="128"/></label>
            <label class="field">公司<input v-model.trim="draft.company" class="control" maxlength="128"/></label>
          </div>
          <label class="field">岗位描述<textarea v-model.trim="draft.description" required class="control" rows="4" maxlength="20000" placeholder="粘贴职责和要求，导入文件缺少描述时请手动补充"/></label>
        </template>
        <h3 v-else>{{selected?.title}}</h3>
        <label class="field">BOSS 直聘职位链接（选填）<input v-model.trim="draft.sourceUrl" class="control" placeholder="https://www.zhipin.com/job_detail/…"/></label>
        <div class="pair">
          <label class="field">实际进度<select v-model="step.stage" class="control">
            <option v-for="(label,key) in stages" :key="key" :value="key">{{label}}</option>
          </select></label>
          <label class="field">简历版本<select v-model="step.versionId" class="control">
            <option value="">暂不关联</option>
            <option v-if="step.versionId && !version(step.versionId)" disabled :value="step.versionId">版本不可用，请重选</option>
            <option v-for="v in versions" :key="v.id" :value="v.id">{{v.name}}</option>
          </select></label>
        </div>
        <label class="field">回复与备注<textarea v-model.trim="step.note" rows="2" maxlength="500" class="control" placeholder="记录下一步，避免填写联系人的私人信息"/></label>
        <p v-if="issue" role="alert" class="notice warn">{{issue}}</p>
        <UiButton type="submit" variant="primary" :busy="saving">保存记录</UiButton>
      </form>
    </UiDialog>
  </div>
</template>
<style scoped>
.track-form{display:grid;gap:16px}
.pair{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
.track-form :is(input,textarea,select,label){min-width:0;max-width:100%}
.track-form textarea{height:auto;resize:vertical}
.tracker :is(h3,.memo){overflow-wrap:anywhere}
.memo{margin-top:14px;white-space:pre-wrap;font-size:14px;color:#475569}
.actions>select{width:auto}
@media(max-width:540px){.pair{grid-template-columns:minmax(0,1fr)}}
</style>
