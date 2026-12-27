import axios from 'axios'
import { reportPath } from '../utils/format'
import type { Diagnosis, PolishReport, Report, ResumeContent, MatchReport } from '../types/platform'

interface SavedReview {
  id:string
  details:Diagnosis | PolishReport
}
export interface Parsed {
  content: ResumeContent
  evidence: Record<string,string>
  sections: {page?: number; paragraph?:number; text:string}[]
}

export function parseResume(id:string) {
  return api<Parsed>('/resumes/'+id+'/parse','POST')
}
export async function downloadResume(id:string,version:ResumeVersion) {
  const blob=await api<Blob>('/resumes/'+id+'/pdf','POST',{versionId:version.id,confirmed:true},true)
  saveBlob(blob,'resume-v'+version.no+'.pdf')
}
export type Ranking = {job:string;revision:number;total_score:number;matched_skills:string[];missing_evidence:string[]}
export function rankJobs(resumeId:string,versionId:string,jobIds:string[]) {
  return api<Ranking[]>('/recommendations','POST',{resumeId,versionId,jobIds})
}

function messages(userId:string,reports:Report[]) {
  return reports.slice(0,10).map(r=>({
    id:r.id, title:({MATCH:'匹配报告',DIAGNOSIS:'简历诊断',POLISH:'润色建议'}[r.type])+'已生成',
    text:r.resumeTitle+' · V'+r.versionNo, createdAt:r.createdAt, to:reportPath(r),
    read:sessionStorage.getItem('sr:read:'+userId+':'+r.id)==='1',
  }))
}
import {toMatchReport,type SavedMatch} from './matching'
import type { ChatEvent, Job, PlatformService, Profile, Resume, ResumeVersion, Workspace } from '../types/platform'

const client = axios.create({ baseURL: '/api/v1', timeout: 20000 })
let token = ''
let avatar = ''
let state: Workspace | null = null
let pinnedId = ''
function clear() {
  token = ''
  state = null
  pinnedId = ''
  if (avatar) URL.revokeObjectURL(avatar)
  avatar = ''
}

export class VersionConflict extends Error {
  constructor() { super('简历已在其他窗口更新，请核对并合并修改') }
}

export async function api<T>(path: string, method = 'GET', data?: unknown, binary = false, cursor?:number): Promise<T> {
  const auth = token
  try {
    const result = await client.request({ method, url: path, data, timeout: path.startsWith('/admin/knowledge') || ['/matches','/reviews','/recommendations','/advice'].includes(path) || path.startsWith('/resumes/') ? 45000 : 20000, responseType: binary ? 'blob' : 'json',
      headers: auth ? { Authorization: 'Bearer ' + auth, 'Last-Event-ID':cursor } : {} })
    if (auth !== token) throw new Error('会话已切换')
    return binary ? result.data : result.data.data
  } catch (error) {
    if (!axios.isAxiosError(error)) throw error
    if (error.response?.status === 401 && auth && auth === token) {
      clear()
      location.replace('/login')
    }
    if (error.response?.status === 409 && error.response.data?.code === 'VERSION_CONFLICT' && path.endsWith('/versions')) throw new VersionConflict()
    if (error.response?.data instanceof Blob) {
      const payload=await error.response.data.text()
      if (payload.startsWith('{')) throw new Error(JSON.parse(payload).message || '下载失败')
    }
    throw new Error(error.response?.data?.message || '请求未完成，请检查服务连接后重试')
  }
}

export async function all<T>(path: string): Promise<T[]> {
  const rows: T[] = []
  for (let page = 1; ; page++) {
    const data = await api<{items:T[]; total:number}>(path + (path.includes('?') ? '&' : '?') + 'size=100&page=' + page)
    rows.push(...data.items)
    if (!data.items.length || rows.length >= data.total) return rows
  }
}

export type JobRow = Job & { favorite: boolean; visibility: string; status: string; revision: number }
const labels: Record<string, ResumeVersion['source']> = {
  CREATE: '新建', UPLOAD: '导入草稿', COPY: '复制', RESTORE: '恢复', META: '编辑', EDIT: '编辑', POLISH:'润色',
}

type ResumeDetail = Omit<Resume,'versions'> & { current: ResumeVersion }

function normalizeVersion(v:ResumeVersion) {
  return {...v, source:labels[v.source] || '编辑' as const}
}

// 写入接口返回事务内的权威快照。只合并此简历，避免每次保存重新下载全部历史和岗位。
function mergeSaved(workspace:Workspace, {current,...meta}:ResumeDetail):Workspace {
  const previous=workspace.resumes.find(r=>r.id===meta.id)?.versions ?? []
  const latest=previous[0]?.no ?? 0
  if (latest>=current.no) return workspace
  if (latest+1!==current.no) throw new VersionConflict()
  const saved={...meta, versions:[normalizeVersion(current), ...previous]}
  const rows=[saved,...workspace.resumes.filter(r=>r.id!==meta.id)]
    .sort((a,b)=>b.updatedAt.localeCompare(a.updatedAt)||b.id.localeCompare(a.id,undefined,{numeric:true}))
  return {...workspace,resumes:rows,primaryId:pinnedId || rows[0]!.id}
}

function toReview({details,id,...meta}:SavedReview):Report {
  return {...details,...meta,id:'review-'+id}
}

async function resumes() {
  const list = await all<Resume>('/resumes')
  await Promise.all(list.map(async r => {
    const versions = await all<ResumeVersion>('/resumes/' + r.id + '/versions')
    r.versions = versions.map(normalizeVersion)
  }))
  return list
}
async function load() {
  const [user, preferences, templates, list, rows, conversations, matches, reviews] = await Promise.all([
    api<Profile & {hasAvatar:boolean; primaryId?:string}>('/me'), api<Workspace['preferences']>('/me/preferences'),
    api<Workspace['templates']>('/templates'), resumes(), all<JobRow>('/jobs'), api<Workspace['conversations']>('/conversations'), all<SavedMatch>('/matches'), all<SavedReview>('/reviews'),
  ])
  if (user.hasAvatar) {
    if (!avatar) avatar = URL.createObjectURL(await api<Blob>('/me/avatar','GET',undefined,true))
    user.avatar = avatar
  }
  const jobs = rows.map(j => ({ ...j, private: j.visibility === 'PRIVATE', bonus: j.bonus || [], mark: 'building', color: '#4F46E5' }))
  const reports:Report[] = [...matches.map(toMatchReport), ...reviews.map(toReview)]
    .sort((a,b)=>b.createdAt.localeCompare(a.createdAt))
  pinnedId = user.primaryId || ''
  state = { user, preferences, templates, resumes: list, jobs, favorites: rows.filter(j => j.favorite).map(j => j.id),
    primaryId: user.primaryId || list[0]?.id || '', reports, notifications:messages(user.id,reports), conversations, starters: ['帮我看看简历有哪些问题','比较一下修改前后的简历','帮我找几个适合我的 Java 岗位','针对这个岗位优化我的简历'] }
  return state
}

export async function download(id: string, format: string) {
  const blob = await api<Blob>('/resumes/' + id + '/file', 'GET', undefined, true)
  saveBlob(blob,'resume.' + format.toLowerCase())
}
function saveBlob(blob:Blob,filename:string) {
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = filename
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 10000)
}

export const business: PlatformService = {
  session: () => state,
  async refreshResume(id) {
    const session = token
    const result = await api<ResumeDetail>('/resumes/'+id)
    const versions = await all<ResumeVersion>('/resumes/'+id+'/versions')
    if (!state || session !== token) throw new Error('会话已切换')
    if (result.current.id!==versions[0]?.id) throw new Error('简历正在其他窗口保存，请稍后重试')
    const updated = {...result, versions:versions.map(normalizeVersion)}
    state = {...state, resumes:state.resumes.map(r=>r.id===id?updated:r)}
    return state
  },
  async signIn(input) {
    if (input.type === 'demo') throw new Error('请使用真实账号登录')
    clear()
    const { email, password } = input
    if (input.type === 'register') await api('/auth/register','POST',{ email, password, displayName: input.displayName })
    token = (await api<{accessToken:string}>('/auth/login','POST',{email,password})).accessToken
    try { return await load() } catch (e) { clear(); throw e }
  },
  async signOut() {
    try { if (token) await api('/auth/logout','POST') } finally { clear() }
  },
  async execute(c) {
    if (!state) throw new Error('请重新登录')
    const userToken = token
    const r = 'resumeId' in c ? state.resumes.find(row => row.id === c.resumeId) : undefined
    const path = '/resumes/' + r?.id
    const baseRevision = r?.versions[0]?.no
    if (r && 'versionId' in c && r.versions[0]?.id !== c.versionId) throw c.type==='save' ? new VersionConflict() : new Error('简历已更新，请重新打开')
    let id: string | undefined
    let saved: ResumeDetail | undefined
    if ('resumeId' in c && !r) throw new Error('简历不可用，请刷新后重试')
    switch (c.type) {
      case 'read': {
        for(const n of state.notifications) if (!c.id || n.id===c.id) sessionStorage.setItem('sr:read:'+state.user.id+':'+n.id,'1')
        state={...state,notifications:messages(state.user.id,state.reports)}
        return {workspace:state}
      }
      case 'diagnose':
      case 'polish': {
        const job=c.type==='polish' && c.jobId ? state.jobs.find(j=>j.id===c.jobId) : undefined
        if (c.type==='polish' && c.jobId && !job) throw new Error('目标岗位已不可用')
        const result=await api<{id:string}>('/reviews','POST',{resumeId:c.resumeId,versionId:c.versionId,
          ...(c.type==='polish' ? {type:'POLISH',jobId:job?.id,revision:job?.revision,style:c.style,scope:c.scope} : {type:'DIAGNOSIS'})})
        id='review-'+result.id
        break
      }
      case 'apply': {
        const report=state.reports.find(item=>item.id===c.reportId)
        if (report?.type!=='POLISH' || !report.verified) throw new Error('请先生成并核对润色建议')
        saved=await api<ResumeDetail>('/resumes/'+report.resumeId+'/apply','POST',
          {reviewId:report.id.slice(7),baseRevision:report.versionNo,accepted:c.accepted})
        id=saved.id
        break
      }
      case 'newChat': id=(await api<{id:string}>('/conversations','POST')).id; break
      case 'renameChat': await api('/conversations/'+c.id,'PATCH',{title:c.title}); break
      case 'forgetMemory': await api('/me/memory','DELETE'); break
      case 'clearContext': await api('/conversations/'+c.id+'/memory','DELETE'); break
      case 'deleteChat': await api('/conversations/'+c.id,'DELETE'); break
      case 'append': {
        // Java 负责持久化，前端只合并本次流式展示状态。
        state = {...state,conversations:state.conversations.map(chat=>chat.id===c.id?
          {...chat,resumeId:c.messages[0]?.attachment?.resumeId,versionId:c.messages[0]?.attachment?.versionId,
            summarized:c.messages[1]?.summarized ?? chat.summarized,step:c.messages[1]?.step,
            jobId:c.messages[0]?.jobId,taskStatus:c.messages[1]?.status==='waiting'?'WAITING_INPUT':c.messages[1]?.status==='complete'?'SUCCEEDED':c.messages[1]?.status==='cancelled'?'CANCELLED':'FAILED',
            title:chat.messages.length?chat.title:c.messages[0]!.text.slice(0,32),
            updatedAt:new Date().toISOString(),messages:[...chat.messages,...c.messages]}:chat)}
        return {workspace:state}
      }
      case 'account': await api('/me','PATCH',{displayName:c.displayName,preferences:c.preferences}); break
      case 'avatar': {
        const form = new FormData()
        form.append('file',c.file)
        await api('/me/avatar','POST',form)
        if (avatar) URL.revokeObjectURL(avatar)
        avatar = ''
        break
      }
      case 'create': {
        const { title, templateId, file } = c
        const form = new FormData()
        if (file) { form.append('file',file); form.append('title',title); form.append('templateId',templateId) }
        saved = await api<ResumeDetail>(file ? '/resumes/upload' : '/resumes','POST',file ? form : { title,templateId })
        id = saved.id
        break
      }
      case 'duplicate':
        saved = await api<ResumeDetail>(path+'/copy','POST')
        id = saved.id
        break
      case 'primary':
        await api(path+'/primary','PUT')
        pinnedId = c.resumeId
        state = {...state,primaryId:pinnedId}
        return {workspace:state}
      case 'archive': await api(path+'?baseRevision='+baseRevision,'DELETE'); break
      case 'rename': saved=await api<ResumeDetail>(path,'PATCH',{baseRevision,title:c.title}); break
      case 'save': saved=await api<ResumeDetail>(path+'/versions','POST',{baseRevision,title:c.title,templateId:c.templateId,content:c.content}); break
      case 'restore': saved=await api<ResumeDetail>(path+'/restore','POST',{baseRevision,versionId:c.selectedId}); break
      case 'match': {
        const job=state.jobs.find(j=>j.id===c.jobId)
        if (!job?.revision || !r) throw new Error('请选择有效简历和岗位')
        id=(await api<{id:string}>('/matches','POST',{resumeId:r.id,versionId:c.versionId,jobId:job.id,revision:job.revision})).id
        break
      }
      case 'deleteReport': await api(c.id.startsWith('review-')?'/reviews/'+c.id.slice(7):'/matches/'+c.id,'DELETE');break
      case 'removeJob': await api('/jobs/private/'+c.jobId+'?revision='+c.revision,'DELETE'); break
      case 'newJob': {
        const path = '/jobs/private'+(c.jobId?'/'+c.jobId:'')
        id = (await api<Job>(path,c.jobId?'PATCH':'POST',{title:c.title,company:c.company,description:c.description,revision:c.revision})).id
        break
      }
      case 'favorite': {
        const remove = state.favorites.includes(c.jobId)
        await api('/jobs/'+c.jobId+'/favorite',remove?'DELETE':'PUT')
        state = {...state, favorites: remove ? state.favorites.filter(v => v!==c.jobId) : [...state.favorites,c.jobId]}
        return {workspace:state}
      }
      default: { const unknown:never=c; throw new Error('无法识别的操作 '+String(unknown)) }
    }
    if (token !== userToken) throw new Error('会话已切换')
    if (saved) {
      state = mergeSaved(state,saved)
      return {workspace:state,id}
    }
    if (c.type==='match'||c.type==='diagnose'||c.type==='polish'||c.type==='deleteReport') {
      // 报告只更新受影响的类型，保持其他会话、未保存草稿与简历列表不变。
      const match=c.type==='match'||(c.type==='deleteReport'&&!c.id.startsWith('review-'))
      const fresh=match ? (await all<SavedMatch>('/matches')).map(toMatchReport)
        : (await all<SavedReview>('/reviews')).map(toReview)
      if (token!==userToken) throw new Error('会话已切换')
      const reports=[...fresh,...state.reports.filter(r=>(r.type==='MATCH')!==match)]
        .sort((a,b)=>b.createdAt.localeCompare(a.createdAt))
      state={...state,reports,notifications:messages(state.user.id,reports)}
      return {workspace:state,id}
    }
    if (['newChat','renameChat','clearContext','deleteChat','forgetMemory'].includes(c.type)) {
      // 会话相关操作无需重新下载简历全文和所有历史版本。
      const [conversations, preferences] = await Promise.all([
        api<Workspace['conversations']>('/conversations'),
        c.type === 'forgetMemory' ? api<Workspace['preferences']>('/me/preferences') : state.preferences,
      ])
      if (token !== userToken) throw new Error('会话已切换')
      state = { ...state, conversations, preferences }
      return { workspace:state, id }
    }
    return {workspace:await load(),id}
  },
  recommendations({versionId}) {
    // 工作台只复用本版本评过的在招岗位，实时批量评分由岗位推荐页发起。
    if(!state) return []
    const jobs=new Map(state.jobs.filter(j=>!j.private).map(j=>[j.id,j]))
    const latest=new Map<string,MatchReport>()
    for (const row of state.reports) {
      if(row.type!=='MATCH'||row.versionId!==versionId||latest.has(row.job.id)) continue
      const job=jobs.get(row.job.id)
      if(job && job.revision===row.job.revision) latest.set(job.id,{...row,job})
    }
    return [...latest.values()].sort((a,b)=>b.score-a.score || a.job.id.localeCompare(b.job.id))
  },
  async *stream(chatId, message, signal): AsyncGenerator<ChatEvent> {
    let run = ''
    let seq = 0
    let received = ''
    const auth = token
    const abort = () => { if (run && token===auth) void api('/runs/'+run+'/cancel','POST').catch(()=>undefined) }
    signal.throwIfAborted()
    signal.addEventListener('abort',abort,{once:true})
    // 只重读本人任务。网络中断时绝不重发付费的 POST 请求。
    async function* recover():AsyncGenerator<ChatEvent> {
      type Progress = {runId:string;conversationId:string;status:string;text?:string;resultRef?:string;
        events:{seq:number;event:string;tool?:string;summary?:string;status?:string}[]}
      yield {type:'tool_finished',label:'正在恢复连接…'}
      const until = Date.now()+135000
      let errors=0
      while (Date.now()<until && auth===token) {
        await new Promise(resolve=>setTimeout(resolve,Math.min(2500,650*(1+errors))))
        signal.throwIfAborted()
        let task:Progress
        try {
          task=await api<Progress>('/runs/'+(run || 'by-key/'+message.id),'GET',undefined,false,seq)
          errors=0
        } catch (e) { if(++errors>=4) throw e; continue }
        if (task.conversationId!==chatId || (run && task.runId!==run)) throw new Error('任务归属不符')
        run=task.runId
        for(const e of task.events) {
          if(e.seq<=seq) continue
          seq=e.seq
          if(e.event==='tool_completed') yield {type:'tool_finished',label:e.tool+' · '+(e.status==='ok'?'完成':'未完成')}
          else if(e.summary) yield {type:'tool_finished',label:e.summary}
        }
        if (['RUNNING','QUEUED'].includes(task.status)) continue
        if (!['SUCCEEDED','WAITING_INPUT'].includes(task.status)) throw new Error(task.text || '任务未完成')
        if (!task.text?.startsWith(received)) throw new Error('回答已变化，请重新打开会话')
        yield { type:'delta',text:task.text.slice(received.length) }
        yield { type:'completed',exportId:task.resultRef,waiting:task.status==='WAITING_INPUT' }
        return
      }
      throw new Error('请重新打开会话查看结果')
    }
    try {
      let res:Response
      try {
        res = await fetch('/api/v1/conversations/'+chatId+'/stream',{
        method:'POST',signal:AbortSignal.timeout(150000),headers:{'Content-Type':'application/json',Accept:'text/event-stream, application/json',Authorization:'Bearer '+token},
        body:JSON.stringify({message:message.text,requestKey:message.id,goal:message.goal||undefined,
          jobId:message.jobId||undefined,resumeId:message.attachment?.resumeId,versionId:message.attachment?.versionId,
          clearResume:!message.attachment,clearJob:!message.jobId,confirmedExport:message.confirmedExport||false})
      })
      } catch {
        signal.throwIfAborted()
        yield* recover()
        return
      }
      if (auth!==token) throw new Error('会话已切换')
      if (res.status===401) {clear(); location.replace('/login')}
      if (!res.ok || !res.body) throw new Error((await res.json()).message || '无法启动助手')
      const reader = res.body.pipeThrough(new TextDecoderStream()).getReader()
      let pending=''
      for (;;) {
        const chunk=await reader.read().catch(()=>null)
        if (!chunk || chunk.done) {
          signal.throwIfAborted()
          yield* recover()
          return
        }
        pending+=chunk.value
        const frames=pending.split(/\r?\n\r?\n/)
        pending=frames.pop()!
        for (const frame of frames) {
          const event=frame.match(/^event: (.+)$/m)?.[1]
          const raw=frame.match(/^data: (.+)$/m)?.[1]
          if (!event || !raw) continue
          const {data:d}=JSON.parse(raw)
          if (auth!==token) throw new Error('会话已切换')
          if (event==='error') throw new Error(d.summary)
          if (run && run!==d.runId || d.seq<=seq) throw new Error('任务事件异常')
          const first=!run
          run=d.runId
          seq=d.seq
          if(signal.aborted) {
            if(first) abort()
            void reader.cancel().catch(()=>undefined)
            signal.throwIfAborted()
          }
          if(event==='tool_started') yield {type:'tool_started',label:d.tool+' · '+d.summary}
          if(event==='task_started'||event==='plan_created'||event==='review_started')
            yield {type:'tool_finished',label:d.summary}
          if(event==='tool_completed') yield {type:'tool_finished',label:d.tool+' · '+(d.status==='ok'?'完成':'未完成')+' · '+d.summary}
          if(event==='text_delta') {
            received+=d.delta
            yield {type:'delta',text:d.delta}
          }
          if(event==='task_completed') {
            yield {type:'completed',summarized:d.summarized,step:d.step,exportId:d.resultRef,waiting:d.status==='WAITING_INPUT'}
            return
          }
        }
      }
    } finally {signal.removeEventListener('abort',abort)}
  },
}
