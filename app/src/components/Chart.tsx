import ReactECharts from 'echarts-for-react'
import { useApp } from '../app/state'

const PALETTE = ['--chart-1', '--chart-2', '--chart-3', '--chart-4', '--chart-5', '--chart-6']

function cssVar(name: string): string {
  if (typeof window === 'undefined') return '#2f5bd7'
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || '#2f5bd7'
}

export interface Band {
  from: string
  to: string
  label?: string
}

export function Chart({
  option,
  height = 300,
  ariaLabel,
}: {
  option: Record<string, unknown>
  height?: number
  ariaLabel: string
}) {
  const { theme } = useApp()
  const fg = cssVar('--fg')
  const muted = cssVar('--muted')
  const line = cssVar('--line')
  const merged: Record<string, unknown> = {
    color: PALETTE.map(cssVar),
    backgroundColor: 'transparent',
    textStyle: { fontFamily: 'Inter, system-ui, sans-serif', color: fg, fontSize: 12 },
    grid: { left: 56, right: 20, top: 32, bottom: 40, containLabel: true },
    tooltip: { trigger: 'axis', confine: true },
    legend: { textStyle: { color: muted, fontSize: 12 }, top: 0 },
    ...option,
  }
  const axisDefaults = {
    axisLine: { lineStyle: { color: line } },
    axisLabel: { color: muted, fontSize: 11 },
    splitLine: { lineStyle: { color: line, type: 'dashed' as const } },
  }
  const applyAxis = (a: unknown) =>
    Array.isArray(a) ? a.map((x) => ({ ...axisDefaults, ...(x as object) })) : { ...axisDefaults, ...(a as object) }
  if (merged.xAxis) merged.xAxis = applyAxis(merged.xAxis)
  if (merged.yAxis) merged.yAxis = applyAxis(merged.yAxis)

  return (
    <div role="img" aria-label={ariaLabel}>
      <ReactECharts
        key={theme}
        option={merged}
        style={{ height, width: '100%' }}
        notMerge
        opts={{ renderer: 'canvas' }}
      />
    </div>
  )
}

/** markArea series that shades shutdown windows on a time/category axis. */
export function shutdownMarkArea(bands: Band[]) {
  if (!bands.length) return undefined
  return {
    silent: true,
    itemStyle: { color: cssVar('--warn'), opacity: 0.12 },
    data: bands.map((b) => [{ xAxis: b.from, name: b.label ?? 'Shutdown' }, { xAxis: b.to }]),
  }
}
