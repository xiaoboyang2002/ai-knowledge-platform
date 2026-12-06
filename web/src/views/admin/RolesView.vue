<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import BaseModal from '../../components/BaseModal.vue'
import { api } from '../../api'
import type { Permission, Role } from '../../types'

const roles = ref<Role[]>([])
const permissions = ref<Permission[]>([])
const loading = ref(false)
const error = ref('')
const notice = ref('')
const modalOpen = ref(false)
const editingId = ref<number | null>(null)
const saving = ref(false)
const formError = ref('')

const form = reactive({
  name: '',
  description: '',
  permission_codes: [] as string[],
})

const groupLabels: Record<string, string> = {
  chat: '聊天',
  document: '文档',
  user: '用户',
  role: '角色',
}

const groups = computed(() => {
  const map = new Map<string, Permission[]>()
  for (const permission of permissions.value) {
    const prefix = permission.code.split(':')[0] || 'other'
    if (!map.has(prefix)) map.set(prefix, [])
    map.get(prefix)!.push(permission)
  }
  return [...map.entries()].map(([prefix, items]) => ({
    key: prefix,
    label: groupLabels[prefix] || prefix,
    items,
  }))
})

const editingRole = computed(() => roles.value.find((role) => role.id === editingId.value) || null)
const isProtectedRole = computed(() => editingRole.value?.name === 'admin')

onMounted(async () => {
  await load()
})

async function load() {
  loading.value = true
  error.value = ''
  try {
    const [nextRoles, nextPermissions] = await Promise.all([api.listRoles(), api.listPermissions()])
    roles.value = nextRoles
    permissions.value = nextPermissions
  } catch (e) {
    error.value = messageOf(e)
  } finally {
    loading.value = false
  }
}

function openCreate() {
  editingId.value = null
  form.name = ''
  form.description = ''
  form.permission_codes = ['chat:use']
  formError.value = ''
  modalOpen.value = true
}

function openEdit(role: Role) {
  editingId.value = role.id
  form.name = role.name
  form.description = role.description || ''
  form.permission_codes = role.permissions.map((permission) => permission.code)
  formError.value = ''
  modalOpen.value = true
}

function closeModal() {
  if (!saving.value) modalOpen.value = false
}

async function saveRole() {
  const name = form.name.trim()
  if (!editingId.value && !/^[a-z0-9_-]{2,50}$/.test(name)) {
    formError.value = '角色名只能包含小写字母、数字、下划线或短横线，至少 2 位'
    return
  }
  saving.value = true
  formError.value = ''
  try {
    if (editingId.value) {
      const payload: { description: string | null; permission_codes?: string[] } = {
        description: form.description.trim() || null,
      }
      if (!isProtectedRole.value) payload.permission_codes = form.permission_codes
      const updated = await api.updateRole(editingId.value, payload)
      notice.value = `已保存角色「${updated.name}」`
    } else {
      const created = await api.createRole({
        name,
        description: form.description.trim() || null,
        permission_codes: form.permission_codes,
      })
      notice.value = `已创建角色「${created.name}」`
    }
    modalOpen.value = false
    await load()
  } catch (e) {
    formError.value = messageOf(e)
  } finally {
    saving.value = false
  }
}

async function removeRole(role: Role) {
  if (role.name === 'admin') return
  if (!window.confirm(`删除角色「${role.name}」？有关联用户时后端会拒绝。`)) return
  error.value = ''
  try {
    await api.deleteRole(role.id)
    notice.value = `已删除角色「${role.name}」`
    await load()
  } catch (e) {
    error.value = messageOf(e)
  }
}

function togglePermission(code: string) {
  if (isProtectedRole.value) return
  const idx = form.permission_codes.indexOf(code)
  if (idx >= 0) form.permission_codes.splice(idx, 1)
  else form.permission_codes.push(code)
}

function selectAll() {
  if (isProtectedRole.value) return
  form.permission_codes = permissions.value.map((permission) => permission.code)
}

function clearAll() {
  if (isProtectedRole.value) return
  form.permission_codes = []
}

function permissionCount(role: Role): number {
  return role.permissions.length
}

function messageOf(e: unknown): string {
  return e instanceof Error ? e.message : String(e)
}
</script>

<template>
  <div class="ui-page">
    <header class="ui-page-head">
      <div>
        <p class="ui-eyebrow">权限矩阵</p>
        <h2>角色权限</h2>
        <p>按角色勾选权限；admin 角色受保护，权限不可修改。</p>
      </div>
      <div class="ui-page-actions">
        <button class="ui-btn primary" data-testid="new-role" @click="openCreate">＋ 新建角色</button>
      </div>
    </header>

    <p v-if="error" class="ui-error">{{ error }}</p>
    <p v-if="notice" class="ui-notice">{{ notice }}</p>
    <p v-if="loading" class="ui-loading">加载角色与权限…</p>

    <section v-else class="role-grid">
      <article v-for="role in roles" :key="role.id" class="role-card" :data-role-card="role.name">
        <header class="role-card-head">
          <div>
            <h3>{{ role.name }}</h3>
            <p>{{ role.description || '未填写说明' }}</p>
          </div>
          <span v-if="role.name === 'admin'" class="ui-badge amber">受保护</span>
        </header>
        <div class="role-count">{{ permissionCount(role) }} 项权限</div>
        <div class="permission-chips">
          <span v-for="permission in role.permissions" :key="permission.id" class="permission-chip" :title="permission.description || ''">
            {{ permission.code }}
          </span>
          <span v-if="role.permissions.length === 0" class="muted">无权限</span>
        </div>
        <footer class="role-card-actions">
          <button class="ui-link" @click="openEdit(role)">编辑权限</button>
          <button
            v-if="role.name !== 'admin'"
            class="ui-link danger"
            data-testid="delete-role"
            @click="removeRole(role)"
          >
            删除
          </button>
        </footer>
      </article>
    </section>

    <BaseModal
      :open="modalOpen"
      :title="editingId ? '编辑角色' : '新建角色'"
      :subtitle="editingId ? (isProtectedRole ? 'admin 角色只允许修改说明' : '勾选后立即影响该角色下所有用户') : '角色名使用小写字母、数字、下划线或短横线'"
      width="720px"
      @close="closeModal"
    >
      <div class="ui-form-grid">
        <label class="ui-form-field">
          <span>角色名</span>
          <input
            v-model="form.name"
            class="ui-input"
            data-testid="role-name"
            :disabled="Boolean(editingId)"
            maxlength="50"
            placeholder="例如 auditor"
          />
        </label>
        <label class="ui-form-field">
          <span>说明</span>
          <input v-model="form.description" class="ui-input" data-testid="role-description" maxlength="255" placeholder="可选" />
        </label>
        <div class="ui-form-field full">
          <div class="permission-head">
            <span>权限</span>
            <div v-if="!isProtectedRole" class="permission-bulk">
              <button type="button" class="ui-link" @click="selectAll">全选</button>
              <button type="button" class="ui-link" @click="clearAll">清空</button>
            </div>
          </div>
          <p v-if="isProtectedRole" class="ui-form-hint">admin 角色默认拥有全部权限，不能在此修改。</p>
          <div v-for="group in groups" :key="group.key" class="permission-group">
            <h4>{{ group.label }}</h4>
            <label v-for="permission in group.items" :key="permission.code" class="permission-option">
              <input
                type="checkbox"
                :checked="form.permission_codes.includes(permission.code)"
                :disabled="isProtectedRole"
                :data-permission="permission.code"
                @change="togglePermission(permission.code)"
              />
              <span>
                <b>{{ permission.name }}</b>
                <small>{{ permission.code }} · {{ permission.description || '无说明' }}</small>
              </span>
            </label>
          </div>
        </div>
      </div>
      <p v-if="formError" class="ui-error compact">{{ formError }}</p>

      <template #footer>
        <button class="ui-btn" :disabled="saving" @click="closeModal">取消</button>
        <button class="ui-btn primary" data-testid="save-role" :disabled="saving" @click="saveRole">
          {{ saving ? '保存中…' : '保存' }}
        </button>
      </template>
    </BaseModal>
  </div>
</template>

<style scoped>
.role-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(310px, 1fr));
  gap: 14px;
}

.role-card {
  display: flex;
  flex-direction: column;
  padding: 18px;
  border: 1px solid var(--border);
  border-radius: 14px;
  background: var(--panel);
}

.role-card-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}

.role-card-head h3 {
  margin: 0;
  font-size: 16px;
}

.role-card-head p {
  min-height: 18px;
  margin: 5px 0 0;
  color: var(--muted);
  font-size: 11.5px;
}

.role-count {
  margin: 16px 0 8px;
  color: var(--muted);
  font-size: 10.5px;
  letter-spacing: 0.04em;
}

.permission-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  min-height: 48px;
  align-content: flex-start;
}

.permission-chip {
  padding: 2px 6px;
  border: 1px solid rgba(109, 140, 255, 0.22);
  border-radius: 5px;
  background: rgba(109, 140, 255, 0.07);
  color: #9db3ff;
  font-size: 10px;
}

.muted {
  color: var(--muted);
  font-size: 11px;
}

.role-card-actions {
  display: flex;
  gap: 10px;
  margin-top: auto;
  padding-top: 14px;
  border-top: 1px solid var(--border);
}

.permission-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.permission-bulk {
  display: flex;
  gap: 10px;
}

.permission-group {
  margin-top: 10px;
  padding: 10px 12px;
  border: 1px solid var(--border);
  border-radius: 10px;
  background: var(--panel-2);
}

.permission-group h4 {
  margin: 0 0 7px;
  color: var(--muted);
  font-size: 10.5px;
  letter-spacing: 0.08em;
}

.permission-option {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 5px 0;
  cursor: pointer;
}

.permission-option input {
  margin-top: 2px;
  accent-color: var(--accent);
}

.permission-option b,
.permission-option small {
  display: block;
}

.permission-option b {
  font-size: 12px;
}

.permission-option small {
  margin-top: 1px;
  color: var(--muted);
  font-size: 10px;
}
</style>
