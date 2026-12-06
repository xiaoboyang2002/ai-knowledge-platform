<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import DOMPurify from 'dompurify'
import { marked } from 'marked'
import type { Message } from '../types'
import { copyText } from '../utils'

const props = defineProps<{ message: Message; disabled?: boolean }>()
const emit = defineEmits<{ edit: [id: string, content: string] }>()

marked.setOptions({ gfm: true, breaks: true })

const mdRef = ref<HTMLElement | null>(null)
const editRef = ref<HTMLTextAreaElement | null>(null)
const editing = ref(false)
const draft = ref('')
const copied = ref(false)

const html = computed(() => {
  if (props.message.role !== 'assistant') return ''
  const raw = marked.parse(props.message.content || '', { async: false }) as string
  return DOMPurify.sanitize(raw)
})

const meta = computed(() => {
  const m = props.message
  if (m.role !== 'assistant' || m.latency_ms == null) return ''
  const first = m.first_token_ms != null ? `首 token ${(m.first_token_ms / 1000).toFixed(1)}s` : ''
  const total = `总 ${(m.latency_ms / 1000).toFixed(1)}s`
  return [first, total].filter(Boolean).join(' · ')
})

/** 给渲染后的代码块加语言标签和复制按钮（v-html 重渲染后会重新执行）。 */
function decorateCodeBlocks() {
  const root = mdRef.value
  if (!root) return
  root.querySelectorAll<HTMLPreElement>('pre').forEach((pre) => {
    if (pre.dataset.enhanced === '1') return
    pre.dataset.enhanced = '1'
    const code = pre.querySelector('code')
    const lang = code?.className.match(/language-([\w+#-]+)/)?.[1]
    if (lang) {
      const tag = document.createElement('span')
      tag.className = 'code-lang'
      tag.textContent = lang
      pre.appendChild(tag)
    }
    const btn = document.createElement('button')
    btn.type = 'button'
    btn.className = 'code-copy'
    btn.textContent = '复制'
    btn.addEventListener('click', async (event) => {
      event.stopPropagation()
      const ok = await copyText(code?.textContent ?? '')
      btn.textContent = ok ? '已复制' : '复制失败'
      setTimeout(() => { btn.textContent = '复制' }, 1200)
    })
    pre.appendChild(btn)
  })
}

watch(() => props.message.content, () => nextTick(decorateCodeBlocks))
onMounted(() => nextTick(decorateCodeBlocks))

function startEdit() {
  draft.value = props.message.content
  editing.value = true
  nextTick(() => editRef.value?.focus())
}

function submitEdit() {
  const text = draft.value.trim()
  if (!text) return
  editing.value = false
  emit('edit', props.message.id, text)
}

async function copyAnswer() {
  const ok = await copyText(mdRef.value?.innerText || props.message.content)
  copied.value = ok
  setTimeout(() => { copied.value = false }, 1200)
}
</script>

<template>
  <div class="msg" :class="message.role">
    <div class="avatar">{{ message.role === 'user' ? '我' : 'AI' }}</div>
    <div class="bubble-wrap">
      <div class="bubble">
        <div v-if="!message.content && message.role === 'assistant'" class="typing">
          <span /><span /><span />
        </div>

        <div v-else-if="message.role === 'assistant'" ref="mdRef" class="md" v-html="html" />

        <div v-else-if="editing" class="edit-area">
          <textarea ref="editRef" v-model="draft" rows="3" @keydown.esc="editing = false" />
          <div class="edit-actions">
            <button class="mini" @click="editing = false">取消</button>
            <button class="mini primary" @click="submitEdit">保存并重发</button>
          </div>
        </div>

        <div v-else class="content">{{ message.content }}</div>

        <div v-if="message.sources?.length" class="sources">
          <div class="sources-label">引用来源</div>
          <template v-for="(s, i) in message.sources.slice(0, 5)" :key="i">
            <a
              v-if="s.document_id != null"
              class="source-chip source-link"
              data-testid="source-link"
              :href="`/documents/${s.document_id}`"
              target="_blank"
              rel="noopener"
              :title="s.snippet || s.source"
            >
              [{{ s.idx ?? i + 1 }}] {{ s.title || s.source }}
              <span class="source-doc">#{{ s.document_id }}</span>
            </a>
            <span v-else class="source-chip" :title="s.snippet || s.source">
              [{{ s.idx ?? i + 1 }}] {{ s.title || s.source }}
            </span>
          </template>
        </div>
      </div>

      <div class="msg-meta">
        <span v-if="message.stopped" class="badge">已停止</span>
        <span v-if="meta">{{ meta }}</span>
        <button
          v-if="message.role === 'assistant' && message.content"
          class="meta-btn"
          @click="copyAnswer"
        >
          {{ copied ? '已复制' : '复制' }}
        </button>
        <button
          v-if="message.role === 'user' && !editing"
          class="meta-btn"
          :disabled="disabled"
          @click="startEdit"
        >
          编辑
        </button>
      </div>
    </div>
  </div>
</template>
