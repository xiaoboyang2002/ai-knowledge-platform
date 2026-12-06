<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { storeToRefs } from 'pinia'
import { RouterLink, useRouter } from 'vue-router'
import ConversationList from '../components/ConversationList.vue'
import MessageItem from '../components/MessageItem.vue'
import { useChatStore } from '../stores/chat'
import { useAuthStore } from '../stores/auth'

const store = useChatStore()
const auth = useAuthStore()
const router = useRouter()
const { conversations, messages, activeId, streaming, useKb, settings, models } = storeToRefs(store)

const draft = ref('')
const scroller = ref<HTMLElement | null>(null)
const sidebarOpen = ref(false)
const showSettings = ref(false)
const userMenuOpen = ref(false)
const booting = ref(true)

const modelLabel = computed(() => settings.value.model || 'qwen3.5:9b')
const canUseKb = computed(() => auth.hasPermission('document:read'))
const canAdmin = computed(() => auth.canEnterAdmin)
const roleLabel = computed(() => auth.roleNames.join(' / ') || '未分配角色')
const initial = computed(() => (auth.user?.username || '?').slice(0, 1).toUpperCase())

onMounted(async () => {
  try {
    await auth.refresh().catch(() => undefined)
    await store.loadMeta()
    await store.refreshConversations()
    if (conversations.value.length > 0) await store.openConversation(conversations.value[0].id)
  } finally {
    booting.value = false
  }
})

function scrollToBottom() {
  nextTick(() => {
    const el = scroller.value
    if (el) el.scrollTop = el.scrollHeight
  })
}

watch(() => messages.value.length, scrollToBottom)
watch(() => messages.value[messages.value.length - 1]?.content, scrollToBottom)

async function submit() {
  const text = draft.value
  if (!text.trim() || streaming.value) return
  draft.value = ''
  await store.send(text)
}

function onKeydown(e: KeyboardEvent) {
  if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
    e.preventDefault()
    void submit()
  }
}

function onEdit(id: string, content: string) {
  void store.editAndResend(id, content)
}

function logout() {
  userMenuOpen.value = false
  auth.logout()
  void router.push('/login')
}

const examples = [
  '用三句话解释 RAG 的原理',
  '写一个最小可运行的 FastAPI 示例',
  'left join 和 inner join 的区别是什么？',
]

function useExample(text: string) {
  draft.value = text
  void submit()
}
</script>

<template>
  <div v-if="booting" class="chat-boot">
    <span class="chat-boot-logo">◈</span>
    <p>正在加载会话…</p>
  </div>
  <div v-else class="app">
    <ConversationList
      :conversations="conversations"
      :active-id="activeId"
      :open="sidebarOpen"
      @select="store.openConversation"
      @create="store.newConversation"
      @remove="store.removeConversation"
      @rename="store.renameConversation"
      @close="sidebarOpen = false"
    />
    <div v-if="sidebarOpen" class="sidebar-mask" @click="sidebarOpen = false" />

    <main class="main">
      <header class="topbar">
        <button class="menu-btn" title="会话列表" @click="sidebarOpen = true">☰</button>
        <div class="title">{{ store.active?.title || '新会话' }}</div>
        <div class="top-actions">
          <button class="ghost" title="模型参数" @click="showSettings = !showSettings">⚙ 参数</button>
          <label class="switch" :class="{ on: useKb, disabled: !canUseKb }" :title="canUseKb ? '' : '当前账号没有 document:read 权限'">
            <input v-model="useKb" type="checkbox" :disabled="!canUseKb" />
            <span class="track"><span class="knob" /></span>
            <span class="switch-label">知识库</span>
          </label>
          <button
            v-if="store.active"
            class="ghost regen"
            :disabled="streaming"
            @click="store.regenerate"
          >
            重新生成
          </button>
          <div class="user-menu-wrap">
            <div v-if="userMenuOpen" class="user-menu-backdrop" @click="userMenuOpen = false" />
            <button
              class="user-trigger"
              data-testid="user-menu"
              :aria-expanded="userMenuOpen"
              @click="userMenuOpen = !userMenuOpen"
            >
              <span class="user-avatar">{{ initial }}</span>
              <span class="user-text">
                <b class="user-name">{{ auth.user?.username }}</b>
                <small class="user-role">{{ roleLabel }}</small>
              </span>
              <span class="user-caret">⌄</span>
            </button>

            <div v-if="userMenuOpen" class="user-pop">
              <div class="user-pop-head">
                <span class="user-avatar">{{ initial }}</span>
                <span>
                  <b>{{ auth.user?.full_name || auth.user?.username }}</b>
                  <small>{{ roleLabel }}</small>
                </span>
              </div>
              <RouterLink
                v-if="canAdmin"
                class="user-pop-item"
                data-testid="admin-entry"
                to="/admin"
                @click="userMenuOpen = false"
              >
                <span>▤</span> 管理后台
              </RouterLink>
              <button class="user-pop-item logout" @click="logout">
                <span>↩</span> 退出登录
              </button>
            </div>
          </div>
        </div>

        <div v-if="showSettings" class="settings-wrap">
          <div class="panel-backdrop" @click="showSettings = false" />
          <div class="settings-panel">
            <div class="settings-head">
              <span>模型参数</span>
              <button class="icon" @click="showSettings = false">✕</button>
            </div>

            <label class="field">
              <span>模型</span>
              <select v-model="settings.model">
                <option v-if="models.length === 0" value="">（Ollama 未连接）</option>
                <option v-for="m in models" :key="m" :value="m">{{ m }}</option>
              </select>
            </label>

            <label class="field">
              <span>温度 <b>{{ settings.temperature.toFixed(1) }}</b></span>
              <input v-model.number="settings.temperature" type="range" min="0" max="1.5" step="0.1" />
            </label>

            <label class="field">
              <span>最大输出 token <b>{{ settings.maxTokens }}</b></span>
              <input v-model.number="settings.maxTokens" type="range" min="256" max="2048" step="128" />
            </label>

            <p class="settings-hint">
              参数随每条消息发送并保存在本地；知识库模式下生成参数由 RAG 服务决定。
            </p>
          </div>
        </div>
      </header>

      <section ref="scroller" class="messages">
        <div v-if="messages.length === 0" class="welcome">
          <h1>今天想聊点什么？</h1>
          <p>本地模型 · 流式输出 · 可切知识库模式</p>
          <div class="examples">
            <button v-for="ex in examples" :key="ex" class="example" @click="useExample(ex)">
              {{ ex }}
            </button>
          </div>
        </div>

        <MessageItem
          v-for="m in messages"
          :key="m.id"
          :message="m"
          :disabled="streaming"
          @edit="onEdit"
        />
      </section>

      <footer class="composer">
        <div class="composer-box">
          <textarea
            v-model="draft"
            rows="1"
            placeholder="输入问题，Enter 发送 / Shift+Enter 换行"
            @keydown="onKeydown"
          />
          <button v-if="streaming" class="send stop" @click="store.stop">停止</button>
          <button v-else class="send" :disabled="!draft.trim()" @click="submit">发送</button>
        </div>
        <div class="hint">
          模型 {{ modelLabel }} · 温度 {{ settings.temperature.toFixed(1) }} · 消息自动保存，刷新不丢
        </div>
      </footer>
    </main>
  </div>
</template>

<style scoped>
.chat-boot {
  height: 100%;
  display: grid;
  place-content: center;
  justify-items: center;
  gap: 10px;
  color: var(--muted);
  font-size: 12px;
}

.chat-boot-logo {
  color: var(--accent);
  font-size: 28px;
}

.chat-boot p {
  margin: 0;
}

.user-menu-wrap {
  position: relative;
  display: flex;
  align-items: center;
  margin-left: 2px;
}

.user-trigger {
  position: relative;
  z-index: 32;
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 4px 6px 4px 4px;
  border: 1px solid transparent;
  border-radius: 10px;
  background: transparent;
  text-align: left;
}

.user-trigger:hover,
.user-trigger[aria-expanded='true'] {
  border-color: var(--border);
  background: var(--panel-2);
}

.user-avatar {
  width: 29px;
  height: 29px;
  flex: 0 0 29px;
  display: grid;
  place-items: center;
  border-radius: 9px;
  background: #26324f;
  color: #b9c8ff;
  font-size: 11px;
  font-weight: 700;
}

.user-text {
  max-width: 120px;
  display: grid;
  gap: 1px;
}

.user-text .user-name {
  overflow: hidden;
  max-width: 110px;
  color: var(--text);
  font-size: 12px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.user-text .user-role {
  overflow: hidden;
  max-width: 110px;
  color: var(--muted);
  font-size: 9.5px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.user-caret {
  margin-left: 2px;
  color: var(--muted);
  font-size: 11px;
}

.user-menu-backdrop {
  position: fixed;
  inset: 0;
  z-index: 29;
}

.user-pop {
  position: absolute;
  top: calc(100% + 9px);
  right: 0;
  z-index: 33;
  width: 222px;
  padding: 7px;
  border: 1px solid var(--border);
  border-radius: 12px;
  background: var(--panel);
  box-shadow: 0 18px 48px rgba(0, 0, 0, 0.5);
}

.user-pop-head {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 8px 8px 11px;
  border-bottom: 1px solid var(--border);
}

.user-pop-head b,
.user-pop-head small {
  display: block;
}

.user-pop-head b {
  max-width: 150px;
  overflow: hidden;
  font-size: 12px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.user-pop-head small {
  margin-top: 2px;
  color: var(--muted);
  font-size: 10px;
}

.user-pop-item {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 4px;
  padding: 8px 9px;
  border: none;
  border-radius: 8px;
  background: transparent;
  color: var(--muted);
  font-size: 12px;
  text-align: left;
  text-decoration: none;
}

.user-pop-item:hover {
  background: var(--panel-2);
  color: var(--text);
}

.user-pop-item.logout:hover {
  color: var(--danger);
}

.user-pop-item span {
  width: 16px;
  text-align: center;
  color: var(--accent);
}

@media (max-width: 760px) {
  .user-text {
    display: none;
  }

  .user-caret {
    display: none;
  }

  .user-trigger {
    padding: 2px;
  }
}
</style>
