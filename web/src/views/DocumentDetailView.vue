<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { api } from '../api'
import { useAuthStore } from '../stores/auth'
import type { DocumentItem } from '../types'

const route = useRoute()
const auth = useAuthStore()
const doc = ref<DocumentItem | null>(null)
const loading = ref(true)
const error = ref('')

const canManage = computed(() => auth.hasPermission('document:write'))
const indexText: Record<string, string> = {
  not_indexed: '未入库',
  pending: '同步中',
  indexed: '已入库',
  failed: '同步失败',
}

watch(
  () => route.params.id,
  () => void load(),
  { immediate: true },
)

async function load() {
  const id = Number(route.params.id)
  loading.value = true
  error.value = ''
  doc.value = null
  if (!Number.isInteger(id) || id <= 0) {
    error.value = '文档编号无效'
    loading.value = false
    return
  }
  try {
    doc.value = await api.getDocument(id)
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    loading.value = false
  }
}

function formatTime(value: string | null): string {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleString('zh-CN')
}
</script>

<template>
  <div class="detail-page">
    <header class="detail-top">
      <RouterLink class="detail-brand" to="/chat">
        <span>◈</span>
        <b>知识库平台</b>
      </RouterLink>
      <div class="detail-top-actions">
        <RouterLink v-if="canManage && doc" class="detail-btn" :to="{ path: '/admin/documents', query: { document: String(doc.id) } }">
          在后台编辑
        </RouterLink>
        <RouterLink class="detail-btn primary" to="/chat">返回聊天</RouterLink>
      </div>
    </header>

    <main class="detail-body">
      <div v-if="loading" class="detail-state">加载文档…</div>
      <div v-else-if="error" class="detail-state error">
        <h1>无法打开文档</h1>
        <p>{{ error }}</p>
        <RouterLink class="detail-btn primary" to="/chat">返回聊天</RouterLink>
      </div>
      <article v-else-if="doc" class="detail-card">
        <header class="detail-head">
          <div class="detail-meta-line">
            <span class="ui-badge" :class="doc.status === 'published' ? 'green' : 'gray'">
              {{ doc.status === 'published' ? '已发布' : '草稿' }}
            </span>
            <span class="detail-category">{{ doc.category }}</span>
            <span class="detail-id">#{{ doc.id }}</span>
            <span class="detail-version">v{{ doc.version }}</span>
          </div>
          <h1 data-testid="detail-title">{{ doc.title }}</h1>
          <div class="detail-sub">
            <span>更新于 {{ formatTime(doc.updated_at) }}</span>
            <span v-if="canManage">索引：{{ indexText[doc.index_status] || doc.index_status }}</span>
          </div>
        </header>

        <div v-if="doc.status === 'draft' && !canManage" class="detail-warning">
          该文档尚未发布，正文仅对有文档管理权限的账号开放。
        </div>

        <div v-else class="detail-content">{{ doc.content }}</div>
      </article>
    </main>
  </div>
</template>

<style scoped>
.detail-page {
  min-height: 100%;
  background:
    radial-gradient(900px 500px at 20% 0%, rgba(109, 140, 255, 0.12), transparent 62%),
    var(--bg);
}

.detail-top {
  height: 64px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 24px;
  border-bottom: 1px solid var(--border);
  background: rgba(14, 16, 21, 0.8);
  backdrop-filter: blur(7px);
}

.detail-brand {
  display: flex;
  align-items: center;
  gap: 8px;
  color: var(--text);
  text-decoration: none;
}

.detail-brand span {
  color: var(--accent);
  font-size: 19px;
}

.detail-brand b {
  font-size: 14px;
}

.detail-top-actions {
  display: flex;
  gap: 9px;
}

.detail-btn {
  display: inline-block;
  padding: 7px 11px;
  border: 1px solid var(--border);
  border-radius: 8px;
  color: var(--muted);
  font-size: 12px;
  text-decoration: none;
}

.detail-btn:hover {
  border-color: var(--accent);
  color: var(--text);
}

.detail-btn.primary {
  border-color: var(--accent);
  background: var(--accent);
  color: #fff;
}

.detail-body {
  width: min(900px, calc(100% - 32px));
  margin: 0 auto;
  padding: 34px 0 60px;
}

.detail-card {
  padding: 30px 34px 38px;
  border: 1px solid var(--border);
  border-radius: 18px;
  background: var(--panel);
  box-shadow: 0 24px 70px rgba(0, 0, 0, 0.28);
}

.detail-head {
  padding-bottom: 22px;
  border-bottom: 1px solid var(--border);
}

.detail-meta-line {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 7px;
}

.detail-category,
.detail-id,
.detail-version {
  color: var(--muted);
  font-size: 11px;
}

.detail-category {
  padding: 2px 7px;
  border: 1px solid var(--border);
  border-radius: 5px;
}

.detail-head h1 {
  margin: 13px 0 9px;
  font-size: 27px;
  line-height: 1.35;
}

.detail-sub {
  display: flex;
  gap: 16px;
  color: var(--muted);
  font-size: 11.5px;
}

.detail-content {
  padding-top: 24px;
  color: #dce2ef;
  font-size: 14.5px;
  line-height: 1.85;
  white-space: pre-wrap;
  word-break: break-word;
}

.detail-warning {
  margin-top: 18px;
  padding: 10px 12px;
  border: 1px solid rgba(240, 179, 92, 0.3);
  border-radius: 9px;
  background: rgba(240, 179, 92, 0.08);
  color: #f0b35c;
  font-size: 12px;
}

.detail-state {
  padding: 80px 20px;
  text-align: center;
  color: var(--muted);
}

.detail-state.error h1 {
  margin: 0 0 8px;
  color: var(--text);
  font-size: 22px;
}

.detail-state.error p {
  margin: 0 0 20px;
}

@media (max-width: 640px) {
  .detail-top {
    padding: 0 14px;
  }

  .detail-body {
    width: calc(100% - 20px);
    padding-top: 18px;
  }

  .detail-card {
    padding: 22px 18px 28px;
    border-radius: 14px;
  }

  .detail-head h1 {
    font-size: 22px;
  }
}
</style>
