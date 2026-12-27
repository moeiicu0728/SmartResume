<script setup lang="ts">
import { computed, defineAsyncComponent, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { Activity, ArrowUpRight, BrainCircuit, Check, CircleAlert, CircleCheck, CircleQuestionMark,
  Copy, Database, Gauge, LoaderCircle, RefreshCw, Server, ShieldCheck, X } from '@lucide/vue'
import { ElSwitch } from 'element-plus'
import 'element-plus/es/components/switch/style/css'
import { version } from '../../package.json'
import { useStatusStore } from '../stores/status'

const TimingChart = defineAsyncComponent(() => import('./TimingChart.vue'))
const store = useStatusStore()
const auto = ref(true)
const help = ref<HTMLDialogElement>()
const copyLabel = ref('复制检测编号')
const services = computed(() => [
  { name: '业务接口', tech: 'Spring Boot', icon: Server, probe: store.api, color: '#4674f5' },
  { name: 'AI 服务', tech: 'FastAPI', icon: BrainCircuit, probe: store.ai, color: '#8b67e9' },
  { name: '数据库', tech: 'MySQL', icon: Database, probe: store.database, color: '#18b39d' },
])
const bars = computed(() => services.value.map(s => ({
  name: s.name, color: s.color, ms: s.probe?.durationMs,
})))
const heading = computed(() => {
  if (!store.checkedAt) return '正在检测服务'
  if (store.count === 3) return '所有服务运行正常'
  if (services.value.every(s => !s.probe)) return '暂时无法连接业务接口'
  return '部分服务未通过检测'
})
const time = computed(() => store.checkedAt?.toLocaleTimeString('zh-CN', { hour12: false }))
let interval: number | undefined
let copyTimer: number | undefined

function schedule() {
  window.clearInterval(interval)
  if (auto.value) {
    interval = window.setInterval(() => {
      if (!document.hidden) void store.refresh()
    }, 30_000)
  }
}
async function copyId() {
  try {
    await navigator.clipboard.writeText(store.traceId)
    copyLabel.value = '已复制'
  } catch {
    copyLabel.value = '请手动选择编号'
  }
  window.clearTimeout(copyTimer)
  copyTimer = window.setTimeout(() => { copyLabel.value = '复制检测编号' }, 2500)
}

watch(auto, schedule)
onMounted(() => {
  void store.refresh()
  schedule()
})
onBeforeUnmount(() => {
  window.clearInterval(interval)
  window.clearTimeout(copyTimer)
})
</script>

<template>
  <header class="site-header">
    <div class="wrap flex items-center justify-between">
      <RouterLink to="/" class="brand flex items-center" aria-label="回到智历首页">
        <img src="/mark.svg" width="37" height="37" alt="" />
        <strong>智历</strong><span>SmartResume</span>
      </RouterLink>
      <button class="help flex items-center gap-2" @click="help?.showModal()">
        <CircleQuestionMark :size="17" /> 检测说明
      </button>
    </div>
  </header>
  <main class="wrap">
    <div class="toolbar flex items-center justify-between gap-4">
      <h1>系统状态</h1>
      <div class="controls flex items-center">
        <label for="auto">自动检测<span> · 30 秒</span></label>
        <ElSwitch id="auto" v-model="auto" aria-label="每 30 秒自动检测" size="small" />
        <button class="primary flex items-center justify-center gap-2" :disabled="store.loading"
          @click="store.refresh()">
          <RefreshCw :size="15" :class="{ spinner: store.loading }" />
          {{ store.loading ? '检测中' : '重新检测' }}
        </button>
      </div>
    </div>
    <section class="hero" aria-live="polite" :aria-busy="store.loading">
      <div class="summary flex items-center">
        <div class="signal" :class="{ warn: store.count < 3 && store.checkedAt, waiting: !store.checkedAt }">
          <LoaderCircle v-if="!store.checkedAt" class="spinner" />
          <CircleCheck v-else-if="store.count === 3" />
          <CircleAlert v-else />
        </div>
        <div>
          <h2>{{ heading }}</h2>
          <p v-if="time">已通过 {{ store.count }} / 3 项检测<span class="split">|</span>上次检测 {{ time }}</p>
          <p v-else>正在连接业务接口与内部服务…</p>
        </div>
      </div>
      <img class="art" src="/system.svg" alt="" />
    </section>

    <div class="panels grid">
      <section class="panel">
        <div class="panel-title flex items-center gap-2.5"><Activity :size="20" /><h2>服务明细</h2></div>
        <ul>
          <li v-for="service in services" :key="service.name" class="service flex items-center">
            <div class="service-icon" :style="{ color: service.color }"><component :is="service.icon" :size="22" /></div>
            <div class="flex-1"><h3>{{ service.name }}</h3><p>{{ service.tech }}</p></div>
            <span class="latency">{{ service.probe ? service.probe.durationMs + ' ms' : '—' }}</span>
            <span class="pill" :class="!service.probe ? 'unknown' : service.probe.up ? 'up' : 'down'">
              {{ !store.checkedAt ? '检测中' : !service.probe ? '未测得' : service.probe.up ? '正常' : '异常' }}
            </span>
          </li>
        </ul>
      </section>
      <section class="panel">
        <div class="panel-title flex items-center gap-2.5">
          <Gauge :size="20" /><h2>响应耗时</h2><span class="ml-auto">单位 · ms</span>
        </div>
        <TimingChart v-if="services.some(s => s.probe)" :items="bars" />
        <div v-else class="empty">{{ store.loading ? '读取数据中…' : '本次未测得响应时间' }}</div>
      </section>
    </div>
    <div class="note flex items-center gap-2"><ShieldCheck :size="16" />
      仅检测服务连通性，不发送简历或调用大模型。
    </div>
    <footer class="flex items-center justify-between">
      <span>SmartResume <span class="version">v{{ version }}</span></span>
      <div v-if="store.traceId" class="trace flex items-center gap-2">
        <span>检测编号</span><code>{{ store.traceId }}</code>
        <button class="flex items-center" :aria-label="copyLabel" :title="copyLabel" @click="copyId">
          <Copy v-if="copyLabel === '复制检测编号'" :size="14" />
          <template v-else><Check :size="14" />{{ copyLabel }}</template>
        </button>
      </div>
    </footer>
  </main>

  <dialog ref="help" aria-labelledby="help-title" @click.self="help?.close()">
    <div class="dialog-content">
      <div class="flex items-center justify-between">
        <h2 id="help-title">检测说明</h2>
        <button class="p-1" aria-label="关闭" @click="help?.close()"><X :size="20" /></button>
      </div>
      <p>业务接口耗时是浏览器访问 Spring Boot 存活接口的往返时间。AI 服务与数据库耗时由 Spring Boot 分别计时，包括内部认证请求和数据库结构版本查询。</p>
      <p>“异常”表示服务未通过检测。“未测得”表示缺少有效响应，请检查服务启动状态和代理配置后重新检测。0 ms 表示耗时不足 1 毫秒。</p>
      <p>自动检测仅在页面可见时进行。检测编号可用于在服务日志中定位本次依赖检查。</p>
      <button class="primary inline-flex items-center gap-2" @click="help?.close()">知道了 <ArrowUpRight :size="15" /></button>
    </div>
  </dialog>
</template>

<style scoped src="../styles/status.css"></style>
