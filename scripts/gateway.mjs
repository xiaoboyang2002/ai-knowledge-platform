/**
 * 本地无 Docker 时的单入口网关：静态站点 + /api 反向代理，等价于 infra/nginx.conf。
 *
 *   npm run build --prefix web
 *   node scripts/gateway.mjs
 *
 * 环境变量：
 *   GATEWAY_PORT=8080
 *   ADMIN_BASE_URL=http://127.0.0.1:8200
 *   CHAT_BASE_URL=http://127.0.0.1:8100
 *   WEB_DIST=web/dist
 */
import { createReadStream, existsSync, statSync } from 'node:fs'
import { createServer } from 'node:http'
import { extname, join, resolve, sep } from 'node:path'
import { Readable } from 'node:stream'
import { fileURLToPath } from 'node:url'

const root = resolve(fileURLToPath(new URL('..', import.meta.url)))
const dist = resolve(root, process.env.WEB_DIST || 'web/dist')
const port = Number(process.env.GATEWAY_PORT || 8080)
const admin = process.env.ADMIN_BASE_URL || 'http://127.0.0.1:8200'
const chat = process.env.CHAT_BASE_URL || 'http://127.0.0.1:8100'

const ADMIN_PREFIXES = ['/api/auth', '/api/users', '/api/roles', '/api/permissions', '/api/documents']
const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.webp': 'image/webp',
  '.ico': 'image/x-icon',
  '.woff2': 'font/woff2',
}

function upstreamFor(pathname) {
  return ADMIN_PREFIXES.some((prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`))
    ? admin
    : chat
}

async function readBody(req) {
  if (req.method === 'GET' || req.method === 'HEAD') return undefined
  const chunks = []
  for await (const chunk of req) chunks.push(chunk)
  return Buffer.concat(chunks)
}

async function proxy(req, res) {
  const body = await readBody(req)
  const target = `${upstreamFor(req.url.split('?')[0])}${req.url}`
  const headers = { ...req.headers }
  delete headers.host
  delete headers.connection
  if (body) headers['content-length'] = String(body.length)

  try {
    const upstream = await fetch(target, {
      method: req.method,
      headers,
      body,
      redirect: 'manual',
      signal: AbortSignal.timeout(3_600_000),
      ...(body ? { duplex: 'half' } : {}),
    })
    const responseHeaders = Object.fromEntries(upstream.headers)
    res.writeHead(upstream.status, responseHeaders)
    if (!upstream.body) {
      res.end()
      return
    }
    // 直接流转，SSE 的 token 不会被缓存或攒批。
    const bodyStream = Readable.fromWeb(upstream.body)
    bodyStream.on('error', (error) => {
      console.error('[gateway] upstream stream failed:', target, error.message)
      res.destroy()
    })
    res.on('close', () => bodyStream.destroy())
    bodyStream.pipe(res)
  } catch (error) {
    console.error('[gateway] proxy failed:', target, error.message)
    if (res.headersSent) {
      res.destroy()
      return
    }
    res.writeHead(502, { 'content-type': 'text/plain; charset=utf-8' })
    res.end('upstream unavailable')
  }
}

function serveStatic(req, res) {
  if (req.method !== 'GET' && req.method !== 'HEAD') {
    res.writeHead(405, { allow: 'GET, HEAD' })
    res.end('method not allowed')
    return
  }
  const pathname = decodeURIComponent(new URL(req.url, 'http://gateway').pathname)
  let file = resolve(dist, `.${pathname === '/' ? '/index.html' : pathname}`)
  if (!(file === dist || file.startsWith(`${dist}${sep}`))) {
    res.writeHead(403)
    res.end('forbidden')
    return
  }
  if (!existsSync(file) || !statSync(file).isFile()) {
    // SPA history 回退；带扩展名的资源缺失返回 404，避免把 HTML 当 JS。
    if (extname(pathname)) {
      res.writeHead(404)
      res.end('not found')
      return
    }
    file = join(dist, 'index.html')
  }
  if (!existsSync(file)) {
    res.writeHead(503, { 'content-type': 'text/plain; charset=utf-8' })
    res.end('web/dist 不存在，请先运行 npm run build --prefix web')
    return
  }
  const ext = extname(file)
  res.writeHead(200, {
    'content-type': MIME[ext] || 'application/octet-stream',
    'cache-control': ext === '.html' ? 'no-store' : 'public, max-age=3600',
  })
  if (req.method === 'HEAD') {
    res.end()
    return
  }
  createReadStream(file).pipe(res)
}

const server = createServer((req, res) => {
  if (req.url === '/healthz') {
    res.writeHead(200, { 'content-type': 'text/plain; charset=utf-8' })
    res.end('ok\n')
    return
  }
  if (req.url?.startsWith('/api/')) {
    void proxy(req, res)
    return
  }
  serveStatic(req, res)
})

server.listen(port, '127.0.0.1', () => {
  console.log(`[gateway] http://127.0.0.1:${port}`)
  console.log(`[gateway] dist=${dist}`)
})
