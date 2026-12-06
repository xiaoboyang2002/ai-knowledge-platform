import { createRouter, createWebHistory } from 'vue-router'
import ChatView from './views/ChatView.vue'
import LoginView from './views/LoginView.vue'
import AdminLayout from './layouts/AdminLayout.vue'
import DocumentsView from './views/admin/DocumentsView.vue'
import UsersView from './views/admin/UsersView.vue'
import RolesView from './views/admin/RolesView.vue'
import DocumentDetailView from './views/DocumentDetailView.vue'
import { getToken, hasStoredPermission } from './auth-session'

function adminHome(): string {
  if (hasStoredPermission('document:write')) return '/admin/documents'
  if (hasStoredPermission('user:write')) return '/admin/users'
  if (hasStoredPermission('role:write')) return '/admin/roles'
  return '/chat'
}

const router = createRouter({
  history: createWebHistory(),
  scrollBehavior: () => ({ top: 0 }),
  routes: [
    { path: '/', redirect: '/chat' },
    { path: '/login', name: 'login', component: LoginView, meta: { public: true } },
    { path: '/chat', name: 'chat', component: ChatView },
    {
      path: '/documents/:id',
      name: 'document-detail',
      component: DocumentDetailView,
      meta: { title: '文档详情', permission: 'document:read' },
    },
    {
      path: '/admin',
      component: AdminLayout,
      children: [
        { path: '', redirect: () => adminHome() },
        {
          path: 'documents',
          name: 'admin-documents',
          component: DocumentsView,
          meta: { title: '文档管理', permission: 'document:write' },
        },
        {
          path: 'users',
          name: 'admin-users',
          component: UsersView,
          meta: { title: '用户管理', permission: 'user:write' },
        },
        {
          path: 'roles',
          name: 'admin-roles',
          component: RolesView,
          meta: { title: '角色权限', permission: 'role:write' },
        },
      ],
    },
    { path: '/:pathMatch(.*)*', redirect: '/chat' },
  ],
})

router.beforeEach((to) => {
  const loggedIn = Boolean(getToken())
  if (!to.meta.public && !loggedIn) {
    return { path: '/login', query: { redirect: to.fullPath } }
  }
  if (to.path === '/login' && loggedIn) return '/chat'
  if (to.meta.permission && !hasStoredPermission(to.meta.permission)) {
    return { path: '/chat' }
  }
})

export default router
