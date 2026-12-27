import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import { router } from './router'
import { useWorkspace } from './stores/workspace'
import './style.css'

async function start() {
  const app = createApp(App)
  const pinia = createPinia()
  app.use(pinia)
  await useWorkspace(pinia).init()
  app.use(router)
  await router.isReady()
  app.mount('#app')
}
start().catch(() => {
  const root = document.getElementById('app')
  if (root) root.textContent = '工作区加载失败，请确认浏览器允许使用标签页存储，再刷新页面。'
})
