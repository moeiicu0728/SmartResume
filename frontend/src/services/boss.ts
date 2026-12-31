// 仅读取用户选择的 JSON，用白名单重建岗位，不传递 CLI 凭据或招聘者资料。
export const inbox = 'https://www.zhipin.com/web/geek/chat'
const prefix = 'https://www.zhipin.com/job_detail/'
export function jobUrl(value: string) {
  if (!value.trim()) return ''
  const path = value.trim().split(/[?#]/)[0]!
  if (!/^https:\/\/www\.zhipin\.com\/job_detail\/[\w~-]{1,128}\.html$/.test(path))
    throw new Error('请复制 BOSS 直聘网页版的职位详情链接')
  return path
}

export type Draft = { title: string; company: string; description: string; sourceUrl: string }
function record(v: unknown): Record<string, unknown> {
  return v && typeof v === 'object' && !Array.isArray(v) ? v as Record<string, unknown> : {}
}
const str = (v: unknown) => typeof v === 'string' ? v.trim() : ''

export function importJobs(text: string): Draft[] {
  let raw: unknown
  try { raw = JSON.parse(text.replace(/^\uFEFF/, '')) } catch { throw new Error('请使用 JSON 格式的岗位导出文件') }
  const envelope = record(raw)
  if ('ok' in envelope) {
    if (envelope.ok !== true || String(envelope.schema_version) !== '1') throw new Error('CLI 返回失败或格式版本不支持')
    raw = envelope.data
  }
  const list = record(raw).jobList ?? raw
  const rows = Array.isArray(list) ? list : [list]
  if (rows.length > 500) throw new Error('每次最多预览 500 个岗位')
  const jobs: Draft[] = []
  for (const row of rows) {
    const data = record(row)
    const job = record(data.jobInfo ?? row)
    const title = str(job.jobName)
    if (!title) continue
    const company = str(job.brandName) || str(record(data.brandComInfo).brandName)
    const description = str(job.postDescription) || str(job.jobDesc) || str(data.jobDesc)
    const id = str(job.encryptJobId) || str(job.encryptId)
    const sourceUrl = /^[\w~-]{1,128}$/.test(id) ? prefix + id + '.html' : ''
    jobs.push({title, company, description, sourceUrl})
  }
  if (!jobs.length) throw new Error('文件中没有可识别的岗位')
  return jobs
}
