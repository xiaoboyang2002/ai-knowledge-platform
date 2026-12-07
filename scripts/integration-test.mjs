/**
 * 跨服务集成验收：统一 JWT、权限矩阵、文档可见性、会话隔离、内部接口暴露。
 * 默认走本地 8080 单入口；需要 admin/chat/rag 已启动。
 *
 * 用法：node scripts/integration-test.mjs
 */
const BASE = (process.env.E2E_BASE || 'http://127.0.0.1:8080').replace(/\/$/, '')
const RAG = (process.env.E2E_RAG || 'http://127.0.0.1:8000').replace(/\/$/, '')
const stamp = Date.now().toString().slice(-7)
const draftMarker = `INT-DRAFT-${stamp}`
const pubMarker = `INT-PUB-${stamp}`

const results = []
const check = (name, ok, detail = '') => {
  results.push({ name, ok })
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${detail ? `  [${detail}]` : ''}`)
}

async function login(username, password) {
  const response = await fetch(`${BASE}/api/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: new URLSearchParams({ username, password }),
  })
  if (!response.ok) throw new Error(`login ${username}: ${response.status}`)
  return response.json()
}

async function request(token, path, options = {}) {
  return fetch(`${BASE}${path}`, {
    ...options,
    headers: {
      ...(options.body ? { 'Content-Type': 'application/json' } : {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(options.headers || {}),
    },
  })
}

async function json(token, path, options = {}) {
  const response = await request(token, path, options)
  const text = await response.text()
  let body = null
  try {
    body = text ? JSON.parse(text) : null
  } catch {
    body = text
  }
  return { response, body }
}

async function expectStatus(name, promise, expected) {
  try {
    const response = await promise
    check(name, response.status === expected, `HTTP ${response.status}`)
    return response
  } catch (error) {
    check(name, false, error.message)
    return null
  }
}

const createdDocs = []
const createdConversations = []

try {
  const health = await fetch(`${BASE}/api/health`)
  check('8080 网关健康', health.ok, `HTTP ${health.status}`)

  const admin = await login('admin', 'admin123')
  const editor = await login('editor', 'editor123')
  const viewer = await login('viewer', 'viewer123')
  check('三个演示账号可通过 8080 登录', Boolean(admin.access_token && editor.access_token && viewer.access_token))

  // ---------- 匿名 / JWT ----------
  await expectStatus('匿名访问文档接口返回 401', request(null, '/api/documents'), 401)
  await expectStatus('匿名访问会话接口返回 401', request(null, '/api/conversations'), 401)

  const tampered = admin.access_token.slice(0, -1) +
    (admin.access_token.endsWith('a') ? 'b' : 'a')
  await expectStatus(
    '篡改 JWT 返回 401',
    request(tampered, '/api/auth/me'),
    401,
  )

  const adminChat = await request(admin.access_token, '/api/conversations')
  const viewerChat = await request(viewer.access_token, '/api/conversations')
  check('admin 的 JWT 可跨服务调用 chat', adminChat.status === 200, `HTTP ${adminChat.status}`)
  check('viewer 的 JWT 可跨服务调用 chat', viewerChat.status === 200, `HTTP ${viewerChat.status}`)

  // ---------- 权限矩阵 ----------
  await expectStatus('viewer 不能管用户', request(viewer.access_token, '/api/users'), 403)
  await expectStatus('viewer 不能管角色', request(viewer.access_token, '/api/roles'), 403)
  await expectStatus(
    'editor 不能管用户',
    request(editor.access_token, '/api/users'),
    403,
  )
  await expectStatus(
    'editor 不能管角色',
    request(editor.access_token, '/api/roles'),
    403,
  )
  const adminUsers = await request(admin.access_token, '/api/users')
  check('admin 可以管用户', adminUsers.status === 200, `HTTP ${adminUsers.status}`)

  // ---------- 文档可见性 ----------
  const draft = await json(editor.access_token, '/api/documents', {
    method: 'POST',
    body: JSON.stringify({
      title: `集成测试草稿 ${stamp}`,
      content: `${draftMarker} 这段正文只允许编辑者和管理员看到。`,
      category: 'guide',
      status: 'draft',
    }),
  })
  if (draft.response.status !== 201) throw new Error(`create draft: ${draft.response.status}`)
  createdDocs.push(draft.body.id)

  const published = await json(editor.access_token, '/api/documents', {
    method: 'POST',
    body: JSON.stringify({
      title: `集成测试已发布 ${stamp}`,
      content: `${pubMarker} 这段正文允许所有已登录用户检索。`,
      category: 'guide',
      status: 'published',
    }),
  })
  if (published.response.status !== 201) throw new Error(`create published: ${published.response.status}`)
  createdDocs.push(published.body.id)

  let indexed = false
  for (let i = 0; i < 30; i += 1) {
    const current = await json(admin.access_token, `/api/documents/${published.body.id}`)
    if (current.body?.index_status === 'indexed') {
      indexed = true
      break
    }
    await new Promise((resolve) => setTimeout(resolve, 1000))
  }
  check('发布文档同步到 RAG 索引', indexed)

  const viewerDraftList = await json(viewer.access_token, `/api/documents?search=${draftMarker}`)
  check(
    'viewer 列表不返回草稿',
    viewerDraftList.response.status === 200 && viewerDraftList.body.total === 0,
    `HTTP ${viewerDraftList.response.status}, total=${viewerDraftList.body?.total}`,
  )
  const viewerPubList = await json(viewer.access_token, `/api/documents?search=${pubMarker}`)
  check(
    'viewer 列表返回已发布文档',
    viewerPubList.response.status === 200 && viewerPubList.body.total === 1,
    `HTTP ${viewerPubList.response.status}, total=${viewerPubList.body?.total}`,
  )
  await expectStatus(
    'viewer 读取草稿详情返回 403',
    request(viewer.access_token, `/api/documents/${draft.body.id}`),
    403,
  )
  const viewerPublished = await request(viewer.access_token, `/api/documents/${published.body.id}`)
  check('viewer 可读已发布文档详情', viewerPublished.status === 200, `HTTP ${viewerPublished.status}`)
  await expectStatus(
    'viewer 不能按草稿状态筛选',
    request(viewer.access_token, '/api/documents?status=draft'),
    403,
  )

  // ---------- 会话隔离 ----------
  const adminConversation = await json(admin.access_token, '/api/conversations', {
    method: 'POST',
    body: JSON.stringify({ title: `集成测试隔离会话 ${stamp}` }),
  })
  if (adminConversation.response.status !== 200) {
    throw new Error(`create conversation: ${adminConversation.response.status}`)
  }
  const cid = adminConversation.body.id
  createdConversations.push(cid)
  await expectStatus(
    'viewer 不能读取 admin 会话',
    request(viewer.access_token, `/api/conversations/${cid}`),
    404,
  )
  await expectStatus(
    'viewer 不能修改 admin 会话',
    request(viewer.access_token, `/api/conversations/${cid}`, {
      method: 'PATCH',
      body: JSON.stringify({ title: '越权修改' }),
    }),
    404,
  )

  // ---------- 内部接口 ----------
  const gatewayInternal = await fetch(`${BASE}/internal/documents/999`, { method: 'PUT' })
  check('8080 不暴露 /internal', [404, 405].includes(gatewayInternal.status), `HTTP ${gatewayInternal.status}`)
  const ragNoToken = await fetch(`${RAG}/internal/documents/999`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({}),
  })
  check('RAG /internal 无服务令牌返回 401', ragNoToken.status === 401, `HTTP ${ragNoToken.status}`)
} catch (error) {
  check(`执行中断：${error.message}`, false)
} finally {
  try {
    const admin = await login('admin', 'admin123')
    for (const id of createdDocs) {
      await fetch(`${BASE}/api/documents/${id}`, {
        method: 'DELETE',
        headers: { Authorization: `Bearer ${admin.access_token}` },
      })
    }
    for (const id of createdConversations) {
      await fetch(`${BASE}/api/conversations/${id}`, {
        method: 'DELETE',
        headers: { Authorization: `Bearer ${admin.access_token}` },
      })
    }
  } catch {
    /* 清理失败不应掩盖验收结果 */
  }
}

const failed = results.filter((item) => !item.ok)
console.log(`\n===== ${results.length - failed.length} passed, ${failed.length} failed =====`)
if (failed.length) {
  console.log('失败项：', failed.map((item) => item.name))
  process.exit(1)
}
