import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  server: {
    port: 5173,
    proxy: {
      // 更具体的 admin 路由必须放在 /api 之前
      '/api/auth': { target: 'http://127.0.0.1:8200', changeOrigin: true },
      '/api/users': { target: 'http://127.0.0.1:8200', changeOrigin: true },
      '/api/roles': { target: 'http://127.0.0.1:8200', changeOrigin: true },
      '/api/permissions': { target: 'http://127.0.0.1:8200', changeOrigin: true },
      '/api/documents': { target: 'http://127.0.0.1:8200', changeOrigin: true },
      '/api': {
        target: 'http://127.0.0.1:8100',
        changeOrigin: true,
      },
    },
  },
})
