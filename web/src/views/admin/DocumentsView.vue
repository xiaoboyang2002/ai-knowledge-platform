<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import BaseModal from '../../components/BaseModal.vue'
import { api } from '../../api'
import type { DocumentItem, DocumentStatus, IndexStatus } from '../../types'

const route = useRoute()
const router = useRouter()

const PAGE_SIZE = 10
const KNOWN_CATEGORIES = ['guide', 'api', 'ops', 'security', 'general']

const docs = ref<DocumentItem[]>([])
const total = ref(0)
const page = ref(1)
const loading = ref(false)
const error = ref('')
const notice = ref('')
const search = ref('')
const statusFilter = ref<DocumentStatus | ''>('')
const categoryFilter = ref('')

const editorOpen = ref(false)
const editingId = ref<number | null>(null)
const saving = ref(false)
const formError = ref('')
const form = reactive({ title: '', content: '', category: 'general' })

const reindexingAll = ref(false)
const busyId = ref<number | null>(null)

const pageCount = computed(() => Math.max(1, Math.ceil(total.value / PAGE_SIZE)))
const categories = computed(() => {
  const values = new Set(KNOWN_CATEGORIES)
  for (const doc of docs.value) values.add(doc.category)
  return [...values].sort()
})
const editingDoc = computed(() => docs.value.find((doc) => doc.id === editingId.value) || null)

const indexText: Record<IndexStatus, string> = {
  not_indexed: '未入库',
  pending: '同步中',
  indexed: '已入库',
  failed: '同步失败',
}

let searchTimer: number | undefined
watch([search, statusFilter, categoryFilter], () => {
  window.clearTimeout(searchTimer)
  searchTimer = window.setTimeout(() => {
    page.value = 1
    void load()
  }, 250)
})

onMounted(async () => {
  await load()
  await openFromQuery()
})

async function load() {
  loading.value = true
  error.value = ''
  try {
    const data = await api.listDocuments({
      page: page.value,
      page_size: PAGE_SIZE,
      search: search.value.trim() || undefined,
      status: statusFilter.value || undefined,
      category: categoryFilter.value || undefined,
    })
    docs.value = data.items
    total.value = data.total
    if (data.items.length === 0 && page.value > 1 && data.total > 0) {
      page.value -= 1
      await load()
    }
  } catch (e) {
    error.value = messageOf(e)
  } finally {
    loading.value = false
  }
}

async function openFromQuery() {
  const raw = route.query.document
  const id = Number(Array.isArray(raw) ? raw[0] : raw)
  if (!Number.isInteger(id) || id <= 0) return
  try {
    const doc = await api.getDocument(id)
    startEdit(doc)
  } catch (e) {
    error.value = messageOf(e)
  } finally {
    await router.replace({ name: 'admin-documents' })
  }
}

function startCreate() {
  editingId.value = null
  form.title = ''
  form.content = ''
  form.category = 'general'
  formError.value = ''
  editorOpen.value = true
}

function startEdit(doc: DocumentItem) {
  editingId.value = doc.id
  form.title = doc.title
  form.content = doc.content
  form.category = doc.category
  formError.value = ''
  editorOpen.value = true
}

function closeEditor() {
  if (saving.value) return
  editorOpen.value = false
}

async function saveDocument() {
  const title = form.title.trim()
  const content = form.content.trim()
  const category = form.category.trim() || 'general'
  if (!title || !content) {
    formError.value = '标题和正文不能为空'
    return
  }
  saving.value = true
  formError.value = ''
  try {
    if (editingId.value) {
      const updated = await api.updateDocument(editingId.value, { title, content, category })
      notice.value = `已保存「${updated.title}」，当前版本 v${updated.version}`
    } else {
      const created = await api.createDocument({ title, content, category, status: 'draft' })
      notice.value = `已创建草稿「${created.title}」，下一步可发布`
      page.value = 1
    }
    editorOpen.value = false
    await load()
  } catch (e) {
    formError.value = messageOf(e)
  } finally {
    saving.value = false
  }
}

async function togglePublish(doc: DocumentItem) {
  busyId.value = doc.id
  error.value = ''
  try {
    const updated =
      doc.status === 'published'
        ? await api.unpublishDocument(doc.id)
        : await api.publishDocument(doc.id)
    replaceDoc(updated)
    notice.value =
      updated.status === 'published'
        ? `「${updated.title}」已发布，索引状态：${indexText[updated.index_status]}`
        : `「${updated.title}」已下架，检索中不再返回`
  } catch (e) {
    error.value = messageOf(e)
  } finally {
    busyId.value = null
  }
}

async function reindexOne(doc: DocumentItem) {
  busyId.value = doc.id
  error.value = ''
  try {
    const updated = await api.reindexDocument(doc.id)
    replaceDoc(updated)
    notice.value =
      updated.index_status === 'failed'
        ? `「${updated.title}」重建失败：${updated.index_error || 'RAG 不可用'}`
        : `「${updated.title}」索引已更新`
  } catch (e) {
    error.value = messageOf(e)
  } finally {
    busyId.value = null
  }
}

async function reindexAll() {
  if (!window.confirm('重建全部文档索引？草稿会从检索中移除，已发布文档会重新切片，可能需要几十秒。')) return
  reindexingAll.value = true
  error.value = ''
  try {
    const result = await api.reindexAllDocuments()
    notice.value = `重建完成：共 ${result.total} 篇，成功 ${result.indexed} 篇，移除 ${result.removed} 篇，失败 ${result.failed} 篇`
    await load()
  } catch (e) {
    error.value = messageOf(e)
  } finally {
    reindexingAll.value = false
  }
}

async function removeDocument(doc: DocumentItem) {
  if (!window.confirm(`删除文档「${doc.title}」？已发布的文档会同时从 RAG 索引删除。`)) return
  busyId.value = doc.id
  error.value = ''
  try {
    await api.deleteDocument(doc.id)
    notice.value = `已删除「${doc.title}」`
    if (docs.value.length === 1 && page.value > 1) page.value -= 1
    await load()
  } catch (e) {
    error.value = messageOf(e)
  } finally {
    busyId.value = null
  }
}

function replaceDoc(updated: DocumentItem) {
  const idx = docs.value.findIndex((doc) => doc.id === updated.id)
  if (idx >= 0) docs.value[idx] = updated
}

function goPage(next: number) {
  const target = Math.min(Math.max(1, next), pageCount.value)
  if (target === page.value) return
  page.value = target
  void load()
}

function messageOf(e: unknown): string {
  return e instanceof Error ? e.message : String(e)
}

function formatTime(value: string): string {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleString('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' })
}

function statusText(status: DocumentStatus): string {
  return status === 'published' ? '已发布' : '草稿'
}

function indexTitle(doc: DocumentItem): string {
  const parts = [`版本 v${doc.version}`, indexText[doc.index_status]]
  if (doc.indexed_at) parts.push(`更新于 ${formatTime(doc.indexed_at)}`)
  if (doc.index_error) parts.push(doc.index_error)
  return parts.join(' · ')
}
</script>

<template>
  <div class="ui-page doc-page">
    <header class="ui-page-head">
      <div>
        <p class="ui-eyebrow">知识主数据</p>
        <h2>文档管理</h2>
        <p>草稿只留在后台，发布后才会进入 RAG 检索；正文修改会自动递增版本。</p>
      </div>
      <div class="ui-page-actions">
        <button class="ui-btn" :disabled="reindexingAll" @click="reindexAll">
          {{ reindexingAll ? '重建中…' : '重建全部索引' }}
        </button>
        <button class="ui-btn primary" data-testid="new-document" @click="startCreate">＋ 新建文档</button>
      </div>
    </header>

    <div class="ui-toolbar">
      <input
        v-model="search"
        class="ui-input grow"
        data-testid="document-search"
        type="search"
        placeholder="搜索标题或正文…"
      />
      <select v-model="statusFilter" class="ui-select" data-testid="document-status-filter">
        <option value="">全部状态</option>
        <option value="published">已发布</option>
        <option value="draft">草稿</option>
      </select>
      <select v-model="categoryFilter" class="ui-select">
        <option value="">全部分类</option>
        <option v-for="category in categories" :key="category" :value="category">{{ category }}</option>
      </select>
      <span class="ui-count">共 {{ total }} 篇</span>
    </div>

    <p v-if="error" class="ui-error">{{ error }}</p>
    <p v-if="notice" class="ui-notice">{{ notice }}</p>

    <section class="ui-panel">
      <div class="ui-table-wrap">
        <table class="ui-table">
          <thead>
            <tr>
              <th>文档</th>
              <th>状态</th>
              <th>索引</th>
              <th>更新时间</th>
              <th class="right">操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-if="loading">
              <td colspan="5" class="ui-table-empty">加载中…</td>
            </tr>
            <tr v-else-if="docs.length === 0">
              <td colspan="5" class="ui-table-empty">没有匹配的文档</td>
            </tr>
            <template v-else>
              <tr v-for="doc in docs" :key="doc.id" :data-doc-id="doc.id">
              <td>
                <button class="doc-title" @click="startEdit(doc)">{{ doc.title }}</button>
                <div class="doc-sub">
                  <span class="doc-category">{{ doc.category }}</span>
                  <span class="doc-snippet">{{ doc.content.replace(/\s+/g, ' ').slice(0, 68) }}</span>
                </div>
              </td>
              <td>
                <span class="ui-badge" :class="doc.status === 'published' ? 'green' : 'gray'">
                  {{ statusText(doc.status) }}
                </span>
              </td>
              <td>
                <span
                  class="ui-badge"
                  :class="{
                    green: doc.index_status === 'indexed',
                    red: doc.index_status === 'failed',
                    amber: doc.index_status === 'pending',
                    gray: doc.index_status === 'not_indexed',
                  }"
                  :title="indexTitle(doc)"
                >
                  {{ indexText[doc.index_status] }} · v{{ doc.version }}
                </span>
                <span v-if="doc.index_status === 'failed'" class="doc-index-error" :title="doc.index_error || ''">
                  {{ doc.index_error || 'RAG 不可用' }}
                </span>
              </td>
              <td class="doc-time">{{ formatTime(doc.updated_at) }}</td>
              <td class="right">
                <div class="doc-actions">
                  <button class="ui-link" :disabled="busyId === doc.id" @click="startEdit(doc)">编辑</button>
                  <button
                    class="ui-link"
                    :disabled="busyId === doc.id"
                    :data-action="doc.status === 'published' ? 'unpublish' : 'publish'"
                    @click="togglePublish(doc)"
                  >
                    {{ doc.status === 'published' ? '下架' : '发布' }}
                  </button>
                  <button
                    class="ui-link"
                    :disabled="busyId === doc.id"
                    data-action="reindex"
                    @click="reindexOne(doc)"
                  >
                    重建索引
                  </button>
                  <button
                    class="ui-link danger"
                    :disabled="busyId === doc.id"
                    data-testid="delete-document"
                    @click="removeDocument(doc)"
                  >
                    删除
                  </button>
                </div>
              </td>
            </tr>
            </template>
          </tbody>
        </table>
      </div>

      <footer class="ui-pagination">
        <span>第 {{ page }} / {{ pageCount }} 页</span>
        <div>
          <button class="ui-btn small" :disabled="page <= 1 || loading" @click="goPage(page - 1)">上一页</button>
          <button class="ui-btn small" :disabled="page >= pageCount || loading" @click="goPage(page + 1)">下一页</button>
        </div>
      </footer>
    </section>

    <BaseModal
      :open="editorOpen"
      :title="editingId ? '编辑文档' : '新建文档'"
      :subtitle="editingId ? '保存已发布文档会递增版本并重新同步索引' : '先保存为草稿，再在列表中发布'"
      width="720px"
      @close="closeEditor"
    >
      <div class="ui-form-grid">
        <label class="ui-form-field full">
          <span>标题</span>
          <input v-model="form.title" class="ui-input" data-testid="document-title" maxlength="200" placeholder="文档标题" />
        </label>
        <label class="ui-form-field">
          <span>分类</span>
          <input
            v-model="form.category"
            class="ui-input"
            data-testid="document-category"
            list="doc-categories"
            maxlength="50"
            placeholder="guide / api / ops"
          />
          <datalist id="doc-categories">
            <option v-for="category in categories" :key="category" :value="category" />
          </datalist>
        </label>
        <div v-if="editingDoc" class="ui-form-field">
          <span>当前状态</span>
          <div class="doc-current">
            <span class="ui-badge" :class="editingDoc.status === 'published' ? 'green' : 'gray'">
              {{ statusText(editingDoc.status) }}
            </span>
            <span class="ui-badge" :class="editingDoc.index_status === 'indexed' ? 'green' : 'gray'">
              {{ indexText[editingDoc.index_status] }} · v{{ editingDoc.version }}
            </span>
          </div>
        </div>
        <label class="ui-form-field full">
          <span>正文</span>
          <textarea
            v-model="form.content"
            class="ui-textarea"
            data-testid="document-content"
            rows="14"
            placeholder="写入用于检索和回答的正文内容…"
          />
        </label>
      </div>
      <p v-if="editingDoc?.index_error" class="ui-error compact">上次索引失败：{{ editingDoc.index_error }}</p>
      <p v-if="formError" class="ui-error compact">{{ formError }}</p>

      <template #footer>
        <button class="ui-btn" :disabled="saving" @click="closeEditor">取消</button>
        <button class="ui-btn primary" data-testid="save-document" :disabled="saving" @click="saveDocument">
          {{ saving ? '保存中…' : '保存' }}
        </button>
      </template>
    </BaseModal>
  </div>
</template>

<style scoped>
.doc-title {
  max-width: 100%;
  overflow: hidden;
  border: none;
  background: transparent;
  color: var(--text);
  font-size: 13.5px;
  font-weight: 600;
  text-align: left;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.doc-title:hover {
  color: var(--accent);
}

.doc-sub {
  display: flex;
  align-items: center;
  gap: 7px;
  margin-top: 4px;
  max-width: 520px;
}

.doc-category {
  flex: 0 0 auto;
  padding: 1px 6px;
  border: 1px solid var(--border);
  border-radius: 5px;
  color: var(--muted);
  font-size: 10px;
}

.doc-snippet {
  overflow: hidden;
  color: var(--muted);
  font-size: 11px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.doc-index-error {
  display: block;
  max-width: 190px;
  overflow: hidden;
  margin-top: 4px;
  color: #ff9aa5;
  font-size: 10px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.doc-time {
  color: var(--muted);
  font-size: 11.5px;
  white-space: nowrap;
}

.doc-actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 8px;
}

.doc-current {
  min-height: 34px;
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
}

@media (max-width: 760px) {
  .doc-sub {
    max-width: 210px;
  }

  .doc-snippet {
    display: none;
  }

  .doc-actions {
    justify-content: flex-start;
  }
}
</style>
