<script setup lang="ts">
import { computed, ref } from 'vue'
import type { Conversation } from '../types'

const props = defineProps<{
  conversations: Conversation[]
  activeId: string | null
  open: boolean
}>()

const emit = defineEmits<{
  select: [id: string]
  create: []
  remove: [id: string]
  rename: [id: string, title: string]
  close: []
}>()

const query = ref('')

const filtered = computed(() => {
  const q = query.value.trim().toLowerCase()
  return q ? props.conversations.filter((c) => c.title.toLowerCase().includes(q)) : props.conversations
})

function onRename(conv: Conversation) {
  const title = window.prompt('重命名会话', conv.title)
  if (title && title.trim() && title !== conv.title) emit('rename', conv.id, title)
}

function onRemove(conv: Conversation) {
  if (window.confirm(`删除会话「${conv.title}」？消息将一并删除。`)) emit('remove', conv.id)
}

function onSelect(id: string) {
  emit('select', id)
  emit('close')
}

function onCreate() {
  emit('create')
  emit('close')
}
</script>

<template>
  <aside class="sidebar" :class="{ open }">
    <div class="brand">
      <span class="logo">◆</span>
      <span>AI Chat</span>
      <button class="icon close-side" title="收起" @click="emit('close')">✕</button>
    </div>

    <button class="new-chat" @click="onCreate">＋ 新建会话</button>

    <div class="search-box">
      <input v-model="query" type="search" placeholder="搜索会话…" />
    </div>

    <nav class="conv-list">
      <div
        v-for="conv in filtered"
        :key="conv.id"
        class="conv-item"
        :class="{ active: conv.id === activeId }"
        @click="onSelect(conv.id)"
      >
        <div class="conv-main">
          <div class="conv-title" :title="conv.title">{{ conv.title }}</div>
          <div class="conv-meta">
            {{ conv.use_kb ? '知识库' : '对话' }} · {{ conv.message_count }} 条
          </div>
        </div>
        <div class="conv-actions" @click.stop>
          <button class="icon" title="重命名" @click="onRename(conv)">✎</button>
          <button class="icon danger" title="删除" @click="onRemove(conv)">✕</button>
        </div>
      </div>
      <p v-if="filtered.length === 0" class="conv-empty">
        {{ query ? '没有匹配的会话' : '还没有会话，点上面新建' }}
      </p>
    </nav>

    <footer class="sidebar-foot">
      <span class="dot" /> 本地 Ollama
    </footer>
  </aside>
</template>
