import { useMemo, useState } from 'react'
import { useApp } from '../app/state'
import { useTable } from '../data/useTable'
import { applyFilters, sum, variancePlanMinusPo } from '../data/selectors'
import { Badge, Card, ErrorNote, Note, SectionTitle, Skeleton, Tile, Details } from '../components/ui'
import { Chart } from '../components/Chart'
import { DataTable, type Col } from '../components/DataTable'
import { inrFull, inrShort } from '../data/format'
import { label } from '../data/labels'

const money = (v: unknown) => inrShort(Number(v ?? 0))
const full = (v: unknown) => inrFull(Number(v ?? 0))

export function Budget() {
  const { filters } = useApp()
  const t = useTable('insight_budget_vs_actual.json')
  const [grain, setGrain] = useState('month')

  const all = useMemo(() => (t.rows ? applyFilters(t.rows, filters) : []), [t.rows, filters])
  const rows = useMemo(() => all.filter((r) => String(r.period_type) === grain), [all, grain])
  const grains = useMemo(() => [...new Set(all.map((r) => String(r.period_type)))], [all])


  const top = (t.meta as unknown as { top_variances_cytd?: { period: string; business_category: string; material_group: string; material_type: string; consumption_variance_inr: number; explanation: string }[] } | null)?.top_variances_cytd ?? []

  const byPeriod = useMemo(() => {
    const m = new Map<string, { cb: number; ca: number; pb: number; pa: number; plan: number; po: number; gr: number }>()
    for (const r of rows) {
      const k = String(r.period)
      const e = m.get(k) ?? { cb: 0, ca: 0, pb: 0, pa: 0, plan: 0, po: 0, gr: 0 }
      e.cb += Number(r.consumption_budget_inr ?? 0)
      e.ca += Number(r.actual_consumption_inr ?? 0)
      e.pb += Number(r.pr_budget_inr ?? 0)
      e.pa += Number(r.actual_pr_inr ?? 0)
      e.plan += Number(r.plan_value_inr ?? 0)
      e.po += Number(r.actual_po_value_inr ?? 0)
      e.gr += Number(r.actual_gr_value_inr ?? 0)
      m.set(k, e)
    }
    return [...m.entries()].sort((a, b) => a[0].localeCompare(b[0]))
  }, [rows])

  const cols: Col[] = [
    { key: 'period', label: 'Period' },
    { key: 'business_category', label: 'Category' },
    { key: 'material_group', label: 'Group', format: label },
    { key: 'material_type', label: 'Type' },
    { key: 'consumption_budget_inr', label: 'Consumption budget', align: 'right', format: money, title: full },
    { key: 'actual_consumption_inr', label: 'Actual consumption', align: 'right', format: money, title: full },
    { key: 'consumption_variance_inr', label: 'Consumption variance', align: 'right', format: money, title: full, tone: (v) => (Number(v ?? 0) < 0 ? 'bad' : 'good') },
    { key: 'pr_budget_inr', label: 'PR budget', align: 'right', format: money, title: full },
    { key: 'actual_pr_inr', label: 'Actual PR', align: 'right', format: money, title: full },
    { key: 'pr_variance_inr', label: 'PR variance', align: 'right', format: money, title: full, tone: (v) => (Number(v ?? 0) < 0 ? 'bad' : 'good') },
    { key: 'plan_value_inr', label: 'Plan', align: 'right', format: money, title: full },
    { key: 'actual_po_value_inr', label: 'PO', align: 'right', format: money, title: full },
    { key: 'po_variance_plan_minus_po_inr', label: 'Variance = Plan - PO', align: 'right', format: money, title: full, tone: (v) => (Number(v ?? 0) >= 0 ? 'good' : 'bad') },
    { key: 'actual_gr_value_inr', label: 'GR', align: 'right', format: money, title: full },
  ]

  const plan = sum(rows, 'plan_value_inr')
  const po = sum(rows, 'actual_po_value_inr')

  if (t.error) return <ErrorNote message={t.error} />
  if (t.loading || !t.rows) return <Skeleton rows={4} />

  return (
    <div className="space-y-6">
      <SectionTitle
        title="Budget vs actual"
        sub="Is spend running to budget?"
        right={
          <select className="ctl" aria-label="Period grain" value={grain} onChange={(e) => setGrain(e.target.value)}>
            {grains.map((g) => (
              <option key={g} value={g}>
                {g}
              </option>
            ))}
          </select>
        }
      />
      <Details>Consumption and PR against budgets; PO and GR against plan. Calendar years 2024 and 2025, by month, quarter and calendar year to date, down category → group → type.</Details>

      <div className="grid gap-4 grid-cols-1 sm:grid-cols-2 lg:grid-cols-4">
        <Tile label="Consumption budget" value={inrShort(sum(rows, 'consumption_budget_inr'))} title={inrFull(sum(rows, 'consumption_budget_inr'))} />
        <Tile label="Actual consumption" value={inrShort(sum(rows, 'actual_consumption_inr'))} title={inrFull(sum(rows, 'actual_consumption_inr'))} />
        <Tile label="Plan" value={inrShort(plan)} title={inrFull(plan)} sub="Against PO below" />
        <Tile
          label="Variance = Plan - PO"
          value={inrShort(variancePlanMinusPo(plan, po))}
          title={inrFull(variancePlanMinusPo(plan, po))}
          sub="Positive means under plan"
          tone={variancePlanMinusPo(plan, po) >= 0 ? 'good' : 'bad'}
        />
      </div>

      <Card>
        <SectionTitle title="Budget and actual by period" />
        <Chart
          ariaLabel="Budget and actual by period"
          height={320}
          option={{
            tooltip: { trigger: 'axis', valueFormatter: (v: number) => inrFull(v) },
            legend: { top: 0 },
            xAxis: { type: 'category', data: byPeriod.map((b) => b[0]) },
            yAxis: { type: 'value', axisLabel: { formatter: (v: number) => inrShort(v) } },
            series: [
              { name: 'Consumption budget', type: 'bar', data: byPeriod.map((b) => b[1].cb) },
              { name: 'Actual consumption', type: 'bar', data: byPeriod.map((b) => b[1].ca) },
              { name: 'Plan', type: 'line', showSymbol: false, data: byPeriod.map((b) => b[1].plan) },
              { name: 'PO', type: 'line', showSymbol: false, data: byPeriod.map((b) => b[1].po) },
            ],
          }}
        />
        <Note>Budgets are published by category, group and type; they carry no warehouse or material dimension, so those filters do not apply here.</Note>
      </Card>

      <Card>
        <SectionTitle title="Largest variances, calendar year to date" />
        {top.length === 0 ? (
          <Note>No variance explanations published.</Note>
        ) : (
          <ul className="space-y-2">
            {top.slice(0, 8).map((v, i) => (
              <li key={i} className="flex flex-wrap items-baseline gap-2 text-sm border-b border-line pb-2">
                <Badge tone={v.consumption_variance_inr >= 0 ? 'good' : 'bad'}>{v.period}</Badge>
                <span className="font-medium text-fg">
                  {v.business_category} · {v.material_group} · {v.material_type}
                </span>
                <span className="num text-muted" title={inrFull(v.consumption_variance_inr)}>
                  {inrShort(v.consumption_variance_inr)}
                </span>
                <span className="text-xs text-faint">
                  Consumption was {v.consumption_variance_inr >= 0 ? 'under' : 'over'} budget by {inrShort(Math.abs(v.consumption_variance_inr))}
                </span>
              </li>
            ))}
          </ul>
        )}
      </Card>

      <Card className="p-0">
        <div className="p-4 pb-0">
          <SectionTitle title="Budget detail" />
        </div>
        <DataTable cols={cols} rows={rows} csvName="budget_vs_actual" pageSize={20} />
      </Card>
    </div>
  )
}
