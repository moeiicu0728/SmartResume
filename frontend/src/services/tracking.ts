import { api } from './business'
export const stages = {SAVED:'待投递', CONTACTED:'已沟通', APPLIED:'已投递', REPLIED:'已回复', INTERVIEW:'面试', CLOSED:'已结束'}
export type Progress = {stage:keyof typeof stages; note?:string; versionId?:string; sourceUrl?:string}
export type TrackedJob = Progress & {jobId:string; title:string; company?:string; updatedAt:string; status:string}
export const tracking = {
  list: () => api<TrackedJob[]>('/tracking'),
  save: (id:string, input:Progress) => api('/jobs/'+id+'/tracking','PUT',input),
  remove: (id:string) => api('/jobs/'+id+'/tracking','DELETE')
}
