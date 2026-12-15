import { useMemo } from 'react'
import { useDoc, useTable } from '../data/useTable'
import { Badge, Card, ErrorNote, Note, SectionTitle, Skeleton, Tile } from '../components/ui'
import { Chart } from '../components/Chart'
import { DataTable, type Col } from '../components/DataTable'
import { inrFull, inrShort } from '../data/format'
import type { Row } from '../data/types'

interface OppDoc {
  summary: { opportunity_value_inr: number; working_capital_released_inr: Record<string, number>; note: string }
}

interface InvFcDoc {
  columns: string[]
  rows: unknown[][]
  backtest: { month: string; predicted_closing_value_inr: number; actual_closing_value_inr: number }[]
}

/** Milestones are drawn from published figures only; anything with no published actual says so. */
export function Milestones() {
  const opp = useDoc<OppDoc>('insight_opportunity.json')
  const inv = useDoc<InvFcDoc>('insight_inventory_forecast.json')
  const init = useTable('initiatives.json')

  const wc = opp.data?.summary.working_capital_released_inr ?? {}

  const milestones: Row[] = useMemo(
    () => [
      {
        milestone: 'POC (3 months)',
        window: 'Oct-Dec 2025',
        predicted_inr: wc['3m'] ?? null,
        actual_inr: null,
        actual_basis: 'Backtested month-end inventory published for Oct-Dec 2025; realised release needs HZL confirmation*',
        status: 'Measured by backtest',
      },
      {
        milestone: 'Integration (1 month)',
        window: '1 month from go-live',
        predicted_inr: null,
        actual_inr: null,
        actual_basis: 'Integration plan in docs/OPERATIONS.md. Simulated - not connected.',
        status: 'Planned',
      },
      { milestone: 'Q1', window: 'Apr-Jun', predicted_inr: wc['3m'] ?? null, actual_inr: null, actual_basis: 'Awaiting HZL actuals', status: 'Forecast' },
      { milestone: 'Q2', window: 'Jul-Sep', predicted_inr: wc['6m'] ?? null, actual_inr: null, actual_basis: 'Awaiting HZL actuals', status: 'Forecast' },
      { milestone: 'Q3', window: 'Oct-Dec', predicted_inr: wc['6m'] ?? null, actual_inr: null, actual_basis: 'Awaiting HZL actuals', status: 'Forecast' },
      { milestone: 'Q4', window: 'Jan-Mar', predicted_inr: wc['12m'] ?? null, actual_inr: null, actual_basis: 'Awaiting HZL actuals', status: 'Forecast' },
      { milestone: 'Year 1', window: '12 months', predicted_inr: wc['12m'] ?? null, actual_inr: null, actual_basis: 'Awaiting HZL actuals', status: 'Forecast' },
    ],
    [wc],
  )

  if (opp.error) return <ErrorNote message={opp.error} />
  if (opp.loading || inv.loading) return <Skeleton rows={4} />

  const bt = inv.data?.backtest ?? []
  let cp = 0
  let ca = 0
  const cum = bt.map((b) => {
    cp += b.predicted_closing_value_inr
    ca += b.actual_closing_value_inr
    return { month: b.month, predicted: cp, actual: ca }
  })

  const cols: Col[] = [
    { key: 'milestone', label: 'Milestone' },
    { key: 'window', label: 'Window' },
    { key: 'predicted_inr', label: 'Predicted release', align: 'right', format: (v) => (v === null ? 'Not published' : inrShort(Number(v))), title: (v) => (v === null ? undefined : inrFull(Number(v))) },
    { key: 'actual_inr', label: 'Actual', align: 'right', format: (v) => (v === null ? 'Awaiting HZL' : inrShort(Number(v))) },
    { key: 'status', label: 'Status', tone: (v) => (String(v) === 'Planned' ? 'warn' : undefined) },
    { key: 'actual_basis', label: 'Basis' },
  ]

  const initCols: Col[] = [
    { key: 'initiative_id', label: 'Initiative' },
    { key: 'initiative_name', label: 'Name' },
    { key: 'effective_date', label: 'Effective' },
    { key: 'material_id', label: 'Material' },
    { key: 'effect', label: 'Effect' },
    { key: 'inventory_value_impact_inr', label: 'Inventory impact', align: 'right', format: (v) => inrShort(Number(v ?? 0)), title: (v) => inrFull(Number(v ?? 0)), tone: (v) => (Number(v ?? 0) < 0 ? 'good' : 'warn') },
  ]

  return (
    <div className="space-y-6">
      <SectionTitle
        title="Milestones"
        sub="POC at three months, integration at one month, the four quarters and year one. Predicted figures come from the published working-capital release; actuals are shown only where a published actual exists."
        right={<Badge tone="warn">Simulated - not connected</Badge>}
      />

      <div className="grid gap-4 grid-cols-1 sm:grid-cols-3">
        <Tile label="Predicted release, 3 months" value={inrShort(wc['3m'] ?? 0)} title={inrFull(wc['3m'] ?? 0)} />
        <Tile label="Predicted release, 6 months" value={inrShort(wc['6m'] ?? 0)} title={inrFull(wc['6m'] ?? 0)} />
        <Tile label="Predicted release, 12 months" value={inrShort(wc['12m'] ?? 0)} title={inrFull(wc['12m'] ?? 0)} tone="accent" />
      </div>

      <Card>
        <SectionTitle
          title="Cumulative predicted versus actual, Oct-Dec 2025"
          sub="Cumulative month-end inventory value from the inventory-forecast backtest - the only window where an actual is published."
          right={<Badge tone="info">Backtest</Badge>}
        />
        {cum.length === 0 ? (
          <Note>No backtest published.</Note>
        ) : (
          <Chart
            ariaLabel="Cumulative predicted versus actual inventory value"
            height={300}
            option={{
              tooltip: { trigger: 'axis', valueFormatter: (v: number) => inrFull(v) },
              legend: { top: 0 },
              xAxis: { type: 'category', data: cum.map((c) => c.month) },
              yAxis: { type: 'value', axisLabel: { formatter: (v: number) => inrShort(v) } },
              series: [
                { name: 'Cumulative predicted', type: 'line', data: cum.map((c) => c.predicted) },
                { name: 'Cumulative actual', type: 'line', data: cum.map((c) => c.actual) },
              ],
            }}
          />
        )}
      </Card>

      <Card className="p-0">
        <div className="p-4 pb-0">
          <SectionTitle title="Milestone plan" />
        </div>
        <DataTable cols={cols} rows={milestones} csvName="milestones" />
      </Card>

      <Card className="p-0">
        <div className="p-4 pb-0">
          <SectionTitle title="Listed initiatives" sub="Initiatives that the variable-pay statement is reported net of." />
        </div>
        <DataTable cols={initCols} rows={init.rows ?? []} csvName="initiatives" pageSize={10} />
      </Card>

      <Note>{opp.data?.summary.note}</Note>
    </div>
  )
}
