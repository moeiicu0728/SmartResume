<script setup lang="ts">
import { computed, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ExternalLink } from '@lucide/vue'
import { useWorkspace } from '../../stores/workspace'
import { errorText, notify } from '../../composables/feedback'
import { tracking } from '../../services/tracking'
import { rankJobs, type Ranking } from '../../services/business'
import { source, keyword, validTerm, shortlist, snapshots, type Listing } from '../../services/jobSources'
import type { ResumeVersion } from '../../types/platform'
import UiButton from '../ui/UiButton.vue'
import UiDialog from '../ui/UiDialog.vue'

const props=defineProps<{version?:ResumeVersion; resumeId:string;valid:boolean}>()
type Reply = {jobs?:Listing[];cancelled?:boolean}
type Listener=(event:{data:Reply})=>void
const host=window as Window & {smartResumeSearch?:boolean;chrome?:{webview?:{
  postMessage:(m:string)=>void; addEventListener:(s:string,l:Listener)=>void; removeEventListener:(s:string,l:Listener)=>void
}}}
const desktop=host.smartResumeSearch?host.chrome?.webview:undefined
const workspace=useWorkspace(), router=useRouter()
const term=ref(''), busy=ref(false), saving=ref(false), live=ref<Listing[]>(), message=ref('')
const open=ref(false), chosen=ref<Listing>(), description=ref(''), pending=ref('')
const canSearch=computed(()=>validTerm(term.value.trim()))
const url=computed(()=>'https://www.zhipin.com/web/geek/job?query='+encodeURIComponent(term.value.trim()))
const saved=ref(useRoute().query.saved==='1')
const filter=ref('')
const ranks=ref<Ranking[]>([])
const ranking=ref(false)
const catalog=computed(()=>snapshots(workspace.data.jobs))
const results=computed(()=>{
  const jobs=(live.value??catalog.value).filter(job=>
    (!saved.value || (job.id && workspace.data.favorites.includes(job.id))) &&
    [job.title,job.city,job.company,job.description,...job.skills].join(' ').toLowerCase().includes(filter.value.trim().toLowerCase()))
  const matches=new Map(ranks.value.map(item=>[item.job,item.total_score]))
  const list=shortlist(jobs,props.version?.content).map(r=>({...r,score:matches.get(r.job.id||'')}))
  return list.sort((a,b)=>(b.score??-1)-(a.score??-1))
})
async function rank(){
  if(!props.version || ranking.value) return
  const id=props.version.id
  ranking.value=true
  try{
    const rows=await rankJobs(props.resumeId,id,catalog.value.map(j=>j.id!))
    if(props.version?.id===id) ranks.value=rows
  }catch(e){notify(errorText(e),'error')}
  finally{ranking.value=false}
}
async function favorite(jobId:string){
  try{await workspace.run({type:'favorite',jobId})}catch(e){notify(errorText(e),'error')}
}
watch(()=>props.version?.id,()=>{
  ranks.value=[]
  term.value=keyword(props.version?.content)
  live.value=undefined
  message.value=''
},{immediate:true})
let timer:number, searched=''
function reset(){live.value=undefined;message.value=''}
function receive({data}: {data:Reply}) {
  if(!busy.value) return
  clearTimeout(timer)
  busy.value=false
  if(data.cancelled) {reset();return}
  if(!Array.isArray(data.jobs)){message.value='实时查询失败，请核对 boss-cli 登录或打开官网。';return}
  live.value=data.jobs.filter(j=>/^[\w~-]{1,128}$/.test(j.key))
  message.value=live.value.length?'':'本次没有可核验链接的职位，请更换关键词。'
}
desktop?.addEventListener('message',receive)
onUnmounted(()=>{clearTimeout(timer);desktop?.removeEventListener('message',receive)})
function search(){
  if(!desktop || !canSearch.value || busy.value) return
  filter.value=''
  saved.value=false
  searched=term.value.trim()
  live.value=[]
  message.value=''
  busy.value=true
  timer=window.setTimeout(()=>receive({data:{}}),60000)
  desktop.postMessage('search:'+searched)
}
function choose(job:Listing) {
  chosen.value=job
  pending.value=''
  description.value=job.description ? [job.description,job.skills.join('、')].filter(Boolean).join('\n') : ''
  open.value=true
}
async function save(){
  const job=chosen.value
  if(!job || saving.value || !description.value.trim()) return
  saving.value=true
  try {
    const sourceUrl=source(job)
    const found=(await tracking.list()).find(r=>r.sourceUrl===sourceUrl && r.status==='PUBLISHED')
    if(found) notify('此职位已在跟进，已打开原记录。可在匹配页编辑岗位描述。','info')
    else {
      pending.value ||= await workspace.run({type:'newJob',title:job.title,company:job.company,
        description:[job.city,job.salary,description.value.trim()].filter(Boolean).join('\n')})||''
      if(!pending.value) throw new Error('岗位保存失败')
      await tracking.save(pending.value,{stage:'SAVED',sourceUrl})
    }
    open.value=false
    await router.push({path:'/match',query:{resume:props.resumeId||undefined,job:found?.jobId||pending.value}})
  }catch(e){notify(errorText(e),'error')}
  finally{saving.value=false}
}
</script>
<template>
  <section class="pile">
    <div class="card padded stack">
      <h3>BOSS 直聘 · 用简历找岗位</h3>
      <p class="helper">根据求职意向和技能在本地排序。对外搜索只发送下方关键词，请先核对。</p>
      <div class="actions">
        <input v-model="term" :disabled="busy" maxlength="40" class="control query" aria-label="搜索职位词" placeholder="填写职位方向，如 Java 后端"/>
        <UiButton v-if="desktop" variant="primary" :disabled="!canSearch" :busy="busy" @click="search">实时搜索</UiButton>
        <a v-if="canSearch" class="btn btn-soft" target="_blank" rel="noopener noreferrer" :href="url">在 BOSS 直聘搜索<ExternalLink/></a>
      </div>
      <p v-if="!canSearch && term" class="helper">请仅填写岗位名或技术名，勿输入联系方式。</p>
      <p v-if="!desktop" class="helper">官网结果在浏览器查看。要在此页刷新，需在桌面版配置 boss-cli。</p>
    </div>
    <div class="spread actions">
      <b>{{busy?'正在搜索…':live?'实时查询 · '+searched:'BOSS 直聘公开岗位快照 · 2026-12-30'}}</b>
      <button v-if="live && !busy" class="text-btn" @click="reset">返回公开快照</button>
    </div>
    <div v-if="!busy" class="actions">
      <input v-model="filter" class="control query" placeholder="筛选公司、城市、岗位或技能" aria-label="筛选岗位"/>
      <UiButton v-if="!live" :variant="saved?'soft':'base'" @click="saved=!saved">{{saved?'显示全部':'只看收藏'}}</UiButton>
      <UiButton v-if="valid && !live && catalog.length" variant="primary" :busy="ranking" @click="rank">按简历评分排序</UiButton>
    </div>
    <p v-if="!busy && !results.length && !message" class="notice">没有符合条件的岗位，请更换筛选条件或搜索官网。</p>
    <p class="helper">{{message || '岗位可能已下架，请以原职位为准。命中词仅用于初筛，正式评分前请补全职位要求。'}}</p>
    <article v-for="{job,hits,local,score} in results" :key="job.key" class="card padded stack">
      <div class="spread actions"><h3>{{job.title}}</h3><b class="tint">{{job.salary}}</b></div>
      <p class="helper">{{[job.company,job.city].filter(Boolean).join(' · ')}}</p>
      <p>{{job.description || job.skills.join('、') || '请打开原职位查看要求'}}</p>
      <div class="spread actions">
        <div class="chips">
          <span v-for="hit in hits" :key="hit" class="tag tag-primary">{{hit}}</span>
          <span v-if="score!=null" class="tag">摘要匹配 {{score}}%</span>
          <span v-if="local" class="tag">意向城市</span>
          <span v-if="!hits.length" class="helper">{{version?'暂无直接命中词':'选择简历后查看命中词'}}</span>
        </div>
        <div class="actions">
          <a class="text-btn" target="_blank" rel="noopener noreferrer" :href="source(job)">原职位<ExternalLink/></a>
          <button v-if="job.id" class="text-btn" @click="favorite(job.id)">{{workspace.data.favorites.includes(job.id)?'取消收藏':'收藏'}}</button>
          <RouterLink v-if="job.id" class="btn btn-soft btn-sm" :to="{path:'/match',query:{resume:resumeId||undefined,job:job.id}}">按摘要匹配</RouterLink>
          <UiButton size="sm" @click="choose(job)">补全并跟进</UiButton>
        </div>
      </div>
    </article>
    <UiDialog v-model="open" title="核对岗位要求" :busy="saving">
      <div class="stack">
        <b>{{chosen?.company}} · {{chosen?.title}}</b>
        <p class="helper">摘要可能不完整，请对照原职位粘贴完整描述。保存为私人岗位并加入待投递，不会发送简历。</p>
        <textarea v-model="description" aria-label="岗位描述" maxlength="19800" class="control" rows="8" placeholder="粘贴岗位职责与任职要求"/>
        <UiButton variant="primary" :busy="saving" :disabled="!description.trim()" @click="save">确认并进入匹配</UiButton>
      </div>
    </UiDialog>
  </section>
</template>
<style scoped>
.query{flex:1 1 230px;min-width:0}
article{overflow-wrap:anywhere}
textarea.control{height:auto}
</style>
