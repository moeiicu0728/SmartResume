<script setup lang="ts">
import { ref } from 'vue'
import { use } from 'echarts/core'
import { LineChart } from 'echarts/charts'
import { GridComponent, TooltipComponent } from 'echarts/components'
import { useSvgChart } from '../../composables/useSvgChart'
import type { AdminData } from '../../types/platform'

use([GridComponent, LineChart, TooltipComponent])
const props = defineProps<{ items: AdminData['visits'] }>()
const host = ref<HTMLDivElement>()
useSvgChart(host, () => ({
  color: ['#4F46E5', '#11a786'],
  grid: { left: 38, top: 14, right: 23, bottom: 32 },
  xAxis: { type: 'category', boundaryGap: false, data: props.items.map(item => item.date),
    axisTick: { show: false }, axisLabel: { color: '#64748B', margin: 14, hideOverlap: true },
    axisLine: { lineStyle: { color: '#e2e8f0' } } },
  yAxis: { type: 'value', axisLabel: { color: '#64748B', margin: 12 },
    splitNumber: 4, splitLine: { lineStyle: { type: 'dashed', color: '#e7ebf3' } } },
  tooltip: { trigger: 'axis', confine: true, renderMode: 'richText' },
  series: (['reports', 'accounts'] as const).map((key,i) => ({
    type: 'line', name: i ? '新增用户' : '分析报告', data: props.items.map(v => v[key]), smooth: .22,
    symbolSize: 7, showSymbol: false, lineStyle: { width: 2.5 }, areaStyle: { opacity: .05 },
  })),
}))
</script>

<template>
  <div ref="host" class="activity-chart" role="img"
    :aria-label="items.map(item => item.date + ' 新增用户 ' + item.accounts + ' 分析报告 ' + item.reports).join('，')"></div>
</template>

<style scoped>
.activity-chart { height: 254px; width: 100%; }
</style>
