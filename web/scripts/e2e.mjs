/**
 * 前端端到端测试（真实 Edge + 真实后端 + 真实 Ollama）。
 * 覆盖：新建会话 → 流式回答 → 自动标题 → 刷新持久化 → 参数面板 → 编辑重发 → 代码复制 → 会话搜索 → 移动端 → 停止生成 → 知识库来源。
 * 用法：node scripts/e2e.mjs
 */
import puppeteer from 'puppeteer-core'

const EDGE = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe'
const URL = 'http://127.0.0.1:5173'
const results = []
const pageErrors = []

const check = (name, ok, detail = '') => {
  results.push({ name, ok })
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${detail ? `  [${detail}]` : ''}`)
}
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

const browser = await puppeteer.launch({
  executablePath: EDGE,
  headless: 'new',
  protocolTimeout: 900000,
  args: ['--no-first-run', '--no-default-browser-check', '--disable-gpu'],
  defaultViewport: { width: 1440, height: 900 },
})
await browser.defaultBrowserContext().overridePermissions(URL, ['clipboard-read', 'clipboard-write'])
const page = await browser.newPage()
page.on('pageerror', (e) => pageErrors.push(String(e)))
page.on('console', (m) => { if (m.type() === 'error') pageErrors.push(m.text()) })
const badResponses = []
page.on('response', (r) => { if (r.status() >= 400) badResponses.push(`${r.status()} ${r.url()}`) })

try {
  await page.goto(URL, { waitUntil: 'networkidle2' })
  await page.waitForSelector('.new-chat', { timeout: 20000 })
  check('页面加载', true)

  // ---------- 新建会话 + 流式回答 ----------
  await page.click('.new-chat')
  await page.waitForSelector('textarea')
  const question = '用一句话说明什么是 RAG。'
  await page.type('textarea', question)
  await page.keyboard.press('Enter')

  await page.waitForSelector('.msg.assistant .md', { timeout: 180000 })
  await page.waitForFunction(
    () => (document.querySelector('.msg.assistant .md')?.innerText || '').trim().length > 5,
    { timeout: 180000 },
  )
  check('流式回答渲染到页面', true)

  // 等生成结束（停止按钮消失）
  await page.waitForFunction(() => !document.querySelector('.send.stop'), { timeout: 180000 })
  const msgCount = await page.$$eval('.msg', (els) => els.length)
  check('一轮问答显示两条消息', msgCount === 2, `${msgCount} 条`)

  const title = await page.$eval('.conv-item.active .conv-title', (el) => el.innerText.trim())
  check('侧栏标题自动生成', title !== '新会话' && title.length > 0, title)

  const mdHtml = await page.$eval('.msg.assistant .md', (el) => el.innerHTML)
  check('回答按 Markdown 渲染（不再显示原始 **）', !mdHtml.includes('**'))

  // ---------- 刷新持久化 ----------
  await page.reload({ waitUntil: 'networkidle2' })
  await page.waitForSelector('.msg', { timeout: 20000 })
  const afterReload = await page.$$eval('.msg', (els) => els.length)
  check('刷新后消息仍在（落库）', afterReload === 2, `${afterReload} 条`)

  // ---------- 停止生成 ----------
  await page.type('textarea', '写一篇 800 字的文章介绍 FastAPI 的历史。')
  await page.keyboard.press('Enter')
  await page.waitForSelector('.send.stop', { timeout: 60000 })
  await page.waitForFunction(
    () => (document.querySelectorAll('.msg.assistant .md')[1]?.innerText || '').length > 10,
    { timeout: 120000 },
  )
  await page.click('.send.stop')
  await page.waitForFunction(() => !document.querySelector('.send.stop'), { timeout: 60000 })
  await sleep(1200)

  const stopped = await page.evaluate(() => {
    const metas = [...document.querySelectorAll('.msg.assistant .msg-meta')]
    return metas.some((m) => m.innerText.includes('已停止'))
  })
  check('停止生成后显示“已停止”标记', stopped)

  const partialLen = await page.evaluate(() => {
    const blocks = document.querySelectorAll('.msg.assistant .md')
    return blocks.length ? blocks[blocks.length - 1].innerText.length : 0
  })
  check('停止后保留已生成内容', partialLen > 0, `${partialLen} 字`)

  // ---------- P4：参数面板 ----------
  await page.click('.top-actions .ghost')
  await page.waitForSelector('.settings-panel', { timeout: 5000 })
  const modelOptions = await page.$$eval('.settings-panel select option', (els) => els.map((e) => e.value))
  check('参数面板显示模型列表', modelOptions.includes('qwen3.5:9b'), modelOptions.join(','))
  const tempVal = await page.$eval('.settings-panel input[type=range]', (el) => el.value)
  check('温度滑杆带当前值', Number(tempVal) > 0, tempVal)
  await page.click('.settings-head .icon')
  await page.waitForFunction(() => !document.querySelector('.settings-panel'), { timeout: 5000 })
  check('参数面板可关闭', true)

  // ---------- P4：编辑重发 ----------
  await page.click('.msg.user .meta-btn')
  await page.waitForSelector('.edit-area textarea', { timeout: 5000 })
  await page.$eval('.edit-area textarea', (el) => {
    el.value = ''
    el.dispatchEvent(new Event('input', { bubbles: true }))
  })
  await page.type('.edit-area textarea', '用一句话说明什么是向量数据库。')
  await page.click('.edit-actions .mini.primary')
  await page.waitForFunction(
    () => (document.querySelector('.msg.user .content')?.innerText || '').includes('向量数据库'),
    { timeout: 60000 },
  )
  await page.waitForFunction(() => !document.querySelector('.send.stop'), { timeout: 180000 })
  const roles = await page.$$eval('.msg', (els) => els.map((e) => (e.classList.contains('user') ? 'u' : 'a')))
  check('编辑重发后仍是一轮问答', roles.join('') === 'ua', roles.join(''))

  // ---------- P4：代码块复制 ----------
  await page.type('textarea', '写一个 Python 的 hello world，放在代码块里，只给代码。')
  await page.keyboard.press('Enter')
  await page.waitForFunction(() => document.querySelectorAll('.md pre .code-copy').length > 0, {
    timeout: 180000,
  })
  await page.waitForFunction(() => !document.querySelector('.send.stop'), { timeout: 180000 })
  const lang = await page.$eval('.md pre .code-lang', (el) => el.innerText)
  check('代码块有语言标签和复制按钮', lang.length > 0, lang)
  await page.click('.md pre .code-copy')
  await sleep(400)
  const copyLabel = await page.$eval('.md pre .code-copy', (el) => el.innerText)
  check('代码复制按钮有成功反馈', copyLabel === '已复制', copyLabel)

  // ---------- P4：会话搜索 ----------
  await page.type('.search-box input', '不存在的会话xyz')
  await sleep(250)
  const filteredCount = await page.$$eval('.conv-item', (els) => els.length)
  check('会话搜索可过滤', filteredCount === 0, `${filteredCount} 条`)
  await page.$eval('.search-box input', (el) => {
    el.value = ''
    el.dispatchEvent(new Event('input', { bubbles: true }))
  })
  await sleep(250)
  const restoredCount = await page.$$eval('.conv-item', (els) => els.length)
  check('清空搜索恢复列表', restoredCount > 0, `${restoredCount} 条`)

  // ---------- P4：移动端布局 ----------
  await page.setViewport({ width: 390, height: 844 })
  await sleep(400)
  const menuVisible = await page.$eval('.menu-btn', (el) => getComputedStyle(el).display !== 'none')
  check('移动端显示菜单按钮', menuVisible)
  const sidebarX = await page.$eval('.sidebar', (el) => el.getBoundingClientRect().x)
  check('移动端侧栏默认收起', sidebarX < 0, String(Math.round(sidebarX)))
  await page.click('.menu-btn')
  await sleep(400)
  const openX = await page.$eval('.sidebar', (el) => el.getBoundingClientRect().x)
  check('点菜单展开侧栏', Math.abs(openX) < 2, String(Math.round(openX)))
  await page.mouse.click(350, 500)   // 点侧栏右侧的遮罩区域
  await sleep(400)
  const closedX = await page.$eval('.sidebar', (el) => el.getBoundingClientRect().x)
  check('点遮罩收起侧栏', closedX < 0, String(Math.round(closedX)))
  await page.setViewport({ width: 1440, height: 900 })
  await sleep(300)

  // ---------- 知识库模式（真实调项目一）----------
  await page.click('.new-chat')
  await page.waitForFunction(() => document.querySelectorAll('.msg').length === 0, { timeout: 10000 })
  // 新会话会继承上一个会话的知识库开关，先归一到“开”
  const alreadyOn = await page.$eval('.switch', (el) => el.classList.contains('on'))
  if (!alreadyOn) await page.click('.switch')
  const kbOn = await page.$eval('.switch', (el) => el.classList.contains('on'))
  check('知识库开关可切换', kbOn)

  await page.type('textarea', 'FastAPI 怎么声明必填的查询参数？')
  await page.keyboard.press('Enter')
  await page.waitForSelector('.source-chip', { timeout: 240000 })
  const chips = await page.$$eval('.source-chip', (els) => els.map((e) => e.innerText))
  check('知识库模式显示引用来源', chips.length > 0, chips[0])

  await page.waitForFunction(() => !document.querySelector('.send.stop'), { timeout: 240000 })
  check('知识库模式回答完成', true)

  // ---------- 收尾截图 ----------
  await page.screenshot({ path: '..\\backend\\data\\logs\\e2e.png' })
  check('页面无 JS 报错', pageErrors.length === 0, pageErrors.slice(0, 3).join(' | '))
  check('无 4xx/5xx 请求', badResponses.length === 0, badResponses.slice(0, 3).join(' | '))
} catch (err) {
  check(`执行中断：${err.message}`, false)
  await page.screenshot({ path: '..\\backend\\data\\logs\\e2e-fail.png' }).catch(() => {})
} finally {
  await browser.close()
}

const failed = results.filter((r) => !r.ok)
console.log(`\n===== ${results.length - failed.length} passed, ${failed.length} failed =====`)
if (failed.length) {
  console.log('失败项：', failed.map((f) => f.name))
  process.exit(1)
}
