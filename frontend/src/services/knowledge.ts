import { api } from './business'

export interface KnowledgeDoc {
  id: string
  title: string
  category: string
  format: string
  model: string
  licenseNote: string
  sourceId: string
  revision: number
  status: string
  chunkSize: number
  chunkOverlap: number
  chunks: number
}
export interface SearchResult {
  citations: Array<Pick<KnowledgeDoc,'title'|'category'|'sourceId'|'revision'> & {
    chunkId: string; locator: string; text: string; score: number
  }>
  answer: string
  references: number[]
  model: string
  mode: 'empty' | 'extractive' | 'generated' | 'generation_failed'
}
export interface AdviceResult { focus:string; result:SearchResult }
export function getAdvice(id:string,type:'MATCH'|'DIAGNOSIS'|'POLISH',generate:boolean) {
  return api<AdviceResult>('/advice','POST',{ type, reportId:id.replace(/^review-/,''), generate })
}
const base = '/admin/knowledge'
export const knowledge = {
  list: () => api<{items: KnowledgeDoc[]; categories: string[]}>(base),
  search: (query:string, category:string, topK:number, threshold:number, generate:boolean) =>
    api<SearchResult>(base+'/search','POST',{query,category,topK,threshold,generate}),
  upload: (form:FormData) => api(base,'POST',form),
  reindex: (doc:KnowledgeDoc, chunkSize:number, chunkOverlap:number) =>
    api(base+'/'+doc.id+'/reindex','POST',{revision:doc.revision,chunkSize,chunkOverlap}),
  remove: (doc:KnowledgeDoc) => api(base+'/'+doc.id+'?revision='+doc.revision,'DELETE'),
}
