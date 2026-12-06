import type { ChatPayload, Conversation, Message, Meta } from './types'
import { getToken, handleUnauthorized, type AuthUser } from './auth-session'

export interface LoginResponse {
  access_token: string
  token_type: string
  expires_in: number
  user: AuthUser
  permissions: string[]
}

function authHeaders(extra?: HeadersInit): Headers {
  const headers = new Headers(extra)
  const token = getToken()
  if (token) headers.set('Authorization', `Bearer ${token}`)
  return headers
}

async function errorText(resp: Response): Promise<string> {
  const text = await resp.text().catch(() => '')
  try {
    const data = JSON.parse(text) as { detail?: string }
    return data.detail || text.slice(0, 200)
  } catch {
    return text.slice(0, 200)
  }
}

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const headers = authHeaders(init?.headers)
  if (!headers.has('Content-Type')) headers.set('Content-Type', 'application/json')
  const resp = await fetch(url, {
    ...init,
    headers,
  })
  if (resp.status === 401) {
    handleUnauthorized()
    throw new Error('登录已过期，请重新登录')
  }
  if (!resp.ok) {
    throw new Error(`${resp.status} ${await errorText(resp)}`)
  }
  if (resp.status === 204) return undefined as T
  return resp.json() as Promise<T>
}

export async function loginRequest(username: string, password: string): Promise<LoginResponse> {
  const body = new URLSearchParams({ username, password })
  const resp = await fetch('/api/auth/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body,
  })
  if (!resp.ok) {
    throw new Error((await errorText(resp)) || '用户名或密码错误')
  }
  return resp.json() as Promise<LoginResponse>
}

export const api = {
  meta: () => request<Meta>('/api/meta'),
  listConversations: () => request<Conversation[]>('/api/conversations'),
  createConversation: (body: { title?: string; use_kb?: boolean }) =>
    request<Conversation>('/api/conversations', { method: 'POST', body: JSON.stringify(body) }),
  renameConversation: (id: string, title: string) =>
    request<Conversation>(`/api/conversations/${id}`, { method: 'PATCH', body: JSON.stringify({ title }) }),
  deleteConversation: (id: string) =>
    request<void>(`/api/conversations/${id}`, { method: 'DELETE' }),
  listMessages: (id: string) => request<Message[]>(`/api/conversations/${id}/messages`),
}

export type StreamHandlers = {
  meta?: (p: { conversation_id: string; message_id: string; model: string; mode: string; title: string }) => void
  token?: (p: { t: string }) => void
  sources?: (p: { sources: import('./types').Source[] }) => void
  done?: (p: { message_id: string; latency_ms: number; first_token_ms: number | null; chars: number; stopped: boolean }) => void
  error?: (p: { message: string }) => void
}

/** 读取 /api/chat 的 SSE 流。支持 AbortSignal：中断时后端会把已生成内容落库。 */
export async function streamChat(
  payload: ChatPayload,
  handlers: StreamHandlers,
  signal?: AbortSignal,
): Promise<void> {
  const resp = await fetch('/api/chat', {
    method: 'POST',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify(payload),
    signal,
  })
  if (resp.status === 401) {
    handleUnauthorized()
    throw new Error('登录已过期，请重新登录')
  }
  if (!resp.ok || !resp.body) {
    throw new Error(`请求失败：${resp.status}`)
  }

  const reader = resp.body.getReader()
  const decoder = new TextDecoder('utf-8')
  let buffer = ''

  const dispatch = (chunk: string) => {
    let event = ''
    const dataLines: string[] = []
    for (const line of chunk.split('\n')) {
      if (line.startsWith('event:')) event = line.slice(6).trim()
      else if (line.startsWith('data:')) dataLines.push(line.slice(5).trim())
    }
    if (!event || dataLines.length === 0) return
    try {
      const data = JSON.parse(dataLines.join('\n'))
      const handler = handlers[event as keyof StreamHandlers] as ((p: unknown) => void) | undefined
      handler?.(data)
    } catch {
      /* 忽略心跳等非 JSON 片段 */
    }
  }

  while (true) {
    const { value, done } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    let idx = buffer.indexOf('\n\n')
    while (idx >= 0) {
      dispatch(buffer.slice(0, idx))
      buffer = buffer.slice(idx + 2)
      idx = buffer.indexOf('\n\n')
    }
  }
  if (buffer.trim()) dispatch(buffer)
}
