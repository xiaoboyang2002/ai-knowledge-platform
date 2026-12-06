/**
 * P1 登录与路由冒烟测试（真实 Edge + admin/chat 后端）。
 * 覆盖：未登录跳登录页 → admin 登录 → 进入聊天 → 刷新保持登录 → 退出回登录页。
 * 用法：node scripts/e2e-login.mjs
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

const browser = await puppeteer.launch({
  executablePath: EDGE,
  headless: 'new',
  protocolTimeout: 120000,
  args: ['--no-first-run', '--no-default-browser-check', '--disable-gpu'],
  defaultViewport: { width: 1440, height: 900 },
})
const page = await browser.newPage()
page.on('pageerror', (e) => pageErrors.push(String(e)))
page.on('console', (m) => { if (m.type() === 'error') pageErrors.push(m.text()) })

try {
  await page.goto(URL, { waitUntil: 'networkidle2' })
  await page.waitForFunction(() => location.pathname === '/login', { timeout: 15000 })
  check('未登录访问自动跳转登录页', true)

  await page.waitForSelector('.login-card', { timeout: 10000 })
  const fill = async (selector, value) => {
    await page.$eval(selector, (el) => {
      el.value = ''
      el.dispatchEvent(new Event('input', { bubbles: true }))
    })
    await page.type(selector, value)
  }
  await fill('input[autocomplete="username"]', 'admin')
  await fill('input[type="password"]', 'admin123')
  const loginResponse = page.waitForResponse((response) => response.url().includes('/api/auth/login'))
  await page.click('.login-submit')
  const loginResult = await loginResponse
  check('登录接口返回 200', loginResult.status() === 200, String(loginResult.status()))

  await page.waitForFunction(() => location.pathname === '/chat', { timeout: 20000 })
  await page.waitForSelector('.user-name', { timeout: 10000 })
  const userName = await page.$eval('.user-name', (el) => el.textContent.trim())
  check('admin 登录后进入聊天页', userName === 'admin', userName)

  const token = await page.evaluate(() => localStorage.getItem('platform_token'))
  check('token 已写入本地会话', Boolean(token))

  await page.setViewport({ width: 390, height: 844 })
  await new Promise((resolve) => setTimeout(resolve, 500))
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
  check('移动端聊天页无横向溢出', overflow <= 1, `${overflow}px`)

  await page.reload({ waitUntil: 'networkidle2' })
  await page.waitForFunction(() => location.pathname === '/chat', { timeout: 15000 })
  await page.waitForSelector('.user-name', { timeout: 10000 })
  check('刷新后保持登录', true)

  await page.click('[data-testid="user-menu"]')
  await page.waitForSelector('.user-pop', { timeout: 5000 })
  check('admin 用户菜单显示管理后台入口', Boolean(await page.$('[data-testid="admin-entry"]')))
  await page.click('.logout')
  await page.waitForFunction(() => location.pathname === '/login', { timeout: 10000 })
  const cleared = await page.evaluate(() => localStorage.getItem('platform_token'))
  check('退出后清理 token 并回登录页', cleared === null)
} catch (error) {
  check('测试执行完成', false, error.message)
} finally {
  await browser.close()
}

if (pageErrors.length) {
  console.log('\n浏览器错误：')
  for (const error of pageErrors) console.log(`- ${error}`)
}
const failed = results.filter((item) => !item.ok)
console.log(`\n${results.length - failed.length}/${results.length} passed`)
process.exit(failed.length || pageErrors.length ? 1 : 0)
