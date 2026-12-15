import { useMemo, useState } from 'react'
import { useApp } from '../app/state'
import { useDoc, useTable } from '../data/useTable'
import { applyFilters, shutdownWindows } from '../data/selectors'
import { Badge, Card, ErrorNote, Note, SectionTitle, Skeleton, Tile } from '../components/ui'
import { Chart, shutdownMarkArea } from '../components/Chart'
import { DataTable, type Col } from '../components/DataTable'
import { num, pct, qty } from '../data/format'
import type { Row } from '../data/types'

interface BacktestDoc {
  BACKTEST: string
  experiment: Record<string, unknown>
  overall: Record<string, { mae: number; wape: number; bias: number; n: number }>
  wape_horizon: Record<string, number | { model?: number }>
  final_overall?: { wape: number }
  by_type: Record<string, Record<string, { wape: number; mae: number; bias: number; monthly_wape?: number }>>
  by_xyz: Record<string, unknown>
  by_shutdown_day: Record<string, unknown>
}

interface AdjDoc {
  rule: string
  backtest_summary: { overall_and_by_type: Record<string, { wape_original: number; wape_adjusted: number; corrections_applied: number; gain_qty: number; series_months: number }> }
  corrections_2026: { series_id: string; month: string; factor: number }[]
  columns: string[]
  rows: unknown[][]
}

export function Forecast() {
  const { filters, manifest } = useApp()
  const fc = useTable('forecast.json')
  const bt = useDoc<BacktestDoc>('forecast_backtest.json')
  const adj = useDoc<AdjDoc>('forecast_adjustment.json')
  const adjT = useTable('forecast_adjustment.json')
  const sd = useTable('shutdowns.json')
  const mats = useTable('materials.json')
  const [sel, setSel] = useState<string>('')

  const matIds = useMemo(() => {
    if (!mats.rows) return null
    return applyFilters(mats.rows, filters).map((r) => String(r.material_id))
  }, [mats.rows, filters])

  const chosen = sel || matIds?.[0] || ''

  const series = useMemo(() => {
    if (!fc.rows || !chosen) return []
    return fc.rows.filter((r) => String(r.material_id) === chosen).sort((a, b) => String(a.ds).localeCompare(String(b.ds)))
  }, [fc.rows, chosen])

  const bands = useMemo(() => {
    const w = shutdownWindows(sd.rows ?? [])
    return w.filter(([a]) => a >= '2026-01-01').map(([from, to]) => ({ from, to, label: 'Planned shutdown' }))
  }, [sd.rows])

  const uom = String(series[0]?.uom ?? '')
  const demandType = String(series[0]?.demand_type ?? '')
  const method = String(series[0]?.method ?? '')


  const ex = (manifest?.forecast ?? {}) as Record<string, unknown>
  const overall = bt.data?.overall ?? {}
  const byType = bt.data?.by_type ?? {}
  const wapeH = bt.data?.wape_horizon ?? {}
  const adjSum = adj.data?.backtest_summary.overall_and_by_type ?? {}

  const adjRows = useMemo(() => {
    const rows = adjT.rows ?? []
    return chosen ? rows.filter((r) => String(r.material_id) === chosen) : rows
  }, [adjT.rows, chosen])

  const adjCols: Col[] = [
    { key: 'phase', label: 'Phase' },
    { key: 'month', label: 'Month' },
    { key: 'demand_type', label: 'Demand type' },
    { key: 'original_qty', label: 'Original', align: 'right', format: (v, r) => qty(Number(v ?? 0), String(r.uom ?? '')) },
    { key: 'actual_qty', label: 'Actual', align: 'right', format: (v, r) => (v === null || v === undefined ? '--' : qty(Number(v), String(r.uom ?? ''))) },
    { key: 'deviation_pct', label: 'Deviation', align: 'right', format: (v) => (v === null || v === undefined ? '--' : pct(Number(v) * 100)) },
    { key: 'applied', label: 'Correction applied', format: (v) => (v ? 'Yes' : 'No'), tone: (v) => (v ? 'warn' : undefined) },
    { key: 'correction_factor', label: 'Factor', align: 'right', format: (v) => num(Number(v ?? 1), 3) },
    { key: 'adjusted_qty', label: 'Adjusted', align: 'right', format: (v, r) => qty(Number(v ?? 0), String(r.uom ?? '')) },
    { key: 'gain_qty', label: 'Gain', align: 'right', format: (v, r) => qty(Number(v ?? 0), String(r.uom ?? '')) },
  ]

  const btRows: Row[] = Object.entries(byType).flatMap(([t, models]) =>
    Object.entries(models).map(([m, v]) => ({ demand_type: t, model: m, wape: v.wape, mae: v.mae, bias: v.bias, monthly_wape: v.monthly_wape ?? null })),
  )

  const btCols: Col[] = [
    { key: 'demand_type', label: 'Demand type' },
    { key: 'model', label: 'Method' },
    { key: 'wape', label: 'WAPE', align: 'right', format: (v) => pct(Number(v ?? 0) * 100, 2) },
    { key: 'mae', label: 'MAE (qty/day)', align: 'right', format: (v) => num(Number(v ?? 0), 2) },
    { key: 'bias', label: 'Bias', align: 'right', format: (v) => pct(Number(v ?? 0) * 100, 2) },
    { key: 'monthly_wape', label: 'Monthly WAPE', align: 'right', format: (v) => (v === null ? '--' : pct(Number(v) * 100, 2)) },
  ]

  if (fc.error) return <ErrorNote message={fc.error} />
  if (fc.loading || mats.loading) return <Skeleton rows={5} />

  return (
    <div className="space-y-6">
      <SectionTitle
        title="Demand forecast 2026"
        sub="Daily net consumption per material and plant, horizon 365 days (01 Jan 2026 to 31 Dec 2026). Shaded bands are planned 2026 shutdown days. Forecast bounds are never added together."
        right={<Badge tone="info">Prediction</Badge>}
      />

      <div className="grid gap-4 grid-cols-1 sm:grid-cols-2 lg:grid-cols-4">
        <Tile label="Best model" value={String(ex.bestModel ?? '--')} sub={`Preset ${String(ex.preset ?? '--')}, engine ${String(ex.engine ?? '--')}`} />
        <Tile label="Validation RMSE" value={num(Number(ex.validationRmse ?? 0), 2)} sub="Primary metric, training validation" />
        <Tile label="Prediction length" value={String(ex.predictionLength ?? '--')} unit="days" sub="Covariates used: yes" />
        <Tile label="Forecast WAPE (published)" value={pct((bt.data?.final_overall?.wape ?? overall.model?.wape ?? 0) * 100, 2)} sub={`model alone ${pct((overall.model?.wape ?? 0) * 100, 2)} · naive ${pct((overall.naive?.wape ?? 0) * 100, 2)}`} tone="good" />
      </div>

      <Card>
        <SectionTitle
          title="Forecast with P10-P90 band"
          sub={`Material ${chosen || '--'}${demandType ? ` · demand type ${demandType} · method ${method}` : ''}`}
          right={
            <select className="ctl min-w-[12rem]" aria-label="Choose material" value={chosen} onChange={(e) => setSel(e.target.value)}>
              {(matIds ?? []).map((m) => (
                <option key={m} value={m}>
                  {m}
                </option>
              ))}
            </select>
          }
        />
        {series.length === 0 ? (
          <Note>No forecast series for this material - obsolete, non-moving and no-movement items forecast zero plus planned requirements, and are still listed.</Note>
        ) : (
          <Chart
            ariaLabel="Daily forecast with P10 to P90 band"
            height={320}
            option={{
              tooltip: { trigger: 'axis' },
              legend: { data: ['P10', 'P90 band', 'Forecast (adjusted)', 'Model mean'], top: 0 },
              xAxis: { type: 'category', data: series.map((r) => String(r.ds)) },
              yAxis: { type: 'value', name: uom },
              series: [
                { name: 'P10', type: 'line', stack: 'band', showSymbol: false, lineStyle: { opacity: 0 }, areaStyle: { color: 'transparent' }, data: series.map((r) => Number(r.adj_p10 ?? 0)) },
                {
                  name: 'P90 band',
                  type: 'line',
                  stack: 'band',
                  showSymbol: false,
                  lineStyle: { opacity: 0 },
                  areaStyle: { opacity: 0.16 },
                  data: series.map((r) => Math.max(0, Number(r.adj_p90 ?? 0) - Number(r.adj_p10 ?? 0))),
                },
                {
                  name: 'Forecast (adjusted)',
                  type: 'line',
                  showSymbol: false,
                  data: series.map((r) => Number(r.adjusted ?? 0)),
                  markArea: shutdownMarkArea(bands),
                },
                { name: 'Model mean', type: 'line', showSymbol: false, lineStyle: { type: 'dashed' }, data: series.map((r) => Number(r.model_mean ?? 0)) },
              ],
            }}
          />
        )}
        <Note>
          Band is the P10-P90 interval of the adjusted forecast, in {uom || 'the material unit'}. Horizon: 2026-01-01 to 2026-12-31.
          Shaded areas are planned 2026 shutdown days.
        </Note>
      </Card>

      <Card className="p-0">
        <div className="p-4 pb-0">
          <SectionTitle
            title="Backtest by demand type and method"
            sub="Held-out backtest against naive, seasonal naive, average rate, Croston SBA and base plus planned maintenance. The published forecast uses the winning method per demand type."
            right={<Badge tone="info">Backtest</Badge>}
          />
        </div>
        <DataTable cols={btCols} rows={btRows} csvName="forecast_backtest_by_type" pageSize={20} />
      </Card>

      <Card>
        <SectionTitle title="WAPE by horizon" right={<Badge tone="info">Backtest</Badge>} />
        <div className="grid gap-4 sm:grid-cols-3">
          {Object.entries(wapeH).map(([k, v]) => (
            <Tile key={k} label={`WAPE ${k} days`} value={pct(Number(typeof v === 'object' ? v.model : v) * 100, 2)} sub="Model, lower is better" />
          ))}
        </div>
      </Card>

      <Card className="p-0">
        <div className="p-4 pb-0">
          <SectionTitle
            title="Oct-Dec 2025 deviation correction"
            sub={adj.data?.rule ?? 'A month is corrected when the prior month deviated by more than 20%.'}
            right={<Badge tone="info">Backtest, prior data only</Badge>}
          />
          <div className="grid gap-4 sm:grid-cols-3 mb-4">
            {Object.entries(adjSum).slice(0, 3).map(([k, v]) => (
              <Tile
                key={k}
                label={`WAPE ${k}`}
                value={`${pct(v.wape_original * 100, 2)} → ${pct(v.wape_adjusted * 100, 2)}`}
                sub={`${v.corrections_applied} corrections over ${v.series_months} series-months`}
                tone={v.wape_adjusted < v.wape_original ? 'good' : 'warn'}
              />
            ))}
          </div>
        </div>
        <DataTable cols={adjCols} rows={adjRows} csvName="forecast_adjustment" pageSize={15} />
        <div className="p-4 text-xs text-faint">
          2026 corrections listed in the published file: {adj.data?.corrections_2026.length ?? 0}. The adjusted series feeds the requirement forecast,
          the inventory forecast and PR advice; both original and adjusted are published.
        </div>
      </Card>
    </div>
  )
}
