import type { Job, ResumeContent } from '../types/platform'
export type Listing={id?:string;key:string;title:string;company:string;city:string;salary:string;description:string;skills:string[]}
export function snapshots(jobs:Job[]):Listing[] {
  return jobs.flatMap(job=>!job.private && job.bossKey && /^[\w~-]{1,128}$/.test(job.bossKey)
    ? [{...job,key:job.bossKey}] : [])
}
export const source=(job:Listing)=>'https://www.zhipin.com/job_detail/'+job.key+'.html'

export function keyword(cv?:ResumeContent) {
  const candidates=[cv?.basics.role,...(cv?.skills||[])]
  return candidates.find(v=>v && validTerm(v.trim()))?.trim() || ''
}
export function validTerm(q:string) {
  return /^[a-zA-Z\u4e00-\u9fff][a-zA-Z0-9\u4e00-\u9fff .+#/-]{0,39}$/.test(q) && !/\d{6}/.test(q)
}
function cityName(value?:string) {
  return (value || '').split(/[·•]/,1)[0].trim().replace(/市$/, '')
}
export function shortlist(list:Listing[],cv?:ResumeContent) {
  const targetCity=cityName(cv?.basics.city)
  const terms=new Set((cv?.skills||[]).map(x=>x.toLowerCase().trim()).filter(Boolean))
  const role=cv?.basics.role.toLowerCase()||''
  for(const v of role.match(/[a-z][a-z0-9+#.]*|前端|后端|数据分析|软件测试|自动化测试|大模型|算法/g)||[]) terms.add(v)
  return list.map(job=>{
    const text=[job.title,job.description,...job.skills].join(' ').toLowerCase()
    const tokens=text.match(/[a-z][a-z0-9+#.]*/g)||[]
    const hits=[...terms].filter(t=>/^[a-z0-9+#.]+$/.test(t)?tokens.some(v=>v===t):text.includes(t))
    const local=!!targetCity && targetCity===cityName(job.city)
    return {job,hits,local}
  }).sort((a,b)=>b.hits.length-a.hits.length || Number(b.local)-Number(a.local))
}
