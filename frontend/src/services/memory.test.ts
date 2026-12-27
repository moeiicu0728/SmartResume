import { afterEach, expect, it, vi } from 'vitest'
import { business } from './business'
import type { ChatMessage } from '../types/platform'

afterEach(() => vi.unstubAllGlobals())

it('显式解绑，完成事件只读取摘要标记和进度', async () => {
  const data = { seq:9, runId:'11', status:'SUCCEEDED', summarized:true, step:3 }
  const fetcher = vi.fn(async (_url:string, _init:RequestInit) =>
    new Response('event: task_completed\ndata: '+JSON.stringify({data})+'\n\n'))
  vi.stubGlobal('fetch', fetcher)
  const input:ChatMessage = {id:'test', role:'user', text:'继续', createdAt:''}
  for (const withSelection of [false, true]) {
    if (withSelection) {
      input.attachment = { resumeId:'2', versionId:'4', versionNo:1, title:'样本' }
      input.jobId='3'
    }
    const events=[]
    for await (const event of business.stream('1',input,new AbortController().signal)) events.push(event)
    const [url,init]=fetcher.mock.calls.at(-1)!
    expect(url).toBe('/api/v1/conversations/1/stream')
    const sent=JSON.parse(String(init.body))
    expect(sent).toMatchObject({clearResume:!withSelection,clearJob:!withSelection,confirmedExport:false})
    expect(sent.versionId).toBe(input.attachment?.versionId)
    expect(sent.jobId).toBe(input.jobId)
    expect(sent).not.toHaveProperty('user_id')
    expect(events).toMatchObject([{type:'completed',summarized:true,step:3}])
  }
})
