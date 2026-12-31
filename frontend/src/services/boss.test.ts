import { describe, it, expect } from 'vitest'
import { importJobs, jobUrl } from './boss'
describe('BOSS 直聘本地导入', () => {
  const url='https://www.zhipin.com/job_detail/aa-b.html'
  const job={jobName:'开发',encryptJobId:'aa-b',securityId:'private',bossName:'招聘者'}
  it('仅映射岗位字段，缺少 JD 时保留空文本', () => {
    expect(importJobs(JSON.stringify([job]))).toEqual([{title:'开发',company:'',description:'',sourceUrl:url}])
  })
  it('读取详情响应与品牌字段', () => {
    const data={jobInfo:{...job,postDescription:'负责开发'},brandComInfo:{brandName:'企业'}}
    expect(importJobs(JSON.stringify({ok:true,schema_version:'1',data}))[0]).toEqual({
      title:'开发',company:'企业',description:'负责开发',sourceUrl:url})
  })
  it('阻止失败响应、非岗位数据及外部链接，去除查询与片段', () => {
    for (const text of ['{}','not json','{"ok":false,"data":{"jobName":"无效"}}']) expect(()=>importJobs(text)).toThrow()
    expect(jobUrl(url+'?securityId=x#fragment')).toBe(url)
    for (const path of [url.replace('.com/','.com.example/'),'javascript:alert(1)',url+'/..']) expect(()=>jobUrl(path)).toThrow()
  })
})
