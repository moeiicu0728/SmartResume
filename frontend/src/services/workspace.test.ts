import { beforeEach, afterEach, expect, it, vi } from 'vitest'
import { business, VersionConflict } from './business'
import { blankContent } from '../utils/format'

const request = vi.hoisted(()=>vi.fn())
vi.mock('axios',()=>({default:{create:()=>({request}),isAxiosError:()=>false}}))

const content=blankContent()
const command={type:'save',resumeId:'1',versionId:'10',templateId:'classic',title:'简历',content} as const
function snapshot(id:string,no:number) {
  return {id,updatedAt:'2026-12-01T00:00:0'+no+'Z',title:'服务端标题',templateId:'classic',
    current:{id:String(Number(id)*10+no-1),no,content,source:no===1?'UPLOAD':'EDIT'}}
}
const ok=(data:unknown)=>({data:{data}})
const page=(items:unknown[])=>ok({items,total:items.length})
beforeEach(async()=>{
  vi.stubGlobal('sessionStorage',{getItem:()=>null})
  request.mockReset().mockImplementation(async ({url})=>{
    switch(url.split('?')[0]) {
      case '/auth/login': return ok({accessToken:'test'})
      case '/auth/logout': return ok(null)
      case '/me': return ok({id:'9',primaryId:'2'})
      case '/me/preferences': return ok({})
      case '/conversations':
      case '/templates': return ok([])
      case '/resumes': return page([{id:'1',updatedAt:'2026-11'},{id:'2',updatedAt:'2026-10'}])
      case '/resumes/1/versions': return page([snapshot('1',1).current])
      case '/resumes/2/versions': return page([snapshot('2',1).current])
      default:return page([])
    }
  })
  await business.signIn({type:'login',email:'test@example.invalid',password:'test'})
  request.mockClear()
})
afterEach(async()=>{
  await business.signOut()
  vi.unstubAllGlobals()
})

it('一次保存只发一次写请求，保留主简历和历史版本，采用服务端最新值',async()=>{
  request.mockResolvedValueOnce(ok(snapshot('1',2)))
  const before=business.session()!
  const {workspace}=await business.execute(command)
  expect(request).toHaveBeenCalledTimes(1)
  expect(request.mock.calls[0]![0]).toMatchObject({method:'POST',url:'/resumes/1/versions',data:{baseRevision:1}})
  expect(workspace.primaryId).toBe('2')
  expect(workspace.resumes[0]?.title).toBe('服务端标题')
  expect(workspace.resumes[0]?.versions.map(v=>v.source)).toEqual(['编辑','导入草稿'])
  expect(workspace.resumes[1]).toBe(before.resumes[1])
  expect(before.resumes[0]?.versions).toHaveLength(1)
  await expect(business.execute(command)).rejects.toBeInstanceOf(VersionConflict)
  expect(request).toHaveBeenCalledTimes(1)
})

it('拒绝版本跳跃及无归属材料，不能从响应拼造缺失历史',async()=>{
  request.mockResolvedValueOnce(ok(snapshot('1',4)))
  await expect(business.execute(command)).rejects.toBeInstanceOf(VersionConflict)
  await expect(business.execute({...command,resumeId:'99'})).rejects.toThrow('简历不可用')
  expect(business.session()?.resumes[0]?.versions[0]?.no).toBe(1)
  expect(request).toHaveBeenCalledTimes(1)
})

it('诊断只重读分析记录，通知指向新报告，不重载岗位和简历',async()=>{
  request.mockResolvedValueOnce(ok({id:'3'})).mockResolvedValueOnce(page([
    {id:'3',resumeId:'1',versionNo:1,resumeTitle:'示例',createdAt:'2026-12-01',details:{type:'DIAGNOSIS'}}
  ]))
  const {id,workspace}=await business.execute({type:'diagnose',resumeId:'1',versionId:'10'})
  expect(request.mock.calls.map(c=>c[0].url)).toEqual(['/reviews','/reviews?size=100&page=1'])
  expect(id).toBe('review-3')
  expect(workspace.notifications[0]?.to).toBe('/diagnosis?report=review-3')
})
