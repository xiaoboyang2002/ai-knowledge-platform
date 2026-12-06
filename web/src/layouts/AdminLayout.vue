<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, RouterView, useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()
const navOpen = ref(false)

const navItems = [
  {
    to: '/admin/documents',
    label: '文档管理',
    hint: '发布、下架与索引',
    icon: '▤',
    permission: 'document:write',
  },
  {
    to: '/admin/users',
    label: '用户管理',
    hint: '账号、状态与角色',
    icon: '◉',
    permission: 'user:write',
  },
  {
    to: '/admin/roles',
    label: '角色权限',
    hint: '权限矩阵与角色',
    icon: '⚿',
    permission: 'role:write',
  },
]

const visibleNav = computed(() => navItems.filter((item) => auth.hasPermission(item.permission)))
const pageTitle = computed(() => route.meta.title || '管理后台')
const roleLabel = computed(() => auth.roleNames.join(' / ') || '未分配角色')
const initial = computed(() => (auth.user?.username || '?').slice(0, 1).toUpperCase())

onMounted(() => {
  void auth.refresh().catch(() => undefined)
})

watch(
  () => route.fullPath,
  () => {
    navOpen.value = false
  },
)

function logout() {
  auth.logout()
  void router.replace('/login')
}
</script>

<template>
  <div class="admin-shell">
    <aside class="admin-side" :class="{ open: navOpen }">
      <RouterLink class="admin-brand" to="/admin/documents">
        <span class="admin-brand-mark">◈</span>
        <span>
          <b>知识库平台</b>
          <small>管理后台</small>
        </span>
      </RouterLink>

      <nav class="admin-nav">
        <RouterLink
          v-for="item in visibleNav"
          :key="item.to"
          :to="item.to"
          class="admin-nav-item"
          active-class="active"
          :data-testid="`nav-${item.to.split('/').pop()}`"
        >
          <span class="admin-nav-icon">{{ item.icon }}</span>
          <span class="admin-nav-text">
            <b>{{ item.label }}</b>
            <small>{{ item.hint }}</small>
          </span>
        </RouterLink>
      </nav>

      <div class="admin-side-foot">
        <RouterLink class="back-chat" to="/chat">← 返回聊天</RouterLink>
        <div class="admin-user">
          <span class="admin-avatar">{{ initial }}</span>
          <span class="admin-user-text">
            <b>{{ auth.user?.username }}</b>
            <small>{{ roleLabel }}</small>
          </span>
          <button class="admin-logout" title="退出登录" @click="logout">退出</button>
        </div>
      </div>
    </aside>

    <div v-if="navOpen" class="admin-mask" @click="navOpen = false" />

    <main class="admin-main">
      <header class="admin-top">
        <button class="admin-menu" title="打开导航" @click="navOpen = true">☰</button>
        <div class="admin-title">
          <span class="admin-crumb">管理后台</span>
          <h1>{{ pageTitle }}</h1>
        </div>
        <div class="admin-top-actions">
          <span class="admin-role-badge">{{ roleLabel }}</span>
          <RouterLink class="admin-ghost" to="/chat">返回聊天</RouterLink>
        </div>
      </header>

      <div class="admin-body">
        <RouterView />
      </div>
    </main>
  </div>
</template>

<style scoped>
.admin-shell {
  height: 100%;
  display: flex;
  background:
    radial-gradient(1100px 520px at 25% -10%, rgba(109, 140, 255, 0.11), transparent 62%),
    var(--bg);
}

.admin-side {
  width: 238px;
  flex: 0 0 238px;
  display: flex;
  flex-direction: column;
  padding: 18px 14px 14px;
  border-right: 1px solid var(--border);
  background: rgba(20, 24, 33, 0.92);
}

.admin-brand {
  display: flex;
  align-items: center;
  gap: 11px;
  padding: 4px 8px 18px;
  color: var(--text);
  text-decoration: none;
}

.admin-brand-mark {
  width: 34px;
  height: 34px;
  display: grid;
  place-items: center;
  border: 1px solid rgba(109, 140, 255, 0.35);
  border-radius: 11px;
  color: var(--accent);
  background: var(--accent-soft);
  font-size: 18px;
}

.admin-brand b,
.admin-brand small {
  display: block;
}

.admin-brand b {
  font-size: 14.5px;
}

.admin-brand small {
  margin-top: 3px;
  color: var(--muted);
  font-size: 11px;
  letter-spacing: 0.08em;
}

.admin-nav {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.admin-nav-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 10px;
  border: 1px solid transparent;
  border-radius: 11px;
  color: var(--muted);
  text-decoration: none;
}

.admin-nav-item:hover {
  background: var(--panel-2);
  color: var(--text);
}

.admin-nav-item.active {
  border-color: rgba(109, 140, 255, 0.28);
  background: var(--accent-soft);
  color: var(--text);
}

.admin-nav-icon {
  width: 24px;
  text-align: center;
  color: var(--accent);
  font-size: 15px;
}

.admin-nav-text {
  display: grid;
  gap: 2px;
}

.admin-nav-text b {
  font-size: 13px;
  font-weight: 600;
}

.admin-nav-text small {
  color: var(--muted);
  font-size: 10.5px;
}

.admin-side-foot {
  margin-top: auto;
  padding-top: 14px;
  border-top: 1px solid var(--border);
}

.back-chat {
  display: block;
  padding: 8px 9px;
  color: var(--muted);
  font-size: 12px;
  text-decoration: none;
}

.back-chat:hover {
  color: var(--accent);
}

.admin-user {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 6px;
  padding: 9px;
  border: 1px solid var(--border);
  border-radius: 11px;
  background: var(--panel-2);
}

.admin-avatar {
  width: 29px;
  height: 29px;
  flex: 0 0 29px;
  display: grid;
  place-items: center;
  border-radius: 9px;
  background: #26324f;
  color: #b9c8ff;
  font-size: 12px;
  font-weight: 700;
}

.admin-user-text {
  min-width: 0;
  flex: 1;
  display: grid;
  gap: 1px;
}

.admin-user-text b {
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 12px;
  white-space: nowrap;
}

.admin-user-text small {
  overflow: hidden;
  text-overflow: ellipsis;
  color: var(--muted);
  font-size: 10px;
  white-space: nowrap;
}

.admin-logout {
  padding: 4px 6px;
  border: none;
  background: transparent;
  color: var(--muted);
  font-size: 11px;
}

.admin-logout:hover {
  color: var(--danger);
}

.admin-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.admin-top {
  height: 70px;
  flex: 0 0 70px;
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 0 26px;
  border-bottom: 1px solid var(--border);
  background: rgba(14, 16, 21, 0.7);
  backdrop-filter: blur(7px);
}

.admin-menu {
  display: none;
  width: 34px;
  height: 34px;
  border: 1px solid var(--border);
  border-radius: 8px;
  background: transparent;
  color: var(--muted);
}

.admin-title {
  min-width: 0;
}

.admin-crumb {
  display: block;
  margin-bottom: 2px;
  color: var(--muted);
  font-size: 10.5px;
  letter-spacing: 0.08em;
}

.admin-title h1 {
  margin: 0;
  font-size: 19px;
  font-weight: 600;
}

.admin-top-actions {
  margin-left: auto;
  display: flex;
  align-items: center;
  gap: 12px;
}

.admin-role-badge {
  max-width: 180px;
  overflow: hidden;
  text-overflow: ellipsis;
  padding: 4px 8px;
  border: 1px solid var(--border);
  border-radius: 999px;
  color: var(--muted);
  font-size: 10.5px;
  white-space: nowrap;
}

.admin-ghost {
  padding: 6px 10px;
  border: 1px solid var(--border);
  border-radius: 8px;
  color: var(--muted);
  font-size: 12px;
  text-decoration: none;
}

.admin-ghost:hover {
  border-color: var(--accent);
  color: var(--text);
}

.admin-body {
  flex: 1;
  overflow-y: auto;
  padding: 24px 26px 40px;
}

.admin-mask {
  display: none;
}

@media (max-width: 960px) {
  .admin-side {
    position: fixed;
    top: 0;
    bottom: 0;
    left: 0;
    z-index: 60;
    width: 250px;
    flex-basis: 250px;
    transform: translateX(-102%);
    transition: transform 0.22s ease;
    box-shadow: 18px 0 55px rgba(0, 0, 0, 0.5);
  }

  .admin-side.open {
    transform: none;
  }

  .admin-mask {
    display: block;
    position: fixed;
    inset: 0;
    z-index: 50;
    background: rgba(0, 0, 0, 0.55);
  }

  .admin-menu {
    display: inline-grid;
    place-items: center;
    flex: 0 0 auto;
  }

  .admin-top {
    height: 62px;
    flex-basis: 62px;
    padding: 0 14px;
  }

  .admin-title h1 {
    font-size: 16px;
  }

  .admin-top-actions .admin-role-badge {
    display: none;
  }

  .admin-body {
    padding: 16px 14px 30px;
  }
}

@media (max-width: 520px) {
  .admin-ghost {
    display: none;
  }
}
</style>
