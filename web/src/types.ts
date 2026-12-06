export interface Source {
  idx?: number
  source: string
  title?: string
  score?: number
  snippet?: string
  document_id?: number | null
  version?: number | null
  category?: string | null
}

export interface Message {
  id: string
  role: 'user' | 'assistant'
  content: string
  sources?: Source[] | null
  model?: string | null
  latency_ms?: number | null
  first_token_ms?: number | null
  stopped?: boolean
  created_at: string
}

export interface Conversation {
  id: string
  title: string
  model: string
  use_kb: boolean
  created_at: string
  updated_at: string
  message_count: number
}

export interface ChatPayload {
  conversation_id?: string | null
  content?: string
  model?: string | null
  temperature?: number | null
  max_tokens?: number | null
  use_kb?: boolean | null
  regenerate?: boolean
  edit_message_id?: string | null
}

export interface Meta {
  model: string
  models: string[]
  kb_base_url: string
}
