const TOKEN_KEY = 'platform_token'
const USER_KEY = 'platform_user'
const PERMISSIONS_KEY = 'platform_permissions'

export interface AuthUser {
  id: number
  username: string
  email: string
  full_name?: string | null
  is_active: boolean
  is_superuser: boolean
  roles: { id: number; name: string }[]
}

export function getToken(): string {
  return localStorage.getItem(TOKEN_KEY) || ''
}

export function getStoredUser(): AuthUser | null {
  try {
    const raw = localStorage.getItem(USER_KEY)
    return raw ? (JSON.parse(raw) as AuthUser) : null
  } catch {
    return null
  }
}

export function getStoredPermissions(): string[] {
  try {
    const raw = localStorage.getItem(PERMISSIONS_KEY)
    return raw ? (JSON.parse(raw) as string[]) : []
  } catch {
    return []
  }
}

export function hasStoredPermission(code: string): boolean {
  const user = getStoredUser()
  if (user?.is_superuser) return true
  return getStoredPermissions().includes(code)
}

export function saveSession(token: string, user: AuthUser, permissions: string[]) {
  localStorage.setItem(TOKEN_KEY, token)
  localStorage.setItem(USER_KEY, JSON.stringify(user))
  localStorage.setItem(PERMISSIONS_KEY, JSON.stringify(permissions))
}

export function clearSession() {
  localStorage.removeItem(TOKEN_KEY)
  localStorage.removeItem(USER_KEY)
  localStorage.removeItem(PERMISSIONS_KEY)
}

export function handleUnauthorized() {
  clearSession()
  if (window.location.pathname !== '/login') {
    window.location.assign('/login')
  }
}
