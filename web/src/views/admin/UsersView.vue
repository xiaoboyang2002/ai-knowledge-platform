<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import BaseModal from '../../components/BaseModal.vue'
import { api } from '../../api'
import { useAuthStore } from '../../stores/auth'
import type { AdminUser, Role } from '../../types'

const PAGE_SIZE = 10
const auth = useAuthStore()

const users = ref<AdminUser[]>([])
const total = ref(0)
const page = ref(1)
const search = ref('')
const loading = ref(false)
const error = ref('')
const notice = ref('')
const roles = ref<Role[]>([])
const rolesError = ref('')

const modalOpen = ref(false)
const editingId = ref<number | null>(null)
const saving = ref(false)
const formError = ref('')
const busyId = ref<number | null>(null)
const form = reactive({
  username: '',
  email: '',
  password: '',
  full_name: '',
  is_active: true,
  role_names: [] as string[],
})

const pageCount = computed(() => Math.max(1, Math.ceil(total.value / PAGE_SIZE)))
const isSelf = computed(() => editingId.value !== null && editingId.value === auth.user?.id)

let searchTimer: number | undefined
watch(search, () => {
  window.clearTimeout(searchTimer)
  searchTimer = window.setTimeout(() => {
    page.value = 1
    void load()
  }, 250)
})

onMounted(async () => {
  await Promise.all([load(), loadRoles()])
})

async function load() {
  loading.value = true
  error.value = ''
  try {
    const data = await api.listUsers({
      page: page.value,
      page_size: PAGE_SIZE,
      search: search.value.trim() || undefined,
    })
    users.value = data.items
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

async function loadRoles() {
  rolesError.value = ''
  try {
    roles.value = await api.listRoles()
  } catch (e) {
    rolesError.value = messageOf(e)
  }
}

function openCreate() {
  editingId.value = null
  form.username = ''
  form.email = ''
  form.password = ''
  form.full_name = ''
  form.is_active = true
  form.role_names = roles.value.some((role) => role.name === 'viewer') ? ['viewer'] : []
  formError.value = ''
  modalOpen.value = true
}

function openEdit(user: AdminUser) {
  editingId.value = user.id
  form.username = user.username
  form.email = user.email
  form.password = ''
  form.full_name = user.full_name || ''
  form.is_active = user.is_active
  form.role_names = user.roles.map((role) => role.name)
  formError.value = ''
  modalOpen.value = true
}

function closeModal() {
  if (!saving.value) modalOpen.value = false
}

async function saveUser() {
  const email = form.email.trim()
  const username = form.username.trim()
  if (!username || !email) {
    formError.value = '用户名和邮箱不能为空'
    return
  }
  if (!editingId.value && form.password.length < 8) {
    formError.value = '新用户密码至少 8 位'
    return
  }
  if (editingId.value && form.password && form.password.length < 8) {
    formError.value = '新密码至少 8 位'
    return
  }
  saving.value = true
  formError.value = ''
  try {
    if (editingId.value) {
      const payload: {
        email: string
        password?: string
        full_name: string | null
        is_active: boolean
        role_names: string[]
      } = {
        email,
        full_name: form.full_name.trim() || null,
        is_active: form.is_active,
        role_names: form.role_names,
      }
      if (form.password) payload.password = form.password
      const updated = await api.updateUser(editingId.value, payload)
      notice.value = `已保存用户「${updated.username}」`
      if (updated.id === auth.user?.id) await auth.refresh().catch(() => undefined)
    } else {
      const created = await api.createUser({
        username,
        email,
        password: form.password,
        full_name: form.full_name.trim() || null,
        is_active: form.is_active,
        role_names: form.role_names,
      })
      notice.value = `已创建用户「${created.username}」`
      page.value = 1
    }
    modalOpen.value = false
    await load()
  } catch (e) {
    formError.value = messageOf(e)
  } finally {
    saving.value = false
  }
}

async function toggleActive(user: AdminUser) {
  if (user.id === auth.user?.id) {
    error.value = '不能停用当前登录账号'
    return
  }
  busyId.value = user.id
  error.value = ''
  try {
    const updated = await api.updateUser(user.id, { is_active: !user.is_active })
    const idx = users.value.findIndex((item) => item.id === user.id)
    if (idx >= 0) users.value[idx] = updated
    notice.value = `已${updated.is_active ? '启用' : '停用'}用户「${updated.username}」`
  } catch (e) {
    error.value = messageOf(e)
  } finally {
    busyId.value = null
  }
}

async function removeUser(user: AdminUser) {
  if (user.id === auth.user?.id) return
  if (!window.confirm(`删除用户「${user.username}」？该用户的登录会话将失效。`)) return
  busyId.value = user.id
  error.value = ''
  try {
    await api.deleteUser(user.id)
    notice.value = `已删除用户「${user.username}」`
    if (users.value.length === 1 && page.value > 1) page.value -= 1
    await load()
  } catch (e) {
    error.value = messageOf(e)
  } finally {
    busyId.value = null
  }
}

function toggleRole(name: string) {
  const idx = form.role_names.indexOf(name)
  if (idx >= 0) form.role_names.splice(idx, 1)
  else form.role_names.push(name)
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
</script>

<template>
  <div class="ui-page">
    <header class="ui-page-head">
      <div>
        <p class="ui-eyebrow">账号与权限</p>
        <h2>用户管理</h2>
        <p>新建账号、启停状态并分配角色；角色决定用户能看到的菜单和能执行的操作。</p>
      </div>
      <div class="ui-page-actions">
        <button class="ui-btn primary" data-testid="new-user" @click="openCreate">＋ 新建用户</button>
      </div>
    </header>

    <div class="ui-toolbar">
      <input v-model="search" class="ui-input grow" data-testid="user-search" type="search" placeholder="搜索用户名、邮箱或姓名…" />
      <span class="ui-count">共 {{ total }} 个用户</span>
    </div>

    <p v-if="error" class="ui-error">{{ error }}</p>
    <p v-if="notice" class="ui-notice">{{ notice }}</p>
    <p v-if="rolesError" class="ui-error">角色列表加载失败，暂时不能分配角色：{{ rolesError }}</p>

    <section class="ui-panel">
      <div class="ui-table-wrap">
        <table class="ui-table">
          <thead>
            <tr>
              <th>用户</th>
              <th>邮箱</th>
              <th>角色</th>
              <th>状态</th>
              <th>创建时间</th>
              <th class="right">操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-if="loading">
              <td colspan="6" class="ui-table-empty">加载中…</td>
            </tr>
            <tr v-else-if="users.length === 0">
              <td colspan="6" class="ui-table-empty">没有匹配的用户</td>
            </tr>
            <template v-else>
              <tr v-for="user in users" :key="user.id" :data-user-id="user.id">
                <td>
                  <div class="user-cell">
                    <span class="user-avatar">{{ user.username.slice(0, 1).toUpperCase() }}</span>
                    <span>
                      <b>{{ user.username }}</b>
                      <small>{{ user.full_name || '未填写姓名' }}<template v-if="user.is_superuser"> · 超级管理员</template></small>
                    </span>
                  </div>
                </td>
                <td class="muted-cell">{{ user.email }}</td>
                <td>
                  <div class="role-chips">
                    <span v-for="role in user.roles" :key="role.id" class="ui-badge blue">{{ role.name }}</span>
                    <span v-if="user.roles.length === 0" class="muted-cell">未分配</span>
                  </div>
                </td>
                <td>
                  <span class="ui-badge" :class="user.is_active ? 'green' : 'red'">
                    {{ user.is_active ? '启用' : '停用' }}
                  </span>
                </td>
                <td class="muted-cell">{{ formatTime(user.created_at) }}</td>
                <td class="right">
                  <div class="row-actions">
                    <button class="ui-link" :disabled="busyId === user.id" @click="openEdit(user)">编辑</button>
                    <button
                      class="ui-link"
                      :disabled="busyId === user.id || user.id === auth.user?.id"
                      :title="user.id === auth.user?.id ? '不能停用当前登录账号' : ''"
                      data-testid="toggle-user"
                      @click="toggleActive(user)"
                    >
                      {{ user.is_active ? '停用' : '启用' }}
                    </button>
                    <button
                      class="ui-link danger"
                      :disabled="busyId === user.id || user.id === auth.user?.id || user.is_superuser"
                      :title="user.is_superuser ? '不能删除超级管理员' : user.id === auth.user?.id ? '不能删除当前登录账号' : ''"
                      data-testid="delete-user"
                      @click="removeUser(user)"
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
      :open="modalOpen"
      :title="editingId ? '编辑用户' : '新建用户'"
      :subtitle="editingId ? '用户名不可修改，留空密码则不重置' : '密码至少 8 位，创建后即可登录'"
      width="600px"
      @close="closeModal"
    >
      <div class="ui-form-grid">
        <label class="ui-form-field">
          <span>用户名</span>
          <input
            v-model="form.username"
            class="ui-input"
            data-testid="user-username"
            :disabled="Boolean(editingId)"
            maxlength="50"
            placeholder="例如 zhangsan"
          />
        </label>
        <label class="ui-form-field">
          <span>邮箱</span>
          <input v-model="form.email" class="ui-input" data-testid="user-email" type="email" placeholder="name@example.com" />
        </label>
        <label class="ui-form-field">
          <span>姓名</span>
          <input v-model="form.full_name" class="ui-input" data-testid="user-fullname" maxlength="100" placeholder="可选" />
        </label>
        <label class="ui-form-field">
          <span>{{ editingId ? '重置密码（可选）' : '密码' }}</span>
          <input
            v-model="form.password"
            class="ui-input"
            data-testid="user-password"
            type="password"
            autocomplete="new-password"
            placeholder="至少 8 位"
          />
        </label>

        <div class="ui-form-field full">
          <span>角色</span>
          <div v-if="roles.length" class="role-picker">
            <button
              v-for="role in roles"
              :key="role.id"
              type="button"
              class="role-option"
              :class="{ active: form.role_names.includes(role.name) }"
              :data-role="role.name"
              @click="toggleRole(role.name)"
            >
              <b>{{ role.name }}</b>
              <small>{{ role.description || `${role.permissions.length} 项权限` }}</small>
            </button>
          </div>
          <p v-else class="ui-form-hint">暂无可分配角色</p>
        </div>

        <label class="ui-check full">
          <input v-model="form.is_active" type="checkbox" :disabled="isSelf" />
          <span>账号启用{{ isSelf ? '（不能停用当前登录账号）' : '' }}</span>
        </label>
      </div>
      <p v-if="formError" class="ui-error compact">{{ formError }}</p>

      <template #footer>
        <button class="ui-btn" :disabled="saving" @click="closeModal">取消</button>
        <button class="ui-btn primary" data-testid="save-user" :disabled="saving" @click="saveUser">
          {{ saving ? '保存中…' : '保存' }}
        </button>
      </template>
    </BaseModal>
  </div>
</template>

<style scoped>
.user-cell {
  display: flex;
  align-items: center;
  gap: 9px;
}

.user-avatar {
  width: 30px;
  height: 30px;
  flex: 0 0 30px;
  display: grid;
  place-items: center;
  border-radius: 9px;
  background: #26324f;
  color: #b9c8ff;
  font-size: 11px;
  font-weight: 700;
}

.user-cell b,
.user-cell small {
  display: block;
}

.user-cell b {
  font-size: 13px;
}

.user-cell small {
  margin-top: 2px;
  color: var(--muted);
  font-size: 10.5px;
}

.muted-cell {
  color: var(--muted);
  font-size: 11.5px;
}

.role-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}

.row-actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 8px;
}

.role-picker {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
  gap: 8px;
}

.role-option {
  padding: 10px 11px;
  border: 1px solid var(--border);
  border-radius: 9px;
  background: var(--panel-2);
  color: var(--muted);
  text-align: left;
}

.role-option b,
.role-option small {
  display: block;
}

.role-option b {
  color: var(--text);
  font-size: 12.5px;
}

.role-option small {
  margin-top: 3px;
  font-size: 10.5px;
}

.role-option:hover {
  border-color: rgba(109, 140, 255, 0.45);
}

.role-option.active {
  border-color: var(--accent);
  background: var(--accent-soft);
}

@media (max-width: 760px) {
  .row-actions {
    justify-content: flex-start;
  }
}
</style>
