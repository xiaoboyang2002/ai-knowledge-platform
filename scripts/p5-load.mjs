/**
 * P5 入口压测：20 并发 × 10 轮（等价 JMeter 20×10），并单独测 SSE 首 token / 完整时长。
 * 用法：node scripts/p5-load.mjs
 * 输出：docs/reports/p5-load.json（可通过 P5_LOAD_OUT 覆盖）
 */
import fs from 'node:fs'
import path from 'node:path'

const BASE = (process.env.E2E_BASE || 'http://127.0.0.1:8080').replace(/\/$/, '')
const CONCURRENCY = Number(process.env.P5_CONCURRENCY || 20)
const LOOPS = Number(process.env.P5_LOOPS || 10)
const OUT = process.env.P5_LOAD_OUT || 'docs/reports/p5-load.json'

async function login() {
  const response = await fetch(`${BASE}/api/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: new URLSearchParams({ username: 'admin', password: 'admin123' }),
  })
  if (!response.ok) throw new Error(`login: ${response.status}`)
  return (await response.json()).access_token
}

const token = await login()
const headers = { Authorization: `Bearer ${token}` }

const endpoints = [
  { name: 'gateway_healthz', path: '/healthz', auth: false },
  { name: 'auth_me', path: '/api/auth/me', auth: true },
  { name: 'documents', path: '/api/documents?page=1&page_size=5', auth: true },
  { name: 'conversations', path: '/api/conversations', auth: true },
]

function percentile(values, p) {
  if (!values.length) return 0
  const sorted = [...values].sort((a, b) => a - b)
  return sorted[Math.min(sorted.length - 1, Math.round((sorted.length - 1) * p))]
}

async function timed(url, options) {
  const started = performance.now()
  const response = await fetch(url, options)
  await response.arrayBuffer()
  return { status: response.status, ms: performance.now() - started }
}

// 预热，避免首个请求的 JIT / 连接建立影响分位数。
for (const endpoint of endpoints) {
  await timed(`${BASE}${endpoint.path}`, { headers: endpoint.auth ? headers : {} })
}

const metrics = Object.fromEntries(endpoints.map((endpoint) => [endpoint.name, []]))
const errors = []
const started = performance.now()
await Promise.all(
  Array.from({ length: CONCURRENCY }, async (_, worker) => {
    for (let loop = 0; loop < LOOPS; loop += 1) {
      for (const endpoint of endpoints) {
        try {
          const result = await timed(`${BASE}${endpoint.path}`, {
            headers: endpoint.auth ? headers : {},
          })
          metrics[endpoint.name].push(result.ms)
          if (result.status !== 200) {
            errors.push(`${endpoint.name} worker=${worker} loop=${loop} HTTP ${result.status}`)
          }
        } catch (error) {
          errors.push(`${endpoint.name} worker=${worker} loop=${loop} ${error.message}`)
        }
      }
    }
  }),
)
const wallMs = performance.now() - started

const summary = Object.fromEntries(
  Object.entries(metrics).map(([name, values]) => [
    name,
    {
      requests: values.length,
      avg_ms: Math.round(values.reduce((sum, value) => sum + value, 0) / (values.length || 1)),
      p50_ms: Math.round(percentile(values, 0.5)),
      p95_ms: Math.round(percentile(values, 0.95)),
      max_ms: Math.round(Math.max(...values, 0)),
    },
  ]),
)
const allLatencies = Object.values(metrics).flat()
const overall = {
  concurrency: CONCURRENCY,
  loops: LOOPS,
  requests: allLatencies.length,
  wall_ms: Math.round(wallMs),
  avg_ms: Math.round(allLatencies.reduce((sum, value) => sum + value, 0) / (allLatencies.length || 1)),
  p50_ms: Math.round(percentile(allLatencies, 0.5)),
  p95_ms: Math.round(percentile(allLatencies, 0.95)),
  max_ms: Math.round(Math.max(...allLatencies, 0)),
  errors,
}

let sse = null
if (process.env.P5_SKIP_SSE === '1') {
  sse = { skipped: true }
} else {
  try {
  const conversation = await fetch(`${BASE}/api/conversations`, {
    method: 'POST',
    headers: { ...headers, 'Content-Type': 'application/json' },
    body: JSON.stringify({ title: 'P5 SSE 压测会话' }),
  })
  const conversationId = (await conversation.json()).id
  const sseStarted = performance.now()
  let firstTokenMs = null
  let text = ''
  const response = await fetch(`${BASE}/api/chat`, {
    method: 'POST',
    headers: { ...headers, 'Content-Type': 'application/json' },
    body: JSON.stringify({
      conversation_id: conversationId,
      content: '用一句话说明 FastAPI 是什么。',
      use_kb: false,
    }),
    signal: AbortSignal.timeout(180000),
  })
  if (!response.ok) throw new Error(`SSE HTTP ${response.status}`)
  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  while (true) {
    const { value, done } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    let boundary = buffer.indexOf('\n\n')
    while (boundary >= 0) {
      const block = buffer.slice(0, boundary)
      buffer = buffer.slice(boundary + 2)
      boundary = buffer.indexOf('\n\n')
      text += `${block}\n`
      if (block.startsWith('event: token') && firstTokenMs === null) {
        firstTokenMs = performance.now() - sseStarted
      }
    }
  }
  const totalMs = performance.now() - sseStarted
  sse = {
    first_token_ms: firstTokenMs === null ? null : Math.round(firstTokenMs),
    total_ms: Math.round(totalMs),
    has_token: text.includes('event: token'),
    has_done: text.includes('event: done'),
  }
  await fetch(`${BASE}/api/conversations/${conversationId}`, {
    method: 'DELETE',
    headers,
  })
} catch (error) {
  sse = { error: error.message }
}
}

const report = {
  generated_at: new Date().toISOString(),
  base: BASE,
  non_llm: { overall, endpoints: summary },
  sse,
  passed:
    overall.errors.length === 0 &&
    overall.p95_ms < 300 &&
    (sse?.skipped || Boolean(sse?.has_token && sse?.has_done)),
}
fs.mkdirSync(path.dirname(OUT), { recursive: true })
fs.writeFileSync(OUT, `${JSON.stringify(report, null, 2)}\n`)
console.log(JSON.stringify(report, null, 2))
process.exit(report.passed ? 0 : 1)
