import { useMemo } from 'react'
import { useApp } from '../app/state'
import { useTable } from '../data/useTable'
import { applyFilters, groupSum, inTotals, sum, turnover } from '../data/selectors'
import { Card, Note, SectionTitle, Skeleton, Tile, ErrorNote, Badge } from '../components/ui'
import { Chart } from '../components/Chart'
import { friendly, inrFull, inrShort, num } from '../data/format'
import type { Row } from '../data/types'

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
        title="Overview"
        sub="Inventory position, turnover and movement mix for plant HZL_DEMO_01 (ZSPR/ZSPN). Tiles follow the filters above."
      />

      <div className="grid gap-4 grid-cols-1 sm:grid-cols-2 lg:grid-cols-4">
        <Tile label="Gross inventory value" value={inrShort(value)} title={inrFull(value)} sub={`${rows.length} materials in totals`} />
        <Tile
          label="Inventory turnover"
          value={turns === null ? '--' : num(turns, 2)}
          unit="x / yr"
          sub="Trailing 12m issue value ÷ inventory value"
          tone={turns !== null && turns >= 1 ? 'good' : 'warn'}
        />
        <Tile
          label="Days on hand"
          value={doh === null ? '--' : num(doh, 1)}
          unit="days"
          sub="Closing inventory ÷ trailing 12m consumption × 365"
          tone={doh !== null && doh > 180 ? 'bad' : 'neutral'}
        />
        <Tile label="Excess value (overstock items)" value={inrShort(excess)} title={inrFull(excess)} sub="Above max, overstock items only" tone="warn" />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <SectionTitle title="Inventory value by movement class" sub="Idle bands: Active 0-90, SM 91-180, NM 181-365, Obsolete >365 days. Rules, not flags." />
          <Chart
            ariaLabel="Inventory value by movement class"
            height={280}
            option={{
              tooltip: {
                trigger: 'axis',
                valueFormatter: (v: number) => inrFull(v),
              },
              xAxis: { type: 'category', data: byClass.map((d) => friendly(d.key)), axisLabel: { interval: 0 } },
              yAxis: { type: 'value', axisLabel: { formatter: (v: number) => inrShort(v) } },
              series: [{ type: 'bar', data: byClass.map((d) => d.value), barMaxWidth: 48 }],
            }}
          />
          <Note>Click “SM / NM / Obsolete” for the detail behind these bars.</Note>
        </Card>

        <Card>
          <SectionTitle title="Stock status mix" sub="Rule-based at the as-of date: understock, critical shortage, overstock, healthy." />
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
                  data: byStatus.map(([k, v]) => ({ name: friendly(k), value: v })),
                },
              ],
            }}
          />
          <Note>
            <button className="underline text-accent" onClick={() => go('stock-status')}>
              Open stock status
            </button>
          </Note>
        </Card>
      </div>

      <Card>
        <SectionTitle title="Gross inventory value, month end" sub="Published monthly series; the KPI 1 baseline is the lowest prior-FY month end." />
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
        <Note>Not filtered by warehouse or material: the published KPI series is a plant-level month-end series.</Note>
      </Card>

      <Card>
        <SectionTitle
          title="Net consumption quantity by month, per unit of measure"
          sub="Net = 261 issues minus 262 returns. Quantities are never added across units of measure."
          right={<Badge tone="info">Quantities, per UoM</Badge>}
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
            yAxis: { type: 'category', data: byGroup.map((d) => friendly(d.key)).reverse() },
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
