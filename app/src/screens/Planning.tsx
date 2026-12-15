import { useMemo } from 'react'
import { useApp } from '../app/state'
import { useTable } from '../data/useTable'
import { applyFilters } from '../data/selectors'
import { Badge, Card, ErrorNote, Note, SectionTitle, Skeleton, Tile } from '../components/ui'
import { Chart } from '../components/Chart'
import { DataTable, type Col } from '../components/DataTable'
import { num, pct, qty } from '../data/format'
import { label } from '../data/labels'

export function Planning() {
  const { filters } = useApp()
  const mrp = useTable('insight_mrp_eligibility.json')
  const rop = useTable('insight_rop_review.json')
  const hist = useTable('rop_history.json')
  const dup = useTable('insight_duplicates.json')

  const mrpRows = useMemo(() => (mrp.rows ? applyFilters(mrp.rows, filters) : []), [mrp.rows, filters])
  const ropRows = useMemo(() => (rop.rows ? applyFilters(rop.rows, filters) : []), [rop.rows, filters])
  const histRows = useMemo(() => (hist.rows ? applyFilters(hist.rows, filters) : []), [hist.rows, filters])
  const dupRows = useMemo(() => (dup.rows ? applyFilters(dup.rows, filters) : []), [dup.rows, filters])


  const eligible = mrpRows.filter((r) => String(r.mrp_recommendation) === 'MRP Eligible').length
  const flagged = ropRows.filter((r) => r.review_flag === true || String(r.review_flag) === 'Review').length

  const mrpCols: Col[] = [
    { key: 'material_id', label: 'Material' },
    { key: 'material_description', label: 'Description' },
    { key: 'material_type', label: 'Type' },
    { key: 'uom', label: 'UoM' },
    { key: 'rule_class', label: 'Class', format: label },
    { key: 'months_used_last_12', label: 'Months used of 12', align: 'right' },
    { key: 'mrp_recommendation', label: 'Recommendation', tone: (v) => (String(v) === 'MRP Eligible' ? 'good' : 'warn') },
    { key: 'demand_trend', label: 'Trend' },
    { key: 'issue_qty_h1_2025', label: 'H1 2025 issues', align: 'right', format: (v, r) => qty(Number(v ?? 0), String(r.uom ?? '')) },
    { key: 'issue_qty_h2_2025', label: 'H2 2025 issues', align: 'right', format: (v, r) => qty(Number(v ?? 0), String(r.uom ?? '')) },
  ]

  const ropCols: Col[] = [
    { key: 'material_id', label: 'Material' },
    { key: 'material_description', label: 'Description' },
    { key: 'uom', label: 'UoM' },
    { key: 'avg_daily_demand', label: 'Avg daily demand', align: 'right', format: (v, r) => qty(Number(v ?? 0), String(r.uom ?? '')) },
    { key: 'lead_time_mean_days', label: 'Lead time (d)', align: 'right', format: (v) => num(Number(v ?? 0), 1) },
    { key: 'current_rop', label: 'Current ROP', align: 'right', format: (v, r) => qty(Number(v ?? 0), String(r.uom ?? '')) },
    { key: 'suggested_rop', label: 'Suggested ROP', align: 'right', format: (v, r) => qty(Number(v ?? 0), String(r.uom ?? '')) },
    { key: 'rop_deviation_pct', label: 'ROP deviation', align: 'right', format: (v) => pct(Number(v ?? 0), 1), tone: (v) => (Math.abs(Number(v ?? 0)) > 10 ? 'bad' : undefined) },
    { key: 'current_safety_stock', label: 'Current SS', align: 'right', format: (v, r) => qty(Number(v ?? 0), String(r.uom ?? '')) },
    { key: 'suggested_safety_stock', label: 'Suggested SS', align: 'right', format: (v, r) => qty(Number(v ?? 0), String(r.uom ?? '')) },
    { key: 'ss_deviation_pct', label: 'SS deviation', align: 'right', format: (v) => pct(Number(v ?? 0), 1), tone: (v) => (Math.abs(Number(v ?? 0)) > 10 ? 'bad' : undefined) },
    { key: 'review_flag', label: 'Flagged (>10%)', format: (v) => (v === true || String(v) === 'Review' ? 'Yes' : 'No'), tone: (v) => (v === true || String(v) === 'Review' ? 'bad' : undefined) },
    { key: 'rop_change_count', label: 'ROP changes on record', align: 'right' },
  ]

  const histCols: Col[] = [
    { key: 'change_date', label: 'Change date' },
    { key: 'material_id', label: 'Material' },
    { key: 'uom', label: 'UoM' },
    { key: 'old_reorder_point_qty', label: 'Old ROP', align: 'right', format: (v, r) => qty(Number(v ?? 0), String(r.uom ?? '')) },
    { key: 'new_reorder_point_qty', label: 'New ROP', align: 'right', format: (v, r) => qty(Number(v ?? 0), String(r.uom ?? '')) },
    { key: 'avg_daily_demand_at_change', label: 'Avg daily demand then', align: 'right', format: (v, r) => qty(Number(v ?? 0), String(r.uom ?? '')) },
    { key: 'lead_time_days', label: 'Lead time (d)', align: 'right', format: (v) => num(Number(v ?? 0), 1) },
    { key: 'mrp_type', label: 'MRP type' },
    { key: 'change_reason', label: 'Reason' },
  ]

  const dupCols: Col[] = [
    { key: 'material_group', label: 'Group', format: label },
    { key: 'material_id_a', label: 'Material A' },
    { key: 'description_a', label: 'Description A' },
    { key: 'material_id_b', label: 'Material B' },
    { key: 'description_b', label: 'Description B' },
    { key: 'similarity_score', label: 'Similarity', align: 'right', format: (v) => pct(Number(v ?? 0) * 100, 1), tone: (v) => (Number(v ?? 0) > 0.9 ? 'warn' : undefined) },
    { key: 'a_has_stock', label: 'A has stock', format: (v) => (v ? 'Yes' : 'No') },
    { key: 'b_has_stock', label: 'B has stock', format: (v) => (v ? 'Yes' : 'No') },
    { key: 'status', label: 'Status', format: label, tone: () => 'warn' },
  ]

  const byMonth = useMemo(() => {
    const m = new Map<string, number>()
    for (const r of histRows) {
      const k = String(r.change_date ?? '').slice(0, 7)
      if (!k) continue
      m.set(k, (m.get(k) ?? 0) + 1)
    }
    return [...m.entries()].sort((a, b) => a[0].localeCompare(b[0]))
  }, [histRows])

  if (mrp.error) return <ErrorNote message={mrp.error} />
  if (mrp.loading || rop.loading) return <Skeleton rows={4} />

  return (
    <div className="space-y-6">
      <SectionTitle title="Planning parameters" sub="Which spares suit automatic planning, where reorder levels have drifted, and which codes look duplicated." />

      <div className="grid gap-4 grid-cols-1 sm:grid-cols-2 lg:grid-cols-4">
        <Tile label="MRP eligible" value={String(eligible)} sub={`${mrpRows.length - eligible} manual · used in 9 or more of 12 months and active`} tone="good" />
        <Tile label="Reorder levels to review" value={String(flagged)} sub={`Of ${ropRows.length}: suggested level differs by over 10%`} tone="warn" />
        <Tile label="Reorder level changes on record" value={String(histRows.length)} sub="Published change history" />
        <Tile label="Possible duplicate pairs" value={String(dupRows.length)} sub="Text similarity within a material group" tone="warn" />
      </div>

      <Card>
        <SectionTitle title="Reorder point changes by month" right={<Badge tone="neutral">History</Badge>} />
        <Chart
          ariaLabel="Reorder point changes by month"
          height={240}
          option={{
            tooltip: { trigger: 'axis' },
            xAxis: { type: 'category', data: byMonth.map((b) => b[0]) },
            yAxis: { type: 'value', name: 'changes' },
            series: [{ type: 'bar', data: byMonth.map((b) => b[1]) }],
          }}
        />
      </Card>

      <Card className="p-0">
        <div className="p-4 pb-0">
          <SectionTitle title="MRP eligibility" sub="Eligible when the material was used in at least 9 of the last 12 months and is active; otherwise Manual." />
        </div>
        <DataTable cols={mrpCols} rows={mrpRows} csvName="mrp_eligibility" pageSize={15} />
      </Card>

      <Card className="p-0">
        <div className="p-4 pb-0">
          <SectionTitle title="Reorder point and safety stock review" sub="Suggested against current; a deviation over 10% is flagged." />
        </div>
        <DataTable cols={ropCols} rows={ropRows} csvName="rop_review" pageSize={15} />
      </Card>

      <Card className="p-0">
        <div className="p-4 pb-0">
          <SectionTitle title="Reorder point change history" />
        </div>
        <DataTable cols={histCols} rows={histRows} csvName="rop_history" pageSize={15} />
      </Card>

      <Card className="p-0">
        <div className="p-4 pb-0">
          <SectionTitle title="Possible duplicate material codes" sub="Matched on description text within a material group, ignoring case, word order and small typos. Every pair is marked Needs review - nothing is merged." />
        </div>
        <DataTable cols={dupCols} rows={dupRows} csvName="duplicates" pageSize={15} />
      </Card>

      <Note>Duplicate detection is advisory; a pair is never merged automatically.</Note>
    </div>
  )
}
