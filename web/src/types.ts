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

export interface Page<T> {
  items: T[]
  total: number
  page: number
  page_size: number
}

export type DocumentStatus = 'draft' | 'published'
export type IndexStatus = 'not_indexed' | 'pending' | 'indexed' | 'failed'

export interface DocumentItem {
  id: number
  title: string
  content: string
  category: string
  status: DocumentStatus
  version: number
  index_status: IndexStatus
  indexed_at: string | null
  index_error: string | null
  owner_id: number | null
  created_at: string
  updated_at: string
}

export interface Permission {
  id: number
  code: string
  name: string
  description: string | null
}

export interface RoleBrief {
  id: number
  name: string
}

export interface Role extends RoleBrief {
  description: string | null
  permissions: Permission[]
  created_at: string
}

export interface AdminUser {
  id: number
  username: string
  email: string
  full_name: string | null
  is_active: boolean
  is_superuser: boolean
  roles: RoleBrief[]
  created_at: string
}

export interface ReindexResult {
  total: number
  indexed: number
  removed: number
  failed: number
}
