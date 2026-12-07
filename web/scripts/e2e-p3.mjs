/**
 * P3 浏览器端到端测试（真实 Edge + admin/chat/rag + Vite）。
 * 覆盖：后台入口 → 角色/用户/文档管理 → 发布 → 聊天引用跳转 → viewer 权限 → 移动端 → 401。
 * 用法：cd web && node scripts/e2e-p3.mjs
 */
import puppeteer from 'puppeteer-core'

const EDGE = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe'
const WEB = process.env.E2E_WEB || 'http://127.0.0.1:5173'
const ADMIN = process.env.E2E_ADMIN || 'http://127.0.0.1:8200'
const CHAT = process.env.E2E_CHAT || 'http://127.0.0.1:8100'
const stamp = Date.now().toString().slice(-7)
const username = `p3user${stamp}`
const password = 'p3pass12345'
const roleName = `p3role${stamp}`
const docTitle = `P3 浏览器验收 ${stamp}`
const marker = `P3-BROWSER-${stamp}`

const results = []
const pageErrors = []
const check = (name, ok, detail = '') => {
  results.push({ name, ok })
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${detail ? `  [${detail}]` : ''}`)
}
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

async function apiLogin(user, pass) {
  const resp = await fetch(`${ADMIN}/api/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: new URLSearchParams({ username: user, password: pass }),
  })
  if (!resp.ok) throw new Error(`API login failed: ${resp.status}`)
  return resp.json()
}

async function apiRequest(token, url, options = {}) {
  const resp = await fetch(url, {
    ...options,
    headers: {
      ...(options.body ? { 'Content-Type': 'application/json' } : {}),
      Authorization: `Bearer ${token}`,
      ...(options.headers || {}),
    },
  })
  if (!resp.ok && resp.status !== 204) throw new Error(`${resp.status} ${await resp.text()}`)
  return resp.status === 204 ? null : resp.json()
}

const adminSession = await apiLogin('admin', 'admin123')
const adminToken = adminSession.access_token
const beforeConversations = await apiRequest(adminToken, `${CHAT}/api/conversations`)
const beforeIds = new Set(beforeConversations.map((conv) => conv.id))

let userId = null
let docId = null
let createdConversationIds = []

const browser = await puppeteer.launch({
  executablePath: EDGE,
  headless: 'new',
  protocolTimeout: 300000,
  args: ['--no-first-run', '--no-default-browser-check', '--disable-gpu'],
  defaultViewport: { width: 1440, height: 900 },
})
const page = await browser.newPage()
page.setDefaultTimeout(30000)
page.on('pageerror', (error) => pageErrors.push(String(error)))
page.on('console', (message) => {
  // 最后一步故意用失效 token 验证 401，浏览器会把这次网络失败记为 console error。
  if (message.type() === 'error' && !message.text().includes('401')) pageErrors.push(message.text())
})
page.on('dialog', async (dialog) => {
  console.log(`DIALOG  ${dialog.message().slice(0, 80)}`)
  await dialog.accept()
})

async function fill(selector, value) {
  await page.focus(selector)
  await page.keyboard.down('Control')
  await page.keyboard.press('A')
  await page.keyboard.up('Control')
  await page.keyboard.press('Backspace')
  if (value) await page.type(selector, value)
}

async function login(user, pass) {
  await page.waitForSelector('.login-card', { timeout: 20000 })
  await fill('input[autocomplete="username"]', user)
  await fill('input[type="password"]', pass)
  await page.click('.login-submit')
  await page.waitForFunction(() => location.pathname === '/chat', { timeout: 30000 })
  await page.waitForSelector('[data-testid="user-menu"]', { timeout: 20000 })
}

async function openAdminDocuments() {
  await page.waitForSelector('[data-testid="user-menu"]', { timeout: 20000 })
  await page.click('[data-testid="user-menu"]')
  await page.waitForSelector('[data-testid="admin-entry"]', { timeout: 10000 })
  await page.click('[data-testid="admin-entry"]')
  await page.waitForFunction(() => location.pathname.startsWith('/admin/'), { timeout: 30000 })
  await page.waitForSelector('[data-testid="nav-documents"]', { timeout: 20000 })
  await page.waitForSelector('[data-doc-id]', { timeout: 30000 })
}

async function goAdminNav(name) {
  await page.click(`[data-testid="nav-${name}"]`)
  await page.waitForFunction((path) => location.pathname === path, { timeout: 20000 }, `/admin/${name}`)
  await page.waitForSelector('.ui-table, .role-card', { timeout: 20000 })
}

async function waitForIndexed(id) {
  await page.waitForSelector(`[data-doc-id="${id}"] [data-action="unpublish"]`, { timeout: 30000 })
  const rowText = await page.$eval(`[data-doc-id="${id}"]`, (el) => el.innerText)
  if (rowText.includes('同步失败')) {
    // 极端情况下发布同步超时会标记 failed，这里验证后台单篇重建索引可恢复。
    await page.click(`[data-doc-id="${id}"] [data-action="reindex"]`)
  }
  await page.waitForFunction(
    (docId) => {
      const row = document.querySelector(`[data-doc-id="${docId}"]`)
      return row?.innerText.includes('已发布') && row?.innerText.includes('已入库')
    },
    { timeout: 60000 },
    id,
  )
}

try {
  await page.goto(WEB, { waitUntil: 'domcontentloaded', timeout: 30000 })
  await login('admin', 'admin123')
  check('admin 登录进入聊天页', true)

  await openAdminDocuments()
  check('admin 用户菜单可进入管理后台', (await page.$$('[data-doc-id]')).length > 0)

  await page.reload({ waitUntil: 'domcontentloaded', timeout: 8000 }).catch(() => undefined)
  await page.waitForSelector('[data-testid="nav-documents"]', { timeout: 20000 })
  await page.waitForFunction(() => location.pathname === '/admin/documents', { timeout: 10000 })
  check('后台刷新保持登录', true)

  // ---------- 移动端后台 ----------
  await page.setViewport({ width: 390, height: 844 })
  await sleep(500)
  const menuVisible = await page.$eval('.admin-menu', (el) => getComputedStyle(el).display !== 'none')
  check('后台移动端显示菜单按钮', menuVisible)
  const sideX = await page.$eval('.admin-side', (el) => el.getBoundingClientRect().x)
  check('后台移动端侧栏默认收起', sideX < 0, String(Math.round(sideX)))
  await page.click('.admin-menu')
  await sleep(400)
  const openX = await page.$eval('.admin-side', (el) => el.getBoundingClientRect().x)
  check('后台移动端抽屉可展开', Math.abs(openX) < 2, String(Math.round(openX)))
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
  check('后台移动端无页面级横向溢出', overflow <= 1, `${overflow}px`)
  await page.mouse.click(360, 500)
  await sleep(400)
  await page.waitForFunction(() => {
    const el = document.querySelector('.admin-side')
    return el && el.getBoundingClientRect().x < 0
  }, { timeout: 5000 })
  await page.setViewport({ width: 1440, height: 900 })
  await sleep(300)

  // ---------- 角色管理 ----------
  await goAdminNav('roles')
  await page.click('[data-testid="new-role"]')
  await page.waitForSelector('.modal-card', { timeout: 10000 })
  await fill('[data-testid="role-name"]', roleName)
  await fill('[data-testid="role-description"]', 'P3 自动化验收角色')
  await page.click('[data-permission="document:read"]')
  const chatChecked = await page.$eval('[data-permission="chat:use"]', (el) => el.checked)
  check('新建角色默认勾选 chat:use', chatChecked)
  await page.click('[data-testid="save-role"]')
  await page.waitForFunction(() => !document.querySelector('.modal-card'), { timeout: 20000 })
  await page.waitForSelector(`[data-role-card="${roleName}"]`, { timeout: 20000 })
  const roleCard = await page.$(`[data-role-card="${roleName}"]`)
  const roleText = await roleCard.evaluate((el) => el.textContent)
  check('角色创建并显示权限矩阵', roleText.includes('chat:use') && roleText.includes('document:read'), roleName)

  await roleCard.$eval('[data-testid="delete-role"]', (el) => el.click())
  await page.waitForFunction(
    (name) => !document.querySelector(`[data-role-card="${name}"]`),
    { timeout: 20000 },
    roleName,
  )
  check('角色可删除', true)

  // ---------- 用户管理 ----------
  await goAdminNav('users')
  await page.click('[data-testid="new-user"]')
  await page.waitForSelector('.modal-card', { timeout: 10000 })
  await fill('[data-testid="user-username"]', username)
  await fill('[data-testid="user-email"]', `${username}@example.com`)
  await fill('[data-testid="user-fullname"]', 'P3 编辑')
  await fill('[data-testid="user-password"]', password)
  await page.click('[data-role="viewer"]')
  await page.click('[data-role="editor"]')
  await page.click('[data-testid="save-user"]')
  await page.waitForFunction(() => !document.querySelector('.modal-card'), { timeout: 20000 })
  await fill('[data-testid="user-search"]', username)
  await page.waitForFunction(
    (name) => [...document.querySelectorAll('[data-user-id]')].some((el) => el.innerText.includes(name)),
    { timeout: 15000 },
    username,
  )
  const userRow = await page.evaluateHandle(
    (name) => [...document.querySelectorAll('[data-user-id]')].find((el) => el.innerText.includes(name)),
    username,
  )
  const userElement = userRow.asElement()
  if (!userElement) throw new Error('测试用户行未出现')
  userId = Number(await userElement.evaluate((el) => el.getAttribute('data-user-id')))
  const userText = await userElement.evaluate((el) => el.textContent)
  check('用户创建并分配 editor 角色', userText.includes('editor') && userText.includes(username), username)

  await page.click(`[data-user-id="${userId}"] [data-testid="toggle-user"]`)
  await page.waitForFunction(
    (name) => {
      const row = [...document.querySelectorAll('[data-user-id]')].find((el) => el.innerText.includes(name))
      return row?.innerText.includes('停用')
    },
    { timeout: 15000 },
    username,
  )
  await page.click(`[data-user-id="${userId}"] [data-testid="toggle-user"]`)
  await page.waitForFunction(
    (name) => {
      const row = [...document.querySelectorAll('[data-user-id]')].find((el) => el.innerText.includes(name))
      return row?.innerText.includes('启用')
    },
    { timeout: 15000 },
    username,
  )
  check('用户可停用并重新启用', true)

  // ---------- 文档管理 ----------
  await goAdminNav('documents')
  await page.click('[data-testid="new-document"]')
  await page.waitForSelector('.modal-card', { timeout: 10000 })
  await fill('[data-testid="document-title"]', docTitle)
  await fill('[data-testid="document-category"]', 'guide')
  await fill(
    '[data-testid="document-content"]',
    `这是 P3 浏览器验收文档。唯一标记：${marker}。用于验证文档发布、检索和引用跳转。`,
  )
  await page.click('[data-testid="save-document"]')
  await page.waitForFunction(() => !document.querySelector('.modal-card'), { timeout: 20000 })
  await fill('[data-testid="document-search"]', marker)
  await page.waitForFunction(() => document.querySelectorAll('[data-doc-id]').length === 1, { timeout: 20000 })
  const docRow = await page.$('[data-doc-id]')
  docId = Number(await docRow.evaluate((el) => el.getAttribute('data-doc-id')))
  check('草稿创建后出现在文档列表', Boolean(docId), String(docId))

  await docRow.$eval('.doc-title', (el) => el.click())
  await page.waitForSelector('.modal-card', { timeout: 10000 })
  const currentContent = await page.$eval('[data-testid="document-content"]', (el) => el.value)
  await fill('[data-testid="document-content"]', `${currentContent}\n编辑补充：P3-EDIT-${stamp}。`)
  await page.click('[data-testid="save-document"]')
  await page.waitForFunction(() => !document.querySelector('.modal-card'), { timeout: 20000 })
  await page.waitForFunction(
    (id) => {
      const row = document.querySelector(`[data-doc-id="${id}"]`)
      return row?.innerText.includes('v2')
    },
    { timeout: 15000 },
    docId,
  )
  check('编辑草稿后版本递增到 v2', true)

  await page.click(`[data-doc-id="${docId}"] [data-action="publish"]`)
  await waitForIndexed(docId)
  check('文档发布后进入索引', true)

  await page.click(`[data-doc-id="${docId}"] [data-action="unpublish"]`)
  await page.waitForFunction(
    (id) => {
      const row = document.querySelector(`[data-doc-id="${id}"]`)
      return row?.innerText.includes('草稿') && row?.innerText.includes('未入库')
    },
    { timeout: 30000 },
    docId,
  )
  check('文档可下架并移出索引', true)

  await page.click(`[data-doc-id="${docId}"] [data-action="publish"]`)
  await waitForIndexed(docId)
  check('下架后可重新发布', true)

  // ---------- 聊天引用跳转 ----------
  await page.click('.admin-ghost')
  await page.waitForSelector('.new-chat', { timeout: 20000 })
  await page.click('.new-chat')
  await page.waitForFunction(() => document.querySelectorAll('.msg').length === 0, { timeout: 10000 })
  const kbOn = await page.$eval('.switch', (el) => el.classList.contains('on'))
  if (!kbOn) {
    await page.click('.switch')
    await page.waitForFunction(() => document.querySelector('.switch')?.classList.contains('on'), {
      timeout: 5000,
    })
  }
  check('聊天已开启知识库模式', true)
  await fill('textarea', `请回答：${marker} 对应的文档标题是什么？`)
  await page.keyboard.press('Enter')
  const sourceSelector = `a.source-link[href="/documents/${docId}"]`
  await page.waitForSelector(sourceSelector, { timeout: 180000 })
  const sourceText = await page.$eval(sourceSelector, (el) => el.textContent)
  check('知识库回答引用目标文档', sourceText.includes(docTitle) && sourceText.includes(`#${docId}`), sourceText.trim())

  const targetPromise = browser.waitForTarget((target) => target.url().includes(`/documents/${docId}`), {
    timeout: 20000,
  })
  await page.click(sourceSelector)
  const target = await targetPromise
  let detailPage = null
  for (let i = 0; i < 40 && !detailPage; i += 1) {
    detailPage = await target.page()
    if (!detailPage) await sleep(250)
  }
  if (!detailPage) throw new Error('引用跳转的新标签页未打开')
  detailPage.setDefaultTimeout(30000)
  await detailPage.waitForSelector('[data-testid="detail-title"]', { timeout: 30000 })
  const detailTitle = await detailPage.$eval('[data-testid="detail-title"]', (el) => el.textContent.trim())
  const detailContent = await detailPage.$eval('.detail-content', (el) => el.textContent)
  check('引用链接打开只读文档页', detailTitle === docTitle, detailTitle)
  check('只读文档页展示正文标记', detailContent.includes(marker))
  await detailPage.close()

  if (await page.$('.send.stop')) {
    await page.click('.send.stop')
    await page.waitForFunction(() => !document.querySelector('.send.stop'), { timeout: 30000 })
  }

  // ---------- 清理文档 ----------
  await page.click('[data-testid="user-menu"]')
  await page.click('[data-testid="admin-entry"]')
  await page.waitForSelector('[data-testid="nav-documents"]', { timeout: 20000 })
  await fill('[data-testid="document-search"]', marker)
  await page.waitForSelector(`[data-doc-id="${docId}"]`, { timeout: 20000 })
  await page.click(`[data-doc-id="${docId}"] [data-testid="delete-document"]`)
  await page.waitForFunction(
    (id) => !document.querySelector(`[data-doc-id="${id}"]`),
    { timeout: 30000 },
    docId,
  )
  check('文档可从后台删除', true)
  docId = null

  // ---------- 清理用户 ----------
  await goAdminNav('users')
  await fill('[data-testid="user-search"]', username)
  await page.waitForSelector(`[data-user-id="${userId}"]`, { timeout: 20000 })
  await page.click(`[data-user-id="${userId}"] [data-testid="delete-user"]`)
  await page.waitForFunction(
    (id) => !document.querySelector(`[data-user-id="${id}"]`),
    { timeout: 20000 },
    userId,
  )
  check('测试用户可从后台删除', true)
  userId = null

  // ---------- viewer 权限 ----------
  await page.click('.admin-logout')
  await page.waitForSelector('.login-card', { timeout: 20000 })
  await login('viewer', 'viewer123')
  check('viewer 可登录聊天页', true)

  await page.click('[data-testid="user-menu"]')
  await page.waitForSelector('.user-pop', { timeout: 5000 })
  const viewerAdminEntry = await page.$('[data-testid="admin-entry"]')
  check('viewer 用户菜单不显示管理入口', viewerAdminEntry === null)
  await page.click('[data-testid="user-menu"]')
  const kbDisabled = await page.$eval('.switch', (el) => el.classList.contains('disabled'))
  check('viewer 知识库开关可用（只读）', !kbDisabled)

  await page
    .goto(`${WEB}/admin/documents`, { waitUntil: 'domcontentloaded', timeout: 8000 })
    .catch(() => undefined)
  await page.waitForFunction(() => location.pathname === '/chat', { timeout: 20000 })
  check('viewer 直接访问后台被路由拦截', true)

  await page
    .goto(`${WEB}/documents/1`, { waitUntil: 'domcontentloaded', timeout: 8000 })
    .catch(() => undefined)
  await page.waitForSelector('[data-testid="detail-title"]', { timeout: 20000 })
  const viewerDetail = await page.$eval('[data-testid="detail-title"]', (el) => el.textContent.trim())
  check('viewer 可打开已发布文档详情', viewerDetail.length > 0, viewerDetail)

  // ---------- 401 ----------
  await page.evaluate(() => localStorage.setItem('platform_token', 'invalid.token.value'))
  await page
    .goto(`${WEB}/chat`, { waitUntil: 'domcontentloaded', timeout: 8000 })
    .catch(() => undefined)
  await page.waitForFunction(() => location.pathname === '/login', { timeout: 20000 })
  const cleared = await page.evaluate(() => localStorage.getItem('platform_token'))
  check('失效 token 自动回登录页', cleared === null)

  check('页面无 JS 运行错误', pageErrors.length === 0, pageErrors.slice(0, 3).join(' | '))
} catch (error) {
  check(`执行中断：${error.message}`, false)
  await page.screenshot({ path: 'p3-e2e-fail.png' }).catch(() => undefined)
} finally {
  // 清理测试数据
  try {
    if (docId) await apiRequest(adminToken, `${ADMIN}/api/documents/${docId}`, { method: 'DELETE' })
  } catch {
    /* 已删除 */
  }
  try {
    const roles = await apiRequest(adminToken, `${ADMIN}/api/roles`)
    const role = roles.find((item) => item.name === roleName)
    if (role) await apiRequest(adminToken, `${ADMIN}/api/roles/${role.id}`, { method: 'DELETE' })
  } catch {
    /* 已删除或仍有关联用户 */
  }
  try {
    if (userId) await apiRequest(adminToken, `${ADMIN}/api/users/${userId}`, { method: 'DELETE' })
    else {
      const found = await apiRequest(adminToken, `${ADMIN}/api/users?search=${encodeURIComponent(username)}`)
      const testUser = found.items?.find((item) => item.username === username)
      if (testUser) await apiRequest(adminToken, `${ADMIN}/api/users/${testUser.id}`, { method: 'DELETE' })
    }
  } catch {
    /* 已删除 */
  }
  try {
    const conversations = await apiRequest(adminToken, `${CHAT}/api/conversations`)
    createdConversationIds = conversations.filter((conv) => !beforeIds.has(conv.id)).map((conv) => conv.id)
    for (const id of createdConversationIds) {
      await fetch(`${CHAT}/api/conversations/${id}`, {
        method: 'DELETE',
        headers: { Authorization: `Bearer ${adminToken}` },
      })
    }
  } catch {
    /* 忽略清理失败 */
  }
  await browser.close()
}

const failed = results.filter((item) => !item.ok)
console.log(`\n===== ${results.length - failed.length} passed, ${failed.length} failed =====`)
if (failed.length) {
  console.log('失败项：', failed.map((item) => item.name))
  process.exit(1)
}
