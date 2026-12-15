import { useMemo, useState } from 'react'
import { useApp } from '../app/state'
import { useTable } from '../data/useTable'
import { applyFilters, groupSum, sum } from '../data/selectors'
import { Badge, Card, ErrorNote, Note, SectionTitle, Skeleton, Tile } from '../components/ui'
import { Chart } from '../components/Chart'
import { DataTable, type Col } from '../components/DataTable'
import { inrFull, inrShort, num, pct, qty } from '../data/format'
import { label } from '../data/labels'

interface SaveSummary {
  baseline_order_to_max_value_inr: number
  advised_value_inr: number
  order_value_saving_inr: number
  annual_holding_saving_inr: number
  holding_rate: number
  baseline_pr_count: number
  advised_pr_count: number
  pr_count_reduction: number
  note: string
}

interface OppSummary {
  total_inventory_value_inr: number
  opportunity_value_inr: number
  opportunity_pct_of_inventory: number
  target_pct: number
  gap_to_target_inr: number
  working_capital_released_inr: Record<string, number>
  note: string
}

export function Value() {
  const { filters } = useApp()
  const sav = useTable('insight_savings.json')
  const opp = useTable('insight_opportunity.json')
  const [target, setTarget] = useState<number | null>(null)

  const savRows = useMemo(() => (sav.rows ? applyFilters(sav.rows, filters) : []), [sav.rows, filters])
  const oppRows = useMemo(() => (opp.rows ? applyFilters(opp.rows, filters) : []), [opp.rows, filters])

  if (sav.error) return <ErrorNote message={sav.error} />
  if (sav.loading || opp.loading) return <Skeleton rows={4} />

  const ss = (sav.meta as unknown as { summary?: SaveSummary } | null)?.summary
  const os = (opp.meta as unknown as { summary?: OppSummary } | null)?.summary
  const targetPct = target ?? os?.target_pct ?? 10
  const targetValue = os ? (os.total_inventory_value_inr * targetPct) / 100 : 0

  const byCat = groupSum(oppRows, 'category', 'opportunity_value_inr')
  const wc = os?.working_capital_released_inr ?? {}

  const savCols: Col[] = [
    { key: 'material_id', label: 'Material' },
    { key: 'material_description', label: 'Description' },
    { key: 'material_type', label: 'Type' },
    { key: 'uom', label: 'UoM' },
    { key: 'baseline_order_to_max_qty', label: 'Baseline qty (order to max)', align: 'right', format: (v, r) => qty(Number(v ?? 0), String(r.uom ?? '')) },
    { key: 'advised_qty', label: 'Advised qty', align: 'right', format: (v, r) => qty(Number(v ?? 0), String(r.uom ?? '')) },
    { key: 'order_value_saving_inr', label: 'Order value saving', align: 'right', format: (v) => inrShort(Number(v ?? 0)), title: (v) => inrFull(Number(v ?? 0)), tone: (v) => (Number(v ?? 0) > 0 ? 'good' : undefined) },
  ]

  const oppCols: Col[] = [
    { key: 'material_id', label: 'Material' },
    { key: 'material_description', label: 'Description' },
    { key: 'material_type', label: 'Type' },
    { key: 'material_group', label: 'Group', format: label },
    { key: 'category', label: 'Category', format: label, tone: () => 'warn' },
    { key: 'opportunity_value_inr', label: 'Opportunity', align: 'right', format: (v) => inrShort(Number(v ?? 0)), title: (v) => inrFull(Number(v ?? 0)) },
  ]

  const oppTotal = sum(oppRows, 'opportunity_value_inr')

  return (
    <div className="space-y-6">
      <SectionTitle title="Savings and opportunity" sub="What the advised ordering saves, and how much working capital sits in excess and idle stock." />

      <div className="grid gap-4 grid-cols-1 sm:grid-cols-2 lg:grid-cols-4">
        <Tile label="Order value saving" value={inrShort(ss?.order_value_saving_inr ?? 0)} title={inrFull(ss?.order_value_saving_inr ?? 0)} sub="Ordering to the advice, not to maximum" tone="good" />
        <Tile label="Annual holding saving" value={inrShort(ss?.annual_holding_saving_inr ?? 0)} title={inrFull(ss?.annual_holding_saving_inr ?? 0)} sub={`At ${pct((ss?.holding_rate ?? 0.08) * 100, 0)} holding cost per year`} tone="good" />
        <Tile label="Fewer PRs than order-to-max" value={String(ss?.pr_count_reduction ?? 0)} sub={`${ss?.baseline_pr_count ?? 0} materials topped up → ${ss?.advised_pr_count ?? 0} advised PRs`} tone="good" />
        <Tile label="Reduction opportunity" value={inrShort(oppTotal)} title={inrFull(oppTotal)} sub={`${oppRows.length} materials, each counted once`} tone="warn" />
      </div>

      <Card>
        <SectionTitle
          title="Opportunity against target"
          sub={os?.note ?? 'Excess plus slow moving, non moving and obsolete, each material counted once.'}
          right={
            <div className="flex items-center gap-2">
              <label className="text-xs text-muted" htmlFor="tgt">
                Target % of inventory
              </label>
              <input
                id="tgt"
                className="ctl w-20 num"
                type="number"
                min={0}
                max={100}
                step={0.5}
                value={targetPct}
                onChange={(e) => setTarget(Number(e.target.value))}
              />
            </div>
          }
        />
        <div className="grid gap-4 sm:grid-cols-3 mb-4">
          <Tile label="Opportunity, all materials" value={inrShort(os?.opportunity_value_inr ?? 0)} title={inrFull(os?.opportunity_value_inr ?? 0)} sub={pct(os?.opportunity_pct_of_inventory ?? 0) + ' of inventory'} />
          <Tile label={`Target at ${num(targetPct, 1)}%`} value={inrShort(targetValue)} title={inrFull(targetValue)} sub="Editable target" tone="accent" />
          <Tile label="Gap to target" value={inrShort((os?.opportunity_value_inr ?? 0) - targetValue)} title={inrFull((os?.opportunity_value_inr ?? 0) - targetValue)} sub="Opportunity above the target" tone="bad" />
        </div>
        <Chart
          ariaLabel="Working capital released over 3, 6 and 12 months"
          height={260}
          option={{
            tooltip: { trigger: 'axis', valueFormatter: (v: number) => inrFull(v) },
            xAxis: { type: 'category', data: Object.keys(wc) },
            yAxis: { type: 'value', axisLabel: { formatter: (v: number) => inrShort(v) } },
            series: [{ type: 'bar', barMaxWidth: 48, data: Object.values(wc) }],
          }}
        />
        <Note>Release is phased 30%, 60% and 100% over 3, 6 and 12 months. All-material figures, not filtered.</Note>
      </Card>

      <Card>
        <SectionTitle title="Opportunity by category" right={<Badge tone="info">Follows filters</Badge>} />
        <Chart
          ariaLabel="Opportunity value by category"
          height={240}
          option={{
            tooltip: { trigger: 'axis', valueFormatter: (v: number) => inrFull(v) },
            xAxis: { type: 'category', data: byCat.map((b) => label(b.key)) },
            yAxis: { type: 'value', axisLabel: { formatter: (v: number) => inrShort(v) } },
            series: [{ type: 'bar', barMaxWidth: 60, data: byCat.map((b) => b.value) }],
          }}
        />
      </Card>

      <Card className="p-0">
        <div className="p-4 pb-0">
          <SectionTitle title="Savings by material" sub={ss?.note} />
        </div>
        <DataTable cols={savCols} rows={savRows} csvName="savings" pageSize={15} />
      </Card>

      <Card className="p-0">
        <div className="p-4 pb-0">
          <SectionTitle title="Opportunity by material" />
        </div>
        <DataTable cols={oppCols} rows={oppRows} csvName="opportunity" pageSize={15} />
      </Card>
    </div>
  )
}
