import { onBeforeUnmount, onMounted, type Ref, watch } from 'vue'
import { init, use, type ECharts, type EChartsCoreOption } from 'echarts/core'
import { SVGRenderer } from 'echarts/renderers'

use([SVGRenderer])

export function useSvgChart(host: Ref<HTMLDivElement | undefined>, option: () => EChartsCoreOption) {
  let chart: ECharts | undefined
  let observer: ResizeObserver | undefined
  function draw() {
    if (!host.value?.clientWidth || !host.value.clientHeight) return
    chart ??= init(host.value, undefined, { renderer: 'svg' })
    chart.setOption({ animation: false, ...option() }, { notMerge: true })
  }
  onMounted(() => {
    draw()
    observer = new ResizeObserver(() => {
      if (chart) chart.resize()
      else draw()
    })
    observer.observe(host.value!)
  })
  watch(option, draw)
  onBeforeUnmount(() => {
    observer?.disconnect()
    chart?.dispose()
  })
}
