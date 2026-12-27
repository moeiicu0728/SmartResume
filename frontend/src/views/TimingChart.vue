<script setup lang="ts">
import { ref, onMounted, onBeforeUnmount, watch } from 'vue'
import { init, use, type ECharts } from 'echarts/core'
import { BarChart } from 'echarts/charts'
import { GridComponent } from 'echarts/components'
import { SVGRenderer } from 'echarts/renderers'

use([BarChart, GridComponent, SVGRenderer])

const props = defineProps<{ items: { name: string; color: string; ms?: number }[] }>()
const host = ref<HTMLDivElement>()
let chart: ECharts | undefined
let observer: ResizeObserver | undefined

function draw() {
  const max = Math.max(1, ...props.items.map(p => p.ms ?? 0))
  const interval = Math.ceil(max / 3)
  chart?.setOption({
    animation: false,
    grid: { left: 42, right: 12, top: 28, bottom: 34 },
    xAxis: {
      type: 'category',
      data: props.items.map(p => p.name),
      axisLabel: { color: '#586882', fontSize: 12, margin: 13, interval: 0 },
      axisLine: { lineStyle: { color: '#e4eaf4' } },
      axisTick: { show: false },
    },
    yAxis: {
      type: 'value',
      interval,
      max: interval * 3,
      axisLabel: { color: '#7e8a9f', fontSize: 11 },
      splitLine: { lineStyle: { color: '#e4eaf4', type: 'dashed' } },
    },
    series: [{
      type: 'bar',
      barMaxWidth: 38,
      label: { show: true, position: 'top', fontSize: 13, color: '#364560', fontWeight: 600 },
      data: props.items.map(p => ({
        value: p.ms ?? null,
        itemStyle: { color: p.color, borderRadius: [6, 6, 0, 0] },
      })),
    }],
  })
}

onMounted(() => {
  chart = init(host.value!, undefined, { renderer: 'svg' })
  observer = new ResizeObserver(() => chart?.resize())
  observer.observe(host.value!)
  draw()
})
watch(() => props.items, draw)
onBeforeUnmount(() => {
  observer?.disconnect()
  chart?.dispose()
})
</script>

<template>
  <div ref="host" class="timing" role="img"
    :aria-label="items.map(p => p.name + (p.ms == null ? '未测得' : p.ms + ' 毫秒')).join('，')" />
</template>
