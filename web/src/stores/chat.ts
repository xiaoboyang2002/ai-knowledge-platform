import { computed, ref, watch } from 'vue'
import { defineStore } from 'pinia'
import { api, streamChat } from '../api'
import type { ChatPayload, Conversation, Message } from '../types'

export interface ChatSettings {
  model: string
  temperature: number
  maxTokens: number
}

const DEFAULT_SETTINGS: ChatSettings = { model: '', temperature: 0.7, maxTokens: 1024 }
const SETTINGS_KEY = 'ai-chat-settings'

function loadSettings(): ChatSettings {
  try {
    const raw = localStorage.getItem(SETTINGS_KEY)
    if (raw) return { ...DEFAULT_SETTINGS, ...JSON.parse(raw) }
  } catch {
    /* 忽略损坏的本地配置 */
  }
  return { ...DEFAULT_SETTINGS }
}

export const useChatStore = defineStore('chat', () => {
  const conversations = ref<Conversation[]>([])
  const messages = ref<Message[]>([])
  const activeId = ref<string | null>(null)
  const streaming = ref(false)
  const useKb = ref(false)
  const error = ref<string | null>(null)

  const settings = ref<ChatSettings>(loadSettings())
  const models = ref<string[]>([])

  watch(settings, (value) => localStorage.setItem(SETTINGS_KEY, JSON.stringify(value)), { deep: true })

  let controller: AbortController | null = null

  const active = computed(() => conversations.value.find((c) => c.id === activeId.value) ?? null)

  async function loadMeta() {
    try {
      const meta = await api.meta()
      models.value = meta.models
      if (!settings.value.model) settings.value.model = meta.model
    } catch {
      /* Ollama 未启动时也要能打开页面 */
    }
  }

  function payloadBase(): ChatPayload {
    return {
      model: settings.value.model || null,
      temperature: settings.value.temperature,
      max_tokens: settings.value.maxTokens,
    }
  }

  async function refreshConversations() {
    conversations.value = await api.listConversations()
  }

  async function openConversation(id: string) {
    if (streaming.value) return
    activeId.value = id
    const conv = conversations.value.find((c) => c.id === id)
    if (conv) useKb.value = conv.use_kb
    messages.value = await api.listMessages(id)
  }

  async function newConversation() {
    if (streaming.value) return
    const conv = await api.createConversation({ title: '新会话', use_kb: useKb.value })
    conversations.value.unshift(conv)
    activeId.value = conv.id
    messages.value = []
  }

  async function renameConversation(id: string, title: string) {
    const clean = title.trim()
    if (!clean) return
    const updated = await api.renameConversation(id, clean)
    const i = conversations.value.findIndex((c) => c.id === id)
    if (i >= 0) conversations.value[i] = updated
  }

  async function removeConversation(id: string) {
    if (streaming.value) return
    await api.deleteConversation(id)
    conversations.value = conversations.value.filter((c) => c.id !== id)
    if (activeId.value === id) {
      activeId.value = null
      messages.value = []
    }
  }

  function updateLocalTitle(cid: string, title: string) {
    const conv = conversations.value.find((c) => c.id === cid)
    if (conv && conv.title === '新会话') conv.title = title
  }

  async function send(text: string) {
    const content = text.trim()
    if (!content || streaming.value) return
    error.value = null
    if (!activeId.value) await newConversation()
    const cid = activeId.value!

    messages.value.push({
      id: `local-u-${Date.now()}`,
      role: 'user',
      content,
      created_at: new Date().toISOString(),
    })
    const idx = messages.value.push({
      id: `local-a-${Date.now()}`,
      role: 'assistant',
      content: '',
      created_at: new Date().toISOString(),
    }) - 1
    const assistant = messages.value[idx]

    await runStream(cid, { ...payloadBase(), conversation_id: cid, content, use_kb: useKb.value }, assistant)
  }

  async function editAndResend(messageId: string, content: string) {
    if (!activeId.value || streaming.value) return
    const text = content.trim()
    if (!text) return
    const cid = activeId.value
    const idx = messages.value.findIndex((m) => m.id === messageId)
    if (idx < 0) return

    // 本地先截断到被编辑的消息之前，再插入新问题与占位回答
    messages.value = messages.value.slice(0, idx)
    messages.value.push({
      id: `local-u-${Date.now()}`,
      role: 'user',
      content: text,
      created_at: new Date().toISOString(),
    })
    const pIdx = messages.value.push({
      id: `local-a-${Date.now()}`,
      role: 'assistant',
      content: '',
      created_at: new Date().toISOString(),
    }) - 1

    await runStream(cid, {
      ...payloadBase(),
      conversation_id: cid,
      edit_message_id: messageId,
      content: text,
      use_kb: useKb.value,
    }, messages.value[pIdx])
  }

  async function regenerate() {
    if (!activeId.value || streaming.value) return
    const cid = activeId.value
    const lastAssistant = [...messages.value].reverse().find((m) => m.role === 'assistant')
    if (!lastAssistant) return
    // 本地先移除旧回答，插入新的占位
    messages.value = messages.value.filter((m) => m !== lastAssistant)
    const idx = messages.value.push({
      id: `local-a-${Date.now()}`,
      role: 'assistant',
      content: '',
      created_at: new Date().toISOString(),
    }) - 1
    await runStream(cid, { ...payloadBase(), conversation_id: cid, regenerate: true, use_kb: useKb.value }, messages.value[idx])
  }

  async function runStream(cid: string, payload: ChatPayload, assistant: Message) {
    streaming.value = true
    error.value = null
    controller = new AbortController()
    try {
      await streamChat(payload, {
        meta: (m) => {
          assistant.id = m.message_id
          if (m.title) updateLocalTitle(cid, m.title)
        },
        token: (p) => {
          assistant.content += p.t
        },
        sources: (p) => {
          assistant.sources = p.sources
        },
        done: (p) => {
          assistant.latency_ms = p.latency_ms
          assistant.first_token_ms = p.first_token_ms
          assistant.stopped = p.stopped
        },
        error: (p) => {
          error.value = p.message
          assistant.content += `\n\n> ⚠️ ${p.message}`
        },
      }, controller.signal)
    } catch (e) {
      if ((e as Error).name !== 'AbortError') {
        error.value = String(e)
        assistant.content += `\n\n> ⚠️ ${String(e)}`
      }
    } finally {
      streaming.value = false
      controller = null
      if (activeId.value === cid) {
        await new Promise((r) => setTimeout(r, 350))     // 等后端把中断内容落库
        messages.value = await api.listMessages(cid).catch(() => messages.value)
      }
      await refreshConversations().catch(() => {})
    }
  }

  function stop() {
    controller?.abort()
  }

  return {
    conversations, messages, activeId, streaming, useKb, error, active, settings, models,
    loadMeta, refreshConversations, openConversation, newConversation, renameConversation,
    removeConversation, send, regenerate, editAndResend, stop,
  }
})
