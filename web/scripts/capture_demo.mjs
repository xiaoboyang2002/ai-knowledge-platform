/**
 * 生成演示用截图（真实 Edge + 真实后端 + 真实 Ollama）。
 * 用法：cd frontend && node scripts/capture_demo.mjs
 * 输出：../docs/screenshots/*.png
 */
import fs from 'node:fs'
import path from 'node:path'
import puppeteer from 'puppeteer-core'

const EDGE = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe'
const URL = 'http://127.0.0.1:5173'
const API = 'http://127.0.0.1:8100'
const OUT = path.resolve('..', 'docs', 'screenshots')
fs.mkdirSync(OUT, { recursive: true })

const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

// 清空测试会话，保证首屏干净
const existing = await (await fetch(`${API}/api/conversations`)).json()
for (const c of existing) await fetch(`${API}/api/conversations/${c.id}`, { method: 'DELETE' })

const browser = await puppeteer.launch({
  executablePath: EDGE,
  headless: 'new',
  protocolTimeout: 900000,
  args: ['--no-first-run', '--no-default-browser-check', '--disable-gpu'],
  defaultViewport: { width: 1440, height: 900 },
})
const page = await browser.newPage()
page.setDefaultTimeout(300000)
await page.goto(URL, { waitUntil: 'networkidle2' })
await page.waitForSelector('.new-chat', { timeout: 20000 })

const shot = async (name) => {
  await page.screenshot({ path: path.join(OUT, name) })
  console.log('saved', name)
}
const idle = () => page.waitForFunction(() => !document.querySelector('.send.stop'), { timeout: 240000 })

// 01 首页
await shot('01-home.png')

// 02 普通模式 + 代码块
await page.click('.new-chat')
await page.type('textarea', '写一个最小的 FastAPI GET 接口，带一个查询参数，只给代码和一句说明。')
await page.keyboard.press('Enter')
await page.waitForSelector('.md pre .code-copy', { timeout: 240000 })
await idle()
await sleep(600)
await shot('02-chat-code.png')

// 03 编辑态
await page.click('.msg.user .meta-btn')
await page.waitForSelector('.edit-area textarea', { timeout: 5000 })
await shot('03-edit.png')
await page.click('.edit-actions .mini')   // 取消
await page.waitForFunction(() => !document.querySelector('.edit-area'), { timeout: 5000 })

// 04 参数面板
await page.click('.top-actions .ghost')
await page.waitForSelector('.settings-panel', { timeout: 5000 })
await shot('04-settings.png')
await page.click('.settings-head .icon')
await page.waitForFunction(() => !document.querySelector('.settings-panel'), { timeout: 5000 })

// 05 知识库模式 + 引用
await page.click('.new-chat')
await page.waitForFunction(() => document.querySelectorAll('.msg').length === 0, { timeout: 10000 })
const kbOn = await page.$eval('.switch', (el) => el.classList.contains('on'))
if (!kbOn) await page.click('.switch')
await page.type('textarea', 'FastAPI 怎么声明必填的查询参数？')
await page.keyboard.press('Enter')
await page.waitForSelector('.source-chip', { timeout: 300000 })
await idle()
await sleep(600)
await page.evaluate(() => { const el = document.querySelector('.messages'); if (el) el.scrollTop = el.scrollHeight })
await sleep(400)
await shot('05-kb-sources.png')

// 06/07 移动端
await page.setViewport({ width: 390, height: 844 })
await sleep(500)
await shot('06-mobile-chat.png')
await page.click('.menu-btn')
await sleep(500)
await shot('07-mobile-menu.png')
await page.setViewport({ width: 1440, height: 900 })

await browser.close()
console.log('done ->', OUT)
