<script setup lang="ts">
import { ref } from 'vue'
import { use } from 'echarts/core'
import { RadarChart } from 'echarts/charts'
import { RadarComponent } from 'echarts/components'
import type { Dimension } from '../../types/platform'
import { useSvgChart } from '../../composables/useSvgChart'

use([RadarChart, RadarComponent])
const props = defineProps<{ dimensions: Dimension[] }>()
const host = ref<HTMLDivElement>()
useSvgChart(host, () => ({
  radar: {
    center: ['50%', '54%'], radius: '66%', splitNumber: 4, axisNameGap: 14,
    axisName: { fontSize: 12, color: '#475569', lineHeight: 17 },
    indicator: props.dimensions.map(d => ({ name: d.name + '\n' + (d.score ?? '未计'), max: 100 })),
    axisLine: { lineStyle: { color: '#e3e6f5' } },
    splitLine: { lineStyle: { color: '#dfe4f6' } },
    splitArea: { areaStyle: { color: ['#fcfcff','#f6f7ff'] } },
  },
  series: [{
    type: 'radar', silent: true,
    data: [{ value: props.dimensions.map(d => d.score ?? 0) }],
    symbol: 'circle', symbolSize: 6, itemStyle: { color: '#4F46E5' },
    lineStyle: { width: 2, color: '#4F46E5' }, areaStyle: { color: 'rgba(79,70,229,.23)' },
  }],
}))
</script>

<template>
  <div ref="host" class="radar" role="img" :aria-label="dimensions.map(d => d.name + (d.score ?? '未计分')).join('，')"></div>
</template>

<style scoped>
.radar { width: 100%; height: 258px; }
@media (max-width: 390px) { .radar { height: 220px; } }
</style>
