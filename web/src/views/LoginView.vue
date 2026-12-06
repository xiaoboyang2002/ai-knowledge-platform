<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
const router = useRouter()
const route = useRoute()

const username = ref('admin')
const password = ref('admin123')
const error = ref('')
const loading = ref(false)

async function submit() {
  if (!username.value.trim() || !password.value || loading.value) return
  error.value = ''
  loading.value = true
  try {
    await auth.login(username.value.trim(), password.value)
    const redirect = typeof route.query.redirect === 'string' ? route.query.redirect : '/chat'
    await router.replace(redirect)
  } catch (e) {
    error.value = e instanceof Error ? e.message : '登录失败'
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="login-page">
    <div class="login-card">
      <div class="login-brand">
        <span class="login-logo">◈</span>
        <div>
          <h1>知识库智能问答平台</h1>
          <p>登录后使用聊天、知识库和权限管理</p>
        </div>
      </div>

      <form class="login-form" @submit.prevent="submit">
        <label>
          <span>用户名</span>
          <input v-model="username" autocomplete="username" placeholder="admin" />
        </label>
        <label>
          <span>密码</span>
          <input v-model="password" type="password" autocomplete="current-password" placeholder="••••••••" />
        </label>

        <p v-if="error" class="login-error">{{ error }}</p>

        <button class="login-submit" type="submit" :disabled="loading">
          {{ loading ? '登录中…' : '登录' }}
        </button>
      </form>

      <div class="login-demo">
        <span>演示账号</span>
        <code>admin / admin123</code>
        <code>editor / editor123</code>
        <code>viewer / viewer123</code>
      </div>
    </div>
  </div>
</template>

<style scoped>
.login-page {
  min-height: 100%;
  display: grid;
  place-items: center;
  padding: 24px;
  background:
    radial-gradient(900px 500px at 15% 10%, rgba(109, 140, 255, 0.18), transparent 60%),
    radial-gradient(700px 450px at 85% 85%, rgba(109, 255, 214, 0.08), transparent 60%),
    var(--bg);
}

.login-card {
  width: min(430px, 100%);
  padding: 34px 32px 26px;
  border: 1px solid var(--border);
  border-radius: 20px;
  background: rgba(20, 24, 33, 0.92);
  box-shadow: 0 24px 80px rgba(0, 0, 0, 0.45);
}

.login-brand {
  display: flex;
  gap: 14px;
  align-items: flex-start;
  margin-bottom: 28px;
}

.login-logo {
  color: var(--accent);
  font-size: 28px;
  line-height: 1;
  margin-top: 2px;
}

.login-brand h1 {
  margin: 0 0 6px;
  font-size: 21px;
  letter-spacing: 0.02em;
}

.login-brand p {
  margin: 0;
  color: var(--muted);
  font-size: 13px;
}

.login-form {
  display: grid;
  gap: 16px;
}

.login-form label {
  display: grid;
  gap: 7px;
  color: var(--muted);
  font-size: 13px;
}

.login-form input {
  width: 100%;
  padding: 12px 13px;
  border: 1px solid var(--border);
  border-radius: 10px;
  background: var(--panel-2);
  color: var(--text);
  outline: none;
}

.login-form input:focus {
  border-color: var(--accent);
  box-shadow: 0 0 0 3px var(--accent-soft);
}

.login-error {
  margin: -4px 0 0;
  color: var(--danger);
  font-size: 13px;
}

.login-submit {
  margin-top: 6px;
  padding: 12px;
  border: none;
  border-radius: 10px;
  background: var(--accent);
  color: #fff;
  font-weight: 600;
}

.login-submit:disabled {
  opacity: 0.6;
  cursor: wait;
}

.login-demo {
  margin-top: 24px;
  padding-top: 18px;
  border-top: 1px solid var(--border);
  display: grid;
  gap: 6px;
  color: var(--muted);
  font-size: 12px;
}

.login-demo code {
  color: #b9c4dd;
}
</style>
