import { useMemo } from 'react'
import { useApp } from '../app/state'
import { useTable } from '../data/useTable'
import { applyFilters, groupSum, inTotals, sum, turnover } from '../data/selectors'
import { Card, Note, SectionTitle, Skeleton, Tile, ErrorNote, Details } from '../components/ui'
import { Chart } from '../components/Chart'
import { inrFull, inrShort, num } from '../data/format'
import type { Row } from '../data/types'
import { label } from '../data/labels'

// Stock health colours: green is healthy, red is a shortage, amber and violet are money tied up.
const STATUS_COLOR: Record<string, string> = {
  HEALTHY: '#2f9e6e',
  CRITICAL_SHORTAGE: '#c8372d',
  UNDERSTOCK: '#e08a1e',
  OVERSTOCK: '#3a6fd8',
  DOH_OVER_180: '#8a63d2',
}

export function Overview() {
  const { filters, go } = useApp()
  const mats = useTable('materials.json')
  const status = useTable('insight_stock_status.json')
  const cons = useTable('consumption_daily.json')
  const kpis = useTable('insight_kpis.json')

  const rows = useMemo(() => (mats.rows ? applyFilters(inTotals(mats.rows), filters) : []), [mats.rows, filters])

  const value = sum(rows, 'inventory_value_inr')
  const excess = sum(rows, 'excess_value_inr')

  // Turnover: trailing-12-month issue value / inventory value, both at the as-of date.
  const annualConsumptionValue = useMemo(
    () => rows.reduce((a, r) => a + Number(r.t12m_net_qty_calc ?? 0) * Number(r.unit_cost_inr ?? 0), 0),
    [rows],
  )
  const turns = turnover(annualConsumptionValue, value)
  // Plant days on hand: closing inventory / trailing-12-month consumption x 365 (same basis as the KPI page).
  // A per-item value-weighted average is skewed by slow items with no demand (one shows 138,254 days).
  const doh = turns ? 365 / turns : null

  const statusRows = useMemo(() => (status.rows ? applyFilters(status.rows, filters) : []), [status.rows, filters])
  const byStatus = useMemo(() => {
    const m = new Map<string, number>()
    for (const r of statusRows) m.set(String(r.status), (m.get(String(r.status)) ?? 0) + Number(r.inventory_value_inr ?? 0))
    return [...m.entries()]
  }, [statusRows])

  const byClass = useMemo(() => groupSum(rows, 'rule_class', 'inventory_value_inr'), [rows])
  const byGroup = useMemo(() => groupSum(rows, 'material_group', 'inventory_value_inr').slice(0, 10), [rows])

  const kpiHistory = useMemo(() => {
    const h = (kpis.meta as unknown as { history?: Record<string, { month: string; value: number }[]> } | null)?.history
    return h?.GROSS_INVENTORY_VALUE_INR ?? []
  }, [kpis.meta])

  // Monthly net consumption quantity, EA-only series is not summable across UoM:
  // the chart is value-free and split per UoM.
  const consByUom = useMemo(() => monthlyByUom(cons.rows ?? []), [cons.rows])

  if (mats.error) return <ErrorNote message={mats.error} />
  if (mats.loading || !mats.rows) return <Skeleton rows={5} />

  return (
    <div className="space-y-6">
      <SectionTitle
        title="Inventory at a glance"
        sub="How much inventory is held, how fast it turns, and where it sits."
      />
      <Details>Turnover: trailing 12-month consumption value ÷ inventory value. Days on hand: 365 ÷ turnover. Excess: stock above max on overstock items. Tiles follow the filters.</Details>

      <div className="grid gap-4 grid-cols-1 sm:grid-cols-2 lg:grid-cols-4">
        <Tile label="Gross inventory value" value={inrShort(value)} title={inrFull(value)} sub={`${rows.length} materials in totals`} />
        <Tile
          label="Inventory turnover"
          value={turns === null ? '--' : num(turns, 2)}
          unit="x / yr"
          sub="Times inventory is used up in a year"
          tone={turns !== null && turns >= 1 ? 'good' : 'warn'}
        />
        <Tile
          label="Days on hand"
          value={doh === null ? '--' : num(doh, 1)}
          unit="days"
          sub="How long current stock would last"
          tone={doh !== null && doh > 180 ? 'bad' : 'neutral'}
        />
        <Tile label="Excess stock" value={inrShort(excess)} title={inrFull(excess)} sub="Held above the maximum level" tone="warn" />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <SectionTitle title="Inventory value by movement class" sub="Value held in active, slow-moving, non-moving and obsolete spares." />
          <Chart
            ariaLabel="Inventory value by movement class"
            height={280}
            option={{
              tooltip: {
                trigger: 'axis',
                valueFormatter: (v: number) => inrFull(v),
              },
              xAxis: { type: 'category', data: byClass.map((d) => label(d.key)), axisLabel: { interval: 0 } },
              yAxis: { type: 'value', axisLabel: { formatter: (v: number) => inrShort(v) } },
              series: [{ type: 'bar', data: byClass.map((d) => d.value), barMaxWidth: 48 }],
            }}
          />
                  </Card>

        <Card>
          <SectionTitle title="Stock health" sub="Share of inventory value by stock health." />
          <Chart
            ariaLabel="Inventory value by stock status"
            height={280}
            option={{
              tooltip: { trigger: 'item', valueFormatter: (v: number) => inrFull(v) },
              legend: { bottom: 0, textStyle: { fontSize: 11 } },
              series: [
                {
                  type: 'pie',
                  radius: ['46%', '70%'],
                  itemStyle: { borderWidth: 2, borderColor: 'transparent' },
                  label: { formatter: '{b}' },
                  data: [
                    { name: 'Healthy', value: Math.max(0, value - byStatus.reduce((a, [, v]) => a + v, 0)), itemStyle: { color: STATUS_COLOR.HEALTHY } },
                    ...byStatus.map(([k, v]) => ({ name: label(k), value: v, itemStyle: { color: STATUS_COLOR[k] } })),
                  ],
                },
              ],
            }}
          />
          <Note>
            <button className="underline text-accent" onClick={() => go('stock-status')}>
              Open stock health
            </button>
          </Note>
        </Card>
      </div>

      <Card>
        <SectionTitle title="Gross inventory value, month end" sub="Month-end inventory value since 2022." />
        <Chart
          ariaLabel="Gross inventory value by month"
          height={280}
          option={{
            tooltip: { trigger: 'axis', valueFormatter: (v: number) => inrFull(v) },
            xAxis: { type: 'category', data: kpiHistory.map((d) => d.month) },
            yAxis: { type: 'value', axisLabel: { formatter: (v: number) => inrShort(v) } },
            series: [{ type: 'line', smooth: true, showSymbol: false, areaStyle: { opacity: 0.08 }, data: kpiHistory.map((d) => d.value) }],
          }}
        />
      </Card>

      <Card>
        <SectionTitle
          title="Consumption by month"
          sub="Issues less returns, by unit of measure."
        />
        {cons.loading ? (
          <Skeleton rows={2} />
        ) : (
          <Chart
            ariaLabel="Net consumption quantity by month and unit of measure"
            height={280}
            option={{
              tooltip: { trigger: 'axis' },
              legend: { top: 0 },
              xAxis: { type: 'category', data: consByUom.months },
              yAxis: { type: 'value' },
              series: consByUom.series.map((s) => ({ name: s.uom, type: 'line', showSymbol: false, data: s.data })),
            }}
          />
        )}
      </Card>

      <Card>
        <SectionTitle title="Top material groups by inventory value" />
        <Chart
          ariaLabel="Top material groups by inventory value"
          height={320}
          option={{
            tooltip: { trigger: 'axis', valueFormatter: (v: number) => inrFull(v) },
            grid: { left: 8, right: 56, top: 8, bottom: 8, containLabel: true },
            xAxis: { type: 'value', axisLabel: { formatter: (v: number) => inrShort(v) } },
            yAxis: { type: 'category', data: byGroup.map((d) => label(d.key)).reverse() },
            series: [{ type: 'bar', data: byGroup.map((d) => d.value).reverse(), barMaxWidth: 20 }],
          }}
        />
      </Card>
    </div>
  )
}

function monthlyByUom(rows: Row[]): { months: string[]; series: { uom: string; data: number[] }[] } {
  const months = new Set<string>()
  const acc = new Map<string, Map<string, number>>()
  for (const r of rows) {
    const d = String(r.posting_date ?? '')
    if (!d) continue
    const m = d.slice(0, 7)
    months.add(m)
    const u = String(r.uom ?? '')
    if (!acc.has(u)) acc.set(u, new Map())
    const mm = acc.get(u)!
    mm.set(m, (mm.get(m) ?? 0) + Number(r.net_qty ?? 0))
  }
  const ms = [...months].sort()
  return {
    months: ms,
    series: [...acc.entries()].map(([uom, mm]) => ({ uom, data: ms.map((m) => Number((mm.get(m) ?? 0).toFixed(3))) })),
  }
}
