import { useDoc } from '../data/useTable'
import { Badge, Card, ErrorNote, Note, SectionTitle, Skeleton, Tile, Details } from '../components/ui'
import { Chart } from '../components/Chart'
import { DataTable, type Col } from '../components/DataTable'
import { inrFull, inrShort, pct } from '../data/format'
import type { Row } from '../data/types'

interface Doc {
  columns: string[]
  rows: unknown[][]
  method: string
  backtest: { month: string; predicted_closing_value_inr: number; actual_closing_value_inr: number; abs_pct_error: number }[]
}

export function InventoryForecast() {
  const d = useDoc<Doc>('insight_inventory_forecast.json')
  if (d.error) return <ErrorNote message={d.error} />
  if (d.loading || !d.data) return <Skeleton rows={4} />

  const rows: Row[] = d.data.rows.map((r) => {
    const o: Row = {}
    d.data!.columns.forEach((c, i) => (o[c] = r[i]))
    return o
  })

  const cols: Col[] = [
    { key: 'month', label: 'Month end' },
    { key: 'projected_opening_value_inr', label: 'Opening', align: 'right', format: (v) => inrShort(Number(v ?? 0)), title: (v) => inrFull(Number(v ?? 0)) },
    { key: 'receipts_value_inr', label: 'Receipts', align: 'right', format: (v) => inrShort(Number(v ?? 0)), title: (v) => inrFull(Number(v ?? 0)) },
    { key: 'forecast_consumption_value_inr', label: 'Forecast consumption', align: 'right', format: (v) => inrShort(Number(v ?? 0)), title: (v) => inrFull(Number(v ?? 0)) },
    { key: 'projected_closing_value_inr', label: 'Projected closing', align: 'right', format: (v) => inrShort(Number(v ?? 0)), title: (v) => inrFull(Number(v ?? 0)) },
    { key: 'lines_at_zero', label: 'Lines floored at zero', align: 'right' },
  ]

  const btCols: Col[] = [
    { key: 'month', label: 'Month' },
    { key: 'predicted_closing_value_inr', label: 'Predicted closing', align: 'right', format: (v) => inrShort(Number(v ?? 0)), title: (v) => inrFull(Number(v ?? 0)) },
    { key: 'actual_closing_value_inr', label: 'Actual closing', align: 'right', format: (v) => inrShort(Number(v ?? 0)), title: (v) => inrFull(Number(v ?? 0)) },
    { key: 'abs_pct_error', label: 'Absolute error', align: 'right', format: (v) => pct(Number(v ?? 0) * 100, 2), tone: (v) => (Number(v ?? 0) > 0.1 ? 'warn' : 'good') },
  ]

  const bt = d.data.backtest as unknown as Row[]
  const meanErr = d.data.backtest.length ? d.data.backtest.reduce((a, b) => a + b.abs_pct_error, 0) / d.data.backtest.length : 0

  return (
    <div className="space-y-6">
      <SectionTitle
        title="Inventory forecast"
        sub="Where will inventory value stand at the next three month ends?"
        right={<Badge tone="info">Prediction</Badge>}
      />
      <Details>Projected month-end inventory value for the next three month ends: opening plus receipts less forecast consumption, floored at zero.</Details>

      <div className="grid gap-4 grid-cols-1 sm:grid-cols-3">
        {rows.map((r) => (
          <Tile
            key={String(r.month)}
            label={`Projected closing ${String(r.month)}`}
            value={inrShort(Number(r.projected_closing_value_inr ?? 0))}
            title={inrFull(Number(r.projected_closing_value_inr ?? 0))}
            sub={`${String(r.lines_at_zero)} lines floored at zero`}
          />
        ))}
      </div>

      <Card>
        <SectionTitle title="Opening, receipts, consumption and closing" sub={d.data.method} />
        <Chart
          ariaLabel="Projected inventory value by month"
          height={300}
          option={{
            tooltip: { trigger: 'axis', valueFormatter: (v: number) => inrFull(v) },
            legend: { top: 0 },
            xAxis: { type: 'category', data: rows.map((r) => String(r.month)) },
            yAxis: { type: 'value', axisLabel: { formatter: (v: number) => inrShort(v) } },
            series: [
              { name: 'Receipts', type: 'bar', data: rows.map((r) => Number(r.receipts_value_inr ?? 0)) },
              { name: 'Forecast consumption', type: 'bar', data: rows.map((r) => -Number(r.forecast_consumption_value_inr ?? 0)) },
              { name: 'Projected closing', type: 'line', data: rows.map((r) => Number(r.projected_closing_value_inr ?? 0)) },
            ],
          }}
        />
        <Note>Consumption is drawn negative to show the direction of the movement; the closing line is the published figure.</Note>
      </Card>

      <Card className="p-0">
        <div className="p-4 pb-0">
          <SectionTitle
            title="Backtest, Oct-Dec 2025"
            sub={`Mean absolute error across the three months: ${pct(meanErr * 100, 2)}.`}
            right={<Badge tone="info">Backtest</Badge>}
          />
        </div>
        <DataTable cols={btCols} rows={bt} csvName="inventory_forecast_backtest" />
      </Card>

      <Card className="p-0">
        <div className="p-4 pb-0">
          <SectionTitle title="Projection detail" />
        </div>
        <DataTable cols={cols} rows={rows} csvName="inventory_forecast" />
      </Card>
    </div>
  )
}
