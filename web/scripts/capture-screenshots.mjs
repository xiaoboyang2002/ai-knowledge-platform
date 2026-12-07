/**
 * 演示截图（真实 Edge + 8080 单入口 + 真实 Ollama）。
 * 用法：cd web && node scripts/capture-screenshots.mjs
 * 输出：docs/screenshots/01-login.png ... 04-viewer-denied.png
 */
import fs from 'node:fs'
import path from 'node:path'
import puppeteer from 'puppeteer-core'

const EDGE = process.env.EDGE_PATH || 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe'
const BASE = (process.env.E2E_WEB || 'http://127.0.0.1:8080').replace(/\/$/, '')
const OUT = path.resolve('..', 'docs', 'screenshots')
fs.mkdirSync(OUT, { recursive: true })
const stamp = Date.now().toString().slice(-7)
const marker = `DEMO-${stamp}`
const docTitle = `演示文档 ${stamp}`
let docId = null
let adminToken = null
let conversationIds = new Set()

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

async function apiLogin(username, password) {
  const response = await fetch(`${BASE}/api/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: new URLSearchParams({ username, password }),
  })
  if (!response.ok) throw new Error(`login ${username}: ${response.status}`)
  return (await response.json()).access_token
}

async function api(token, pathname, options = {}) {
  const response = await fetch(`${BASE}${pathname}`, {
    ...options,
    headers: {
      ...(options.body ? { 'Content-Type': 'application/json' } : {}),
      Authorization: `Bearer ${token}`,
      ...(options.headers || {}),
    },
  })
  const text = await response.text()
  return { response, body: text ? JSON.parse(text) : null }
}

async function waitIndexed(id) {
  for (let i = 0; i < 40; i += 1) {
    const { body } = await api(adminToken, `/api/documents/${id}`)
    if (body?.index_status === 'indexed') return true
    await sleep(1500)
  }
  return false
}

const browser = await puppeteer.launch({
  executablePath: EDGE,
  headless: 'new',
  protocolTimeout: 300000,
  args: ['--no-first-run', '--no-default-browser-check', '--disable-gpu'],
  defaultViewport: { width: 1440, height: 900 },
})
const page = await browser.newPage()
page.setDefaultTimeout(30000)

async function fill(selector, value) {
  await page.focus(selector)
  await page.keyboard.down('Control')
  await page.keyboard.press('A')
  await page.keyboard.up('Control')
  await page.keyboard.press('Backspace')
  if (value) await page.type(selector, value)
}

async function login(username, password) {
  await page.waitForSelector('.login-card', { timeout: 20000 })
  await fill('input[autocomplete="username"]', username)
  await fill('input[type="password"]', password)
  await page.click('.login-submit')
  await page.waitForFunction(() => location.pathname === '/chat', { timeout: 30000 })
  await page.waitForSelector('[data-testid="user-menu"]', { timeout: 20000 })
}

try {
  adminToken = await apiLogin('admin', 'admin123')
  const created = await api(adminToken, '/api/documents', {
    method: 'POST',
    body: JSON.stringify({
      title: docTitle,
      content:
        `${marker} 这篇文档用于三分钟演示。` +
        '它说明知识库文档发布后会被切片、向量化，并在聊天回答中以引用来源展示。',
      category: 'guide',
      status: 'published',
    }),
  })
  if (created.response.status !== 201) throw new Error(`create demo doc: ${created.response.status}`)
  docId = created.body.id
  if (!(await waitIndexed(docId))) throw new Error('演示文档索引超时')

  const existing = await api(adminToken, '/api/conversations')
  conversationIds = new Set((existing.body || []).map((item) => item.id))

  await page.goto(`${BASE}/login`, { waitUntil: 'domcontentloaded', timeout: 30000 })
  await page.waitForSelector('.login-card', { timeout: 20000 })
  await page.screenshot({ path: path.join(OUT, '01-login.png') })
  console.log('saved 01-login.png')

  await login('admin', 'admin123')
  await page.goto(`${BASE}/admin/documents`, { waitUntil: 'domcontentloaded', timeout: 30000 })
  await page.waitForSelector('[data-testid="nav-documents"]', { timeout: 20000 })
  await page.waitForSelector('[data-doc-id]', { timeout: 30000 })
  await page.screenshot({ path: path.join(OUT, '02-documents.png') })
  console.log('saved 02-documents.png')

  await page.goto(`${BASE}/chat`, { waitUntil: 'domcontentloaded', timeout: 30000 })
  await page.waitForSelector('.new-chat', { timeout: 20000 })
  await page.click('.new-chat')
  await page.waitForFunction(() => document.querySelectorAll('.msg').length === 0, { timeout: 10000 })
  const kbOn = await page.$eval('.switch', (el) => el.classList.contains('on'))
  if (!kbOn) {
    await page.click('.switch')
    await page.waitForFunction(() => document.querySelector('.switch')?.classList.contains('on'), { timeout: 5000 })
  }
  await fill('textarea', `请回答：${marker} 对应的文档标题是什么？`)
  await page.keyboard.press('Enter')
  await page.waitForSelector('.source-link', { timeout: 240000 })
  await page.waitForFunction(() => !document.querySelector('.send.stop'), { timeout: 240000 })
  await sleep(800)
  await page.evaluate(() => {
    const el = document.querySelector('.messages')
    if (el) el.scrollTop = el.scrollHeight
  })
  await sleep(300)
  await page.screenshot({ path: path.join(OUT, '03-chat-citation.png') })
  console.log('saved 03-chat-citation.png')

  // 切到 viewer，验证后台入口隐藏；直接访问后台会被路由守卫送回聊天页。
  await page.evaluate(() => localStorage.clear())
  await page.goto(`${BASE}/login`, { waitUntil: 'domcontentloaded', timeout: 30000 })
  await login('viewer', 'viewer123')
  await page.goto(`${BASE}/admin/documents`, { waitUntil: 'domcontentloaded', timeout: 15000 }).catch(() => undefined)
  await page.waitForFunction(() => location.pathname === '/chat', { timeout: 20000 })
  await page.waitForSelector('[data-testid="user-menu"]', { timeout: 20000 })
  await page.click('[data-testid="user-menu"]')
  await page.waitForSelector('.user-pop', { timeout: 5000 })
  await page.screenshot({ path: path.join(OUT, '04-viewer-denied.png') })
  console.log('saved 04-viewer-denied.png')
} finally {
  try {
    if (adminToken) {
      if (docId) await api(adminToken, `/api/documents/${docId}`, { method: 'DELETE' })
      const current = await api(adminToken, '/api/conversations')
      for (const conversation of current.body || []) {
        if (!conversationIds.has(conversation.id)) {
          await api(adminToken, `/api/conversations/${conversation.id}`, { method: 'DELETE' })
        }
      }
    }
  } catch {
    /* 清理失败不阻塞截图结果 */
  }
  await browser.close()
}
