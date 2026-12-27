import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { checkReady, checkLive, type Probe } from '../services/health'

export const useStatusStore = defineStore('status', () => {
  const loading = ref(false)
  const checkedAt = ref<Date>()
  const traceId = ref('')
  const api = ref<Probe>()
  const database = ref<Probe>()
  const ai = ref<Probe>()
  const count = computed(() => [api.value, database.value, ai.value].filter(p => p?.up).length)

  async function refresh() {
    if (loading.value) return
    loading.value = true
    try {
      const [live, ready] = await Promise.allSettled([checkLive(), checkReady()])
      const report = ready.status === 'fulfilled' ? ready.value : undefined
      api.value = live.status === 'fulfilled' ? live.value : undefined
      database.value = report?.database
      ai.value = report?.ai
      traceId.value = report?.traceId ?? ''
      checkedAt.value = new Date()
    } finally {
      loading.value = false
    }
  }

  return { loading, checkedAt, traceId, api, database, ai, count, refresh }
})
