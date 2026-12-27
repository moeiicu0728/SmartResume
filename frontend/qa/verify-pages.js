// 用 Playwright CLI 的 run-code --filename 执行。详见 docs/09-ui-validation.md。
// 使用新标签页隔离 sessionStorage。目录中只应写入独立演示数据的截图。
async browserPage => {
  const base = new URL(browserPage.url())
  if (base.hostname !== '127.0.0.1') throw new Error('只允许在本机前端运行')
  const page = await browserPage.context().newPage()
  const failures = []
  const widths = [[1440, 900], [390, 844], [320, 680], [768, 1024], [981, 750], [1280, 720]]
  const count = {}
  const record = message => failures.push({ url: page.url(), message })
  page.on('console', message => {
    if (['warning', 'error'].includes(message.type())) record(message.text().slice(0, 200))
  })
  page.on('pageerror', error => record(error.message))
  page.on('response', response => {
    if (response.status() >= 400) record(response.status() + ' ' + response.url())
  })
  try {
    page.setDefaultTimeout(6000)
    await page.goto(base.origin + '/history')
    await page.getByRole('button', { name: /Mock/ }).first().waitFor()
    const report = await page.locator('main a[href^="/reports/"]').first().getAttribute('href')
    const routes = [
      ['dashboard', '/dashboard', '简历健康度'], ['login', '/login', '欢迎回来'],
      ['register', '/register', '创建你的账号'], ['resumes', '/resumes', '简历库'],
      ['editor', '/resumes/1/edit', '保存版本'], ['diagnosis', '/diagnosis', '问题与建议'],
      ['polish', '/polish', '处润色建议'], ['match', '/match', '选择目标岗位'],
      ['match-jd', '/match?mode=custom', '自定义岗位分析'], ['report', report, '技能差距分析'],
      ['jobs', '/jobs', '发现适合你的岗位'], ['assistant', '/assistant', '你好，我是智历助手'],
      ['chat', '/assistant?chat=1', '重新生成'], ['history', '/history', '全部记录'],
      ['settings', '/settings', '隐私与助手'], ['admin', '/admin', '使用趋势'],
      ...['users', 'jobs', 'skills', 'templates', 'knowledge', 'models', 'prompts', 'logs', 'weights']
        .map(key => ['admin-' + key, '/admin/' + key, '全部记录']),
      ['status', '/status', '所有服务运行正常'], ['not-found', '/not-found', '找不到这个页面'],
    ]
    for (const [width, height] of widths) {
      count[width] = 0
      await page.setViewportSize({ width, height })
      for (const [name, route, expected] of routes) {
        try {
          await page.goto(base.origin + route, { waitUntil: 'domcontentloaded' })
          await page.getByText(expected).first().waitFor()
          if (name === 'report') await page.locator('.radar svg').waitFor()
          if (name === 'admin') await page.locator('.activity-chart svg').waitFor()
          if (name === 'status') await page.locator('.timing svg').waitFor()
          const result = await page.evaluate(async () => {
            await document.fonts.ready
            await Promise.allSettled(document.getAnimations()
              .filter(a => Number.isFinite(a.effect?.getTiming().iterations)).map(a => a.finished))
            await Promise.allSettled([...document.images].map(img => img.decode()))
            const clipped = [...document.querySelectorAll('a, button, input, select, h1, h2, h3, h4, .card, .tabs, .segmented')]
              .filter(el => el.getClientRects().length && getComputedStyle(el).visibility !== 'hidden' && !el.matches('.skip'))
              .filter(el => {
                const rect = el.getBoundingClientRect()
                return rect.x < -1 || rect.right > innerWidth + 1
              }).map(el => el.tagName + ' ' + el.className)
            return { clipped, overflow: document.documentElement.scrollWidth - innerWidth,
              badImages: [...document.images].filter(img => !img.naturalWidth).length,
              mock: document.body.innerText.includes('Mock') }
          })
          if (result.clipped.length || result.overflow || result.badImages ||
            (!result.mock && !['status', 'not-found'].includes(name)) ||
            new URL(page.url()).pathname !== route.split('?')[0]) record({ width, name, result })
          if ([1440, 390].includes(width) || name === 'dashboard') {
            await page.screenshot({ path: 'output/playwright/' + width + '-' + name + '.png',
              scale: 'css', fullPage: true, animations: 'disabled' })
          }
          count[width]++
        } catch (error) {
          record({ width, name, error: error.message.slice(0, 180) })
        }
      }
    }
  } finally { await page.close() }
  if (failures.length) throw new Error(JSON.stringify({ count, failures: failures.slice(0, 12) }))
  return { count, failures }
}
