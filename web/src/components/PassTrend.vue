<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
import { init, use, type ECharts } from 'echarts/core'
import { LineChart } from 'echarts/charts'
import { GridComponent, TooltipComponent } from 'echarts/components'
import { SVGRenderer } from 'echarts/renderers'
import type { RunSummary } from '../api/client'

use([LineChart, GridComponent, TooltipComponent, SVGRenderer])
const props = defineProps<{ runs: RunSummary[] }>()
const container = ref<HTMLDivElement>()
let chart: ECharts | undefined
let observer: ResizeObserver | undefined

onMounted(() => {
  if (!container.value) return
  chart = init(container.value, undefined, { renderer: 'svg' })
  chart.setOption({
    animation: false,
    grid: { top: 12, left: 64, right: 34, bottom: 32 },
    tooltip: { trigger: 'axis', valueFormatter: (value: number) => value + '%' },
    xAxis: { type: 'category', data: props.runs.map(run => '#' + run.id), axisTick: { show: false } },
    yAxis: { type: 'value', min: 0, max: 100, interval: 25, axisLabel: { formatter: '{value}%' },
      splitLine: { lineStyle: { color: '#edf0f5' } } },
    series: [{
      type: 'line', name: '通过率', data: props.runs.map(run => run.pass_rate),
      color: '#3264e7', symbol: 'circle', symbolSize: 8, areaStyle: { opacity: 0.07 },
      label: { show: props.runs.length <= 8, formatter: '{c}%', color: '#2455bc' },
    }],
  })
  observer = new ResizeObserver(() => chart?.resize())
  observer.observe(container.value)
})
onUnmounted(() => {
  observer?.disconnect()
  chart?.dispose()
})
</script>

<template>
  <div ref="container" role="img" aria-label="批量运行通过率趋势图" style="height: 186px"></div>
</template>
