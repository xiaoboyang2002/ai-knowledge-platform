import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { loginRequest } from '../api'
import {
  clearSession,
  getStoredPermissions,
  getStoredUser,
  getToken,
  saveSession,
  type AuthUser,
} from '../auth-session'

export const useAuthStore = defineStore('auth', () => {
  const token = ref(getToken())
  const user = ref<AuthUser | null>(getStoredUser())
  const permissions = ref<string[]>(getStoredPermissions())

  const isAuthenticated = computed(() => Boolean(token.value))
  const roleNames = computed(() => user.value?.roles.map((role) => role.name) ?? [])

  function hasPermission(code: string): boolean {
    return Boolean(user.value?.is_superuser) || permissions.value.includes(code)
  }

  async function login(username: string, password: string) {
    const data = await loginRequest(username, password)
    token.value = data.access_token
    user.value = data.user
    permissions.value = data.permissions
    saveSession(data.access_token, data.user, data.permissions)
    return data
  }

  function logout() {
    clearSession()
    token.value = ''
    user.value = null
    permissions.value = []
  }

  return { token, user, permissions, roleNames, isAuthenticated, hasPermission, login, logout }
})
