import { api } from './business'
import type { TemplateId, TemplateInfo } from '../types/platform'

export interface TemplateRow extends Omit<TemplateInfo,'id'> {id:string; code:TemplateId; version:number; enabled:boolean}
export const axes = { skill:'专业技能', project:'项目经历', experience:'工作经验', education:'学历', major:'专业背景' } as const
export const keys = Object.keys(axes) as (keyof typeof axes)[]
export type Policy = Record<keyof typeof axes, number> & {id:string;version:number;active:boolean;createdAt:string}
export const scenarios = { intent_router:'用户意图识别', planner:'任务规划', agent:'工具选择', knowledge:'知识问答' }
export type Scenario = keyof typeof scenarios
export type Prompt = {id:string;scenario:Scenario;version:number;body:string;active:boolean;createdAt:string}
export type Config = {enabled:boolean;revision:number;maxTokens:number;timeoutSeconds:number}
export type Models = {config:Config;runtime:{configured:boolean;mode:string;chat:string;embedding:string;local:string;localInstalled:boolean}}
export type CallLog = {id:string;operation:Scenario;resultCode:string;traceId:string;model?:string;promptVersion?:number;durationMs:number;inputTokens?:number;outputTokens?:number;createdAt:string}
export type LogPage = {items:CallLog[];total:number;page:number;size:number;models:{id:string;name:string}[]}

export interface Activity {day:string;registrations:number;succeeded:number;finished:number;calls:number;elapsed:number}
export const operations = {
  activity:(days:number)=>api<Activity[]>('/admin/stats/series?days='+days),
  templates:()=>api<TemplateRow[]>('/admin/templates'),
  enabledTemplates:()=>api<TemplateInfo[]>('/templates'),
  toggle:(id:string,enabled:boolean)=>api('/admin/templates/'+id+'/status','PATCH',{enabled}),
  publishTemplate:(code:TemplateId,name:string,description:string,baseVersion:number)=>
    api('/admin/templates','POST',{code,name,description,baseVersion}),
  weights:()=>api<Policy[]>('/admin/matching-policies'),
  publishWeights:(baseVersion:number,weights:number[])=>api('/admin/matching-policies','POST',{weights,baseVersion}),
  activateWeights:(id:string,baseVersion:number)=>api('/admin/matching-policies/'+id+'/activate','PUT',{baseVersion}),
  models:()=>api<Models>('/admin/models'),
  configure:({revision,enabled,maxTokens,timeoutSeconds}:Config)=>
    api('/admin/models/chat','PUT',{baseRevision:revision,enabled,maxTokens,timeoutSeconds}),
  prompts:()=>api<Prompt[]>('/admin/prompts'),
  publishPrompt:(scenario:Scenario,body:string,baseVersion:number)=>api('/admin/prompts','POST',{scenario,body,baseVersion}),
  activatePrompt:(id:string,baseVersion:number)=>api('/admin/prompts/'+id+'/activate','PUT',{baseVersion}),
  resetPrompt:(id:string)=>api('/admin/prompts/'+id+'/activation','DELETE'),
  logs:(filters:Record<string,string>,page:number)=>{
    const query=new URLSearchParams({page:String(page),size:'15'})
    for(const [key,value] of Object.entries(filters)) if(value.trim()) query.set(key,value.trim())
    return api<LogPage>('/admin/ai-logs?'+query)
  },
}
