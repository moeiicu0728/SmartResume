import { expect, it } from 'vitest'
import { blankContent } from '../utils/format'
import { keyword, snapshots as fromJobs, shortlist, validTerm } from './jobSources'
import { jobUrl } from './boss'
import type { Job, ResumeContent } from '../types/platform'
const snapshots=fromJobs([
  {title:'Java 岗位',company:'乔安',skills:['Java','Dubbo'],city:'深圳',bossKey:'test-java~'},
  {title:'Python 实习',company:'彗零信息',skills:['FastAPI','Vue'],bossKey:'test-python'},
  {title:'前端',company:'京东集团',skills:['JavaScript'],bossKey:'test-js'},
  {title:'模拟岗位'}, {bossKey:'../invalid'}, {bossKey:'private',private:true}
] as Job[])
it('公开岗位保留可追溯的详情链接',()=>{
  expect(snapshots).toHaveLength(3)
  expect(new Set(snapshots.map(x=>jobUrl('https://www.zhipin.com/job_detail/'+x.key+'.html'))).size).toBe(snapshots.length)
})
it('意向与技能改变排序，Java 不计入 JavaScript',()=>{
  const cv={basics:{role:'Java 后端',city:'深圳'},skills:['Java','Dubbo']} as ResumeContent
  expect(shortlist(snapshots,cv)[0]?.job.company).toBe('乔安')
  expect(shortlist(snapshots,cv).find(x=>x.job.company==='京东集团')?.hits).toEqual([])
  cv.basics.role='Python'
  cv.skills=['FastAPI','Vue']
  expect(shortlist(snapshots,cv)[0]?.job.company).toBe('彗零信息')
})
it('搜索只取预览词，不拼接个人资料',()=>{
  expect(keyword({basics:{role:'a@b.com'},skills:['Python']} as ResumeContent)).toBe('Python')
  expect(validTerm('13800000000')).toBe(false)
  expect(validTerm('C++ 开发')).toBe(true)
})
it('同等技能优先意向城市，兼容官网带区和街道的地址',()=>{
  const cv=blankContent()
  cv.basics.role='Java'
  cv.basics.city='杭州市'
  const jobs=['杭州湾','杭州 · 滨江区 · 长河','杭州市•拱墅区',''].map(city=>({...snapshots[0]!,city}))
  const result=shortlist(jobs,cv)
  expect(result.map(x=>x.local)).toEqual([true,true,false,false])
  expect(result[0]?.job.city).toBe('杭州 · 滨江区 · 长河')
  cv.basics.city=''
  expect(shortlist(jobs,cv).some(x=>x.local)).toBe(false)
})
