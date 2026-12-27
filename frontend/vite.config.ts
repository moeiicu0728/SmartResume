import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import tailwindcss from '@tailwindcss/vite'

const proxy = {
  '/api': {
    target: `http://127.0.0.1:${process.env.SERVER_PORT || 8080}`,
    changeOrigin: true,
  },
}

export default defineConfig({
  plugins: [vue(), tailwindcss()],
  build: { license: { fileName: 'third-party-licenses.txt' } },
  server: {
    host: '127.0.0.1',
    port: Number(process.env.FRONTEND_PORT || 5174),
    strictPort: true,
    proxy,
  },
  preview: { host: '127.0.0.1', proxy },
})
