// 只访问本机 Docker 演示栈。使用 UI 新建合成用户，输出不包含口令、令牌或会话正文。
import { chromium, firefox, webkit } from 'playwright'
import { randomBytes, randomUUID } from 'node:crypto'
import { readFileSync, mkdirSync, writeFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { resolve } from 'node:path'
import assert from 'node:assert/strict'

const root = fileURLToPath(new URL('../../', import.meta.url))
const name = process.env.SR_DEMO_NAME || 'demo-stack'
assert.match(name,/^[a-z][a-z0-9-]{0,24}$/)
const bundle=process.env.SR_RELEASE_DIR
const environmentFile=suffix=>bundle
  ? resolve(bundle,'state',name,suffix?'accounts.env':'config.env')
  : resolve(root,'.local/'+name+suffix+'.env')
const env = suffix=>Object.fromEntries(readFileSync(environmentFile(suffix),'utf8')
  .split(/\r?\n/).filter(l=>l && !l.startsWith('#')&&l.includes('=')).map(l=>[l.slice(0,l.indexOf('=')),l.slice(l.indexOf('=')+1)]))
assert.equal(env('').MYSQL_DATABASE,'smart_resume_demo')
const port = bundle ? env('').WEB_PORT : process.env.SR_WEB_PORT || env('').WEB_PORT
assert.match(port,/^\d{4,5}$/)
const base='http://127.0.0.1:'+port
const engine=process.env.SR_BROWSER||'chrome'
assert.ok(['chrome','msedge','firefox','webkit'].includes(engine))
const dir=resolve(root,'output/playwright/'+name+(engine==='chrome'?'':'-'+engine))
mkdirSync(dir,{recursive:true})
const browser=engine==='firefox' ? await firefox.launch() : engine==='webkit' ? await webkit.launch() : await chromium.launch({channel:engine})
console.log('浏览器',engine,browser.version())
const errors=[]
const pages={}
const sizes=[[1440,900],[390,844],[360,800],[320,680],[768,1024]]
const flow=process.env.SR_FLOW||'all'
assert.ok(['all','public','user','admin'].includes(flow))
const writes=process.env.SR_WRITE_CHECKS==='1'
if(writes)assert.ok(name.startsWith('audit')&&flow==='all','写入测试仅限独立验收栈')
const suffix=randomBytes(4).toString('hex')
const testMail=randomUUID()+'@example.invalid'
const page=await browser.newPage({viewport:{width:1440,height:900}, locale:'zh-CN',reducedMotion:'reduce'})
page.setDefaultTimeout(12000)
page.on('pageerror',e=>errors.push('异常 '+new URL(page.url()).pathname+' '+e.name+' '+e.message.slice(0,130)))
page.on('console',e=>{if(['error','warning'].includes(e.type())) errors.push(e.type()+' '+e.text().slice(0,140))})
page.on('response',r=>{if(r.status()>=400)errors.push(r.status()+' '+new URL(r.url()).pathname)})
page.on('requestfailed',r=>{if(!r.failure()?.errorText.includes('ABORTED')) errors.push('请求失败 '+new URL(r.url()).pathname)})
const btn=(name)=>page.getByRole('button',{name,exact:typeof name==='string'}).first()
const el=sel=>page.locator(sel).first()
const wait=text=>page.getByText(text).first().waitFor({state:'visible'})
const nav=async route=>{
  await el('aside a[href="'+route+'"]:visible').click()
  await page.waitForURL(url=>url.pathname===route)
  await el('main').waitFor()
}
const button=name=>btn(name).click()
const settle=()=>page.evaluate(async()=>{
  await document.fonts.ready
  await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))
  await Promise.race([
    Promise.allSettled(document.getAnimations().filter(a=>a.effect?.getTiming().iterations!==Infinity).map(a=>a.finished)),
    new Promise(r=>setTimeout(r,480))
  ])
})
async function capture(title,chart){
  pages[title]=[]
  await page.evaluate(()=>window.scrollTo(0,0))
  for(const [width,height] of sizes) {
    await page.setViewportSize({width,height})
    await settle()
    if (chart) await page.waitForFunction(sel=>{const svg=document.querySelector(sel)
      return svg && svg.getBoundingClientRect().width>75 && svg.querySelector('path,circle')},chart)
    const state=await page.evaluate(()=>{
      const doc=document.documentElement
      const over=doc.scrollWidth>innerWidth+1
      const clipped=[...document.querySelectorAll('main .control, main .btn, main .card,main .field, main .page-intro, .dialog-body .btn')].filter(e=>{
        const b=e.getBoundingClientRect()
        if(!b.width||!b.height||e.closest('[inert]'))return false
        const box=e.closest('main')
        return box && (b.left< -2 || b.right>innerWidth+2)
      }).map(e=>e.className+' '+e.textContent.trim().slice(0,14)).slice(0,5)
      const text=(document.querySelector('main')||document.body).innerText
      return {over,clipped,blank:text.trim().length<10,bad:/NaN|undefined|\[object Object\]|Mock 模式|将在后续/.test(text)}
    })
    if (state.over||state.clipped.length||state.blank||state.bad) errors.push(title+' '+width+' '+JSON.stringify(state))
    if(width===1440||width===390)await page.screenshot({path:resolve(dir,title+'-'+width+'.png'),animations:'disabled'})
    pages[title].push(width)
  }
  await page.setViewportSize({width:1440,height:900})
  await settle()
  console.log('已访问',title)
}
async function publicPages(){
  await page.goto(base+'/not-found')
  await wait('找不到这个页面')
  await capture('not-found')
  await page.goto(base+'/status')
  await el('.timing svg').waitFor()
  await capture('status','.timing svg')
  await page.goto(base+'/login')
  await el('#password').waitFor()
  await capture('login')
}
async function concurrentEdit(password) {
  await nav('/resumes')
  await page.getByRole('link',{name:'编辑简历',exact:true}).first().click()
  await wait(/V3 · 已保存/)
  const other=await browser.newPage({locale:'zh-CN',viewport:{width:390,height:844}})
  other.setDefaultTimeout(14000)
  const statuses=[]
  other.on('pageerror',e=>errors.push('协同编辑 '+e.name))
  other.on('response',r=>{if(r.status()>=400)statuses.push(r.status())})
  try {
    await other.goto(base+'/login')
    await other.locator('input[type=email]').fill(testMail)
    await other.locator('#password').fill(password)
    await other.locator('#password').press('Enter')
    await other.waitForURL('**/dashboard')
    await other.getByRole('button',{name:'切换导航栏'}).click()
    await other.locator('dialog[open] a[href="/resumes"]').click()
    await other.getByRole('link',{name:'编辑简历',exact:true}).first().click()
    await other.getByText(/V3 · 已保存/).first().waitFor()
    await other.getByPlaceholder('意向岗位',{exact:true}).fill('本地岗位')
    await other.getByPlaceholder('姓名',{exact:true}).fill('保留草稿')
    await page.getByPlaceholder('意向岗位',{exact:true}).fill('其他窗口岗位')
    await page.getByPlaceholder('期望工作地',{exact:true}).fill('上海')
    await page.keyboard.press('Control+s')
    await wait(/V4 · 已保存/)
    await other.getByRole('button',{name:'保存版本'}).click()
    const box=other.locator('dialog[open]')
    await box.getByText('合并其他窗口的修改').waitFor()
    assert.deepEqual(statuses,[409])
    const accept=box.getByRole('button',{name:'合并到编辑区'})
    assert.ok(await accept.isDisabled())
    await box.getByText(/本窗口草稿/).click()
    await other.screenshot({path:resolve(dir,'conflict-390.png')})
    assert.ok(await box.evaluate(el=>el.scrollWidth <= el.clientWidth+1))
    await accept.click()
    assert.equal(await other.getByPlaceholder('意向岗位',{exact:true}).inputValue(),'本地岗位')
    assert.equal(await other.getByPlaceholder('姓名',{exact:true}).inputValue(),'保留草稿')
    assert.equal(await other.getByPlaceholder('期望工作地',{exact:true}).inputValue(),'上海')
    await other.getByRole('button',{name:'保存版本'}).click()
    await other.getByText(/V5 · 已保存/).first().waitFor()
    assert.deepEqual(statuses,[409])
    console.log('PASS 双窗口真实冲突 409、保留两边不同改动、显式选择相同字段、手动保存 V5')
  } catch(e) {
    await other.screenshot({path:resolve(dir,'failure-other.png')})
    throw e
  } finally {await other.close()}
}
async function userPages(){
  await page.goto(base+'/register')
  await el('#password').waitFor()
  await capture('register')
  const password=randomBytes(20).toString('hex')
  await el('[autocomplete=nickname]').fill('浏览器验收')
  await el('input[type=email]').fill(testMail)
  await el('#password').fill(password)
  await page.getByPlaceholder('再次输入密码').fill(password)
  await page.keyboard.press('Enter')
  await page.waitForURL('**/dashboard')
  await wait('新建简历')
  await capture('dashboard-empty')
  await page.setViewportSize({width:390,height:844})
  await button('切换导航栏')
  await el('dialog[open] a[href="/resumes"]').click()
  await page.waitForURL('**/resumes')
  await page.setViewportSize({width:1440,height:900})
  await button('上传简历')
  await el('dialog[open] input[type=file]').setInputFiles(bundle?resolve(bundle,'samples/synthetic.docx'):resolve(root,'output/pdf/synthetic.docx'))
  await el('dialog[open] input[type=text]').fill('Java 合成验收')
  await button('创建草稿')
  await page.waitForURL(/\/resumes\/\d+\/edit/)
  await button('解析原件')
  await btn(/^填入选中字段/).waitFor()
  assert.ok(await page.locator('input[type=checkbox]:checked').count()>=9)
  await capture('editor-import')
  await button(/^填入选中字段/)
  assert.equal(await page.getByPlaceholder('姓名',{exact:true}).inputValue(),'合成样本')
  await page.getByPlaceholder('意向岗位',{exact:true}).fill('Java 后端开发')
  const saveCalls=[]
  const observe=request=>{
    const url=new URL(request.url())
    if(url.pathname.startsWith('/api/'))saveCalls.push([request.method(),url.pathname])
  }
  page.on('request',observe)
  await button('保存版本')
  await wait(/V2 · 已保存/)
  page.off('request',observe)
  assert.equal(saveCalls.length,1)
  assert.equal(saveCalls[0][0],'POST')
  assert.match(saveCalls[0][1],/^\/api\/v1\/resumes\/\d+\/versions$/)
  console.log('PASS 保存仅一次 POST，无额外岗位、简历或历史下载')
  await capture('editor')
  await nav('/resumes')
  await wait('Java 合成验收')
  await capture('resumes')
  await nav('/diagnosis')
  await button('开始诊断')
  await wait('诊断结果 · V2')
  await capture('diagnosis','.score-ring svg')
  await nav('/match')
  await button('粘贴岗位 JD')
  await capture('match-custom')
  if(writes){
    await page.getByPlaceholder('填写岗位名称').fill('合成岗位')
    await el('main textarea').fill('Java 岗位，参与接口开发，掌握 Java 和 MySQL。')
    await button('保存私人岗位')
    await button('编辑私人岗位')
    await page.getByPlaceholder('填写岗位名称').fill('合成岗位修改版')
    await button('保存私人岗位')
    await button('移除')
    await button('确认移除')
    await wait('岗位已移除')
  }else await button('从岗位库选择')
  await page.getByPlaceholder('搜索岗位、公司、城市或技能').fill('Java')
  await page.locator('.job-option').filter({hasText:'Java 后端开发'}).first().click()
  await capture('match')
  await button('开始匹配分析')
  await page.waitForURL(/\/reports\/\d+/)
  await el('.radar svg').waitFor()
  assert.ok(await el('.score-ring').innerText().then(t=>/\d+/.test(t)))
  await button('查找参考资料')
  await el('.guidance details summary').click()
  await el('.guidance details[open] small').waitFor()
  await capture('report','.radar svg')
  await page.getByRole('link',{name:'一键针对性润色'}).click()
  await btn(/^接受 · /).waitFor()
  assert.ok(await page.getByRole('button',{name:/^接受 · /}).count()>=2)
  await capture('polish')
  await button('仅看改动')
  await button(/^拒绝 · /)
  await button(/^接受 · /)
  await button('保存为新版本')
  await button('确认保存')
  await wait(/V3 · 已保存/)
  const download=page.waitForEvent('download')
  await button('导出 PDF')
  await button('确认导出')
  const pdf=await download
  const file=resolve(root,'output/pdf/browser.pdf')
  await pdf.saveAs(file)
  assert.equal(readFileSync(file).subarray(0,5).toString(),'%PDF-')
  await nav('/jobs')
  await button('按简历推荐')
  await btn('重新推荐').waitFor()
  await button(/^收藏 /)
  await btn(/^取消收藏 /).waitFor()
  await capture('jobs')
  await button(/^取消收藏 /)
  await nav('/assistant')
  await el('[aria-label="输入消息"]').waitFor()
  await capture('assistant')
  await button('添加简历')
  await button('添加附件')
  await el('[aria-label="处理模式"]').selectOption('compare')
  await el('[aria-label="输入消息"]').fill('对比版本')
  await page.keyboard.press('Enter')
  await wait(/对比发现/)
  await el('[aria-label="处理模式"]').selectOption('knowledge')
  await el('[aria-label="输入消息"]').fill('STAR 法则')
  await button('发送消息')
  await wait(/《STAR法则/)
  await capture('chat')
  if(writes){
    await button('会话操作')
    await button('清除本对话记忆')
    await button('清除记忆')
    await wait('已清除本对话记忆')
    await button('会话操作')
    await button('删除会话')
    await el('dialog[open] .btn-danger').click()
    await page.waitForURL(url=>url.pathname==='/assistant' && !url.searchParams.has('chat'))
    await nav('/resumes')
    await button('Java 合成验收的更多操作')
    await button('创建副本')
    await wait('已创建简历副本')
    await button('Java 合成验收 副本的更多操作')
    await button('移除简历')
    await button('确认移除')
    await wait('简历已移除')
  }
  await nav('/history')
  await wait('全部记录')
  await capture('history')
  if(writes){
    await el('input[type=date]').fill('2099-01-01')
    await wait('暂无对应记录')
    await button('重置筛选')
    await page.locator('main .record').first().waitFor()
    await button(/^删除记录 · 简历诊断/)
    await button('删除记录')
    await wait('已删除分析记录')
  }
  await nav('/settings')
  await page.getByPlaceholder('输入目标岗位').fill('Java 开发')
  await button('保存设置')
  await wait('已保存个人设置')
  await capture('settings')
  await nav('/dashboard')
  await wait('Java 合成验收')
  await capture('dashboard')
  await button('消息通知')
  await page.keyboard.press('Escape')
  await button('搜索页面、简历和岗位')
  await el('dialog[open]').waitFor()
  await page.keyboard.press('Escape')
  await el('dialog[open]').waitFor({state:'hidden'})
  if(writes){
    await concurrentEdit(password)
    await nav('/settings')
    await el('main input[type=file]').setInputFiles({name:'test.png',mimeType:'image/png',buffer:await btn('保存设置').screenshot()})
    await wait('头像已更新')
    const next=randomBytes(20).toString('hex')
    await el('input[autocomplete=current-password]').fill(password)
    await el('input[autocomplete=new-password]').fill(next)
    await button('修改密码并重新登录')
    await page.waitForURL('**/login')
    await el('input[type=email]').fill(testMail)
    await el('#password').fill(next)
    await el('#password').press('Enter')
    await page.waitForURL('**/dashboard')
    await nav('/settings')
    assert.equal(await page.getByPlaceholder('输入目标岗位').inputValue(),'Java 开发')
    await button('清除记忆')
    await el('dialog[open] .btn-danger').click()
    await wait('已清除助手记忆')
    console.log('PASS 私人岗位、会话和副本生命周期、历史筛选、头像、密码及偏好')
  }
}
async function adminWrite(path){
  const confirm=()=>el('dialog[open] :is(.btn-primary,.btn-danger)').click()
  const query=page.getByPlaceholder('搜索当前列表')
  const firstRow=el('main .row')
  const submit=async()=>{await el('dialog[open] button[type=submit]').click();await el('dialog[open]').waitFor({state:'hidden'})}
  const checkAction=async(action,result)=>{
    await firstRow.getByRole('button',{name:action,exact:true}).click()
    await confirm()
    await firstRow.getByText(result,{exact:true}).waitFor()
  }
  if(path==='users'){
    await query.fill(testMail)
    await firstRow.getByText(testMail,{exact:false}).waitFor()
    await checkAction('停用','已停用')
    await checkAction('启用','已启用')
  }
  if(path==='jobs'||path==='skills'){
    const isJob=path==='jobs'
    const item=(isJob?'验收岗位':'验收技能')+suffix
    await button(isJob?'新增岗位':'新增技能')
    await el('dialog[open] input').fill(item)
    if(isJob) await el('dialog[open] textarea').fill('合成测试岗位，负责软件交付与验收')
    else await page.locator('dialog[open] input').nth(1).fill('验收')
    await submit()
    await query.fill(item)
    await firstRow.getByText(item,{exact:true}).waitFor()
    if(isJob){
      await checkAction('发布','已发布')
      await checkAction('下架','已下架')
    }else{
      await button('编辑')
      await el('dialog[open] input[type=checkbox]').uncheck()
      await submit()
      await firstRow.getByText('已停用').waitFor()
    }
  }
  if(path==='knowledge'){
    const file='ui-'+suffix+'.md'
    await button('上传文档')
    await el('dialog[open] input[name=file]').setInputFiles({name:file,mimeType:'text/markdown',buffer:Buffer.from('原创合成测试。核实项目经历后说明自己的贡献。')})
    await el('dialog[open] input[name=licenseNote]').fill('原创演示，授权用于合成验收')
    await el('dialog[open] input[name=approved]').check()
    await submit()
    await button('重新索引 '+file)
    await submit()
    await wait('索引已更新')
    await button('删除 '+file)
    await confirm()
    await wait('文档已删除')
  }
  if(path==='templates'){
    const active=el('.template-grid .card:has(.tag-success)')
    const label=await active.locator('.spread > strong').last().innerText()
    const card=page.locator('.template-grid .card').filter({hasText:label})
    await card.getByRole('button',{name:'停用',exact:true}).click()
    await confirm()
    await card.getByRole('button',{name:'启用',exact:true}).click()
    await confirm()
    await card.getByText('已启用').waitFor()
  }
  if(path==='models'){
    const input=el('main input[type=number]')
    const before=await input.inputValue()
    for(const val of [before==='10'?'11':'10',before]){
      await input.fill(val)
      await button('保存模型参数')
      const save=page.waitForResponse(r=>r.url().endsWith('/admin/models/chat') && r.request().method()==='PUT')
      await confirm()
      assert.ok((await save).ok())
      await el('main input[type=number]').waitFor()
      await page.waitForLoadState('networkidle')
      assert.equal(await input.inputValue(),val)
    }
  }
  if(path==='prompts'){
    assert.equal(await btn('恢复系统默认').isVisible(),false)
    await el('main textarea').fill('在 {{scenario}} 场景中简明表达已有事实。')
    await button('发布并启用')
    await confirm()
    await button('恢复系统默认')
    await confirm()
    await btn('恢复系统默认').waitFor({state:'hidden'})
  }
  if(path==='weights'){
    const before=el('main .record:has(.tag-success)')
    const oldVersion=await before.locator('strong').innerText()
    const fields=page.locator('main input[type=number]')
    const original=await fields.evaluateAll(list=>list.map(e=>e.value))
    assert.deepEqual(original,['40','25','15','10','10'])
    await fields.nth(0).fill('39')
    await fields.nth(1).fill('26')
    await button('发布新版本')
    await confirm()
    const old=page.locator('main .record').filter({has:page.getByText(oldVersion,{exact:true})})
    await old.getByRole('button',{name:'启用此版'}).click()
    await confirm()
    await old.getByText('生效中').waitFor()
    assert.deepEqual(await fields.evaluateAll(list=>list.map(e=>e.value)),original)
  }
  if(path==='logs'){
    await el('main select').waitFor()
    await button('查询')
    await button('清空筛选')
  }
  console.log('PASS 管理操作',path)
}
async function adminPages(){
  await page.goto(base+'/login')
  await el('input[type=email]').fill('admin@demo.invalid')
  await el('#password').fill(env('-seed').DEMO_ADMIN_PASSWORD)
  await el('#password').press('Enter')
  await page.waitForURL('**/dashboard')
  await nav('/admin')
  await wait('注册用户')
  await el('.activity-chart svg').waitFor()
  await button('近 30 天')
  await capture('admin','.activity-chart svg')
  for(const [path,label] of Object.entries({users:'当前账号' ,jobs:'新增岗位',skills:'新增技能',templates:'预览与发布',knowledge:'文档列表',models:'保存模型参数',prompts:'发布并启用',logs:'调用记录',weights:'评分占比'})){
    await nav('/admin/'+path)
    if(path==='users')await wait('演示管理员')
    else await wait(label)
    if(path==='knowledge'){
      await page.getByPlaceholder('输入想验证的求职问题').fill('STAR 法则')
      await button('开始检索')
      await el('.hit').waitFor()
      assert.ok(await el('.hit').innerText().then(t=>t.includes('STAR')))
    }
    if(path==='templates'){
      await button('预览与发布')
      await el('dialog[open]').waitFor()
      await page.keyboard.press('Escape')
    }
    if(path==='weights'){
      await el('main input[type=number]').fill('72')
      assert.equal(await btn('发布新版本').isDisabled(),true)
      await button('撤销更改')
    }
    if(path==='logs' && await btn('下一页').isVisible()){
      await button('下一页')
      await wait(/2 \//)
      await button('上一页')
      await wait(/1 \//)
    }
    await capture('admin-'+path)
    if(writes)await adminWrite(path)
  }
}
try {
  if (flow==='all'||flow==='public') await publicPages()
  if (flow==='all'||flow==='user') await userPages()
  if (flow==='all'||flow==='admin') await adminPages()
} catch(e) {
  console.error(e.message.replace(/password=.*/gi,'').slice(0,360), e.stack?.split('\n').filter(s=>s.includes('real-pages')).slice(0,2))
  console.log('失败位置',new URL(page.url()).pathname)
  await page.screenshot({path:resolve(dir,'failure-'+flow+'.png')})
  process.exitCode=1
} finally {
  await browser.close()
  const result={pages,errors}
  writeFileSync(resolve(dir,'summary-'+flow+'.json'),JSON.stringify(result,null,2))
  console.log('完成页面状态',Object.keys(pages).length,'布局与浏览器异常',errors.length)
  if(errors.length){console.log(errors.slice(0,14));process.exitCode=1}
}
