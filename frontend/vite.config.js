import { defineConfig, loadEnv } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, '../', '')
  return {
    plugins: [vue()],
    envDir: '../',
    server: {
      port: parseInt(env.FRONTEND_PORT) || 5173,
      allowedHosts: ['.trycloudflare.com'],
      proxy: {
        '/api': {
          target: `http://localhost:${env.BACKEND_PORT || 8010}`,
          changeOrigin: true,
          rewrite: (path) => path.replace(/^\/api/, ''),
        },
      },
    },
  }
})
