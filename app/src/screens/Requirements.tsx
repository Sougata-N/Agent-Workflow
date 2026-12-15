import { useMemo, useState } from 'react'
import { useApp } from '../app/state'
import { useTable } from '../data/useTable'
import { applyFilters, sum } from '../data/selectors'
import { Badge, Card, ErrorNote, Note, SectionTitle, Skeleton, Tile, Details } from '../components/ui'
import { DataTable, type Col } from '../components/DataTable'
import { inrFull, inrShort, num, qty } from '../data/format'
import { label } from '../data/labels'

export function Requirements() {
  const { filters } = useApp()
  const t = useTable('requirement_forecast.json')
  const [horizon, setHorizon] = useState('ALL')

  const all = useMemo(() => (t.rows ? applyFilters(t.rows, filters) : []), [t.rows, filters])
  const horizons = useMemo(() => [...new Set(all.map((r) => String(r.horizon_label)))].sort(), [all])
  const rows = useMemo(() => (horizon === 'ALL' ? all : all.filter((r) => String(r.horizon_label) === horizon)), [all, horizon])

  if (t.error) return <ErrorNote message={t.error} />
  if (t.loading || !t.rows) return <Skeleton rows={5} />

  const meta = t.meta as unknown as { formula?: string; stockAsOf?: string; horizons?: string[] } | null

  const cols: Col[] = [
    { key: 'material_id', label: 'Material' },
    { key: 'material_type', label: 'Type' },
    { key: 'material_group', label: 'Group', format: label },
    { key: 'uom', label: 'UoM' },
    { key: 'rule_class', label: 'Class', format: label },
    { key: 'demand_type', label: 'Demand type', format: label },
    { key: 'method', label: 'Method', format: label },
    { key: 'horizon_label', label: 'Horizon' },
    { key: 'forecast_adjusted_qty', label: 'Forecast (adj.)', align: 'right', format: (v, r) => qty(Number(v ?? 0), String(r.uom ?? '')) },
    { key: 'project_qty', label: 'Project reqs', align: 'right', format: (v, r) => qty(Number(v ?? 0), String(r.uom ?? '')) },
    { key: 'gross_qty', label: 'Gross', align: 'right', format: (v, r) => qty(Number(v ?? 0), String(r.uom ?? '')) },
    { key: 'safety_stock_qty', label: 'Safety stock', align: 'right', format: (v, r) => qty(Number(v ?? 0), String(r.uom ?? '')) },
    { key: 'stock_qty', label: 'Stock', align: 'right', format: (v, r) => qty(Number(v ?? 0), String(r.uom ?? '')) },
    { key: 'open_po_due_qty', label: 'Open PO due', align: 'right', format: (v, r) => qty(Number(v ?? 0), String(r.uom ?? '')) },
    { key: 'net_qty', label: 'Net requirement', align: 'right', format: (v, r) => qty(Number(v ?? 0), String(r.uom ?? '')), tone: (v) => (Number(v ?? 0) > 0 ? 'warn' : undefined) },
    { key: 'net_value_inr', label: 'Net value', align: 'right', format: (v) => inrShort(Number(v ?? 0)), title: (v) => inrFull(Number(v ?? 0)) },
    { key: 'lead_time_mean_days', label: 'Lead time mean (d)', align: 'right', format: (v) => num(Number(v ?? 0), 1) },
    { key: 'lead_time_std_days', label: 'Lead time spread (d)', align: 'right', format: (v) => num(Number(v ?? 0), 1) },
    { key: 'first_shortage_date', label: 'First shortage' },
    { key: 'pr_date', label: 'PR date' },
    { key: 'reason', label: 'Why' },
  ]

  const netValue = sum(rows, 'net_value_inr')
  const grossValue = sum(rows, 'gross_value_inr')
  const withNeed = rows.filter((r) => Number(r.net_qty ?? 0) > 0)

  return (
    <div className="space-y-6">
      <SectionTitle
        title="Requirements, 3 / 6 / 12 months"
        sub="How much must be bought to cover the next 3, 6 and 12 months?"
        right={
          <select className="ctl" aria-label="Horizon" value={horizon} onChange={(e) => setHorizon(e.target.value)}>
            <option value="ALL">All horizons</option>
            {horizons.map((h) => (
              <option key={h} value={h}>
                {h}
              </option>
            ))}
          </select>
        }
      />
      <Details>{meta?.formula ?? 'Gross = forecast + project requirements (planned maintenance counted once). Net = gross + safety stock - stock - open PO due, floored at zero.'}</Details>

      <div className="grid gap-4 grid-cols-1 sm:grid-cols-2 lg:grid-cols-4">
        <Tile label="Lines" value={String(rows.length)} sub={`${withNeed.length} with a net requirement`} />
        <Tile label="Gross value" value={inrShort(grossValue)} title={inrFull(grossValue)} sub="Forecast plus project requirements" />
        <Tile label="Net value" value={inrShort(netValue)} title={inrFull(netValue)} sub="After stock and open POs" tone="accent" />
        <Tile label="Stock as of" value={String(meta?.stockAsOf ?? '--')} sub="Stock position used in the netting" />
      </div>

      <Card className="p-0">
        <div className="p-4 pb-0">
          <SectionTitle
            title="Requirement by material and horizon"
            sub="Horizons: 31 Mar 2026, 30 Jun 2026 and 31 Dec 2026. Quantities stay per unit of measure; values are in INR."
            right={<Badge tone="info">Prediction</Badge>}
          />
        </div>
        <DataTable cols={cols} rows={rows} csvName="requirement_forecast" pageSize={20} />
      </Card>

      <Note>
        Obsolete, non-moving and no-movement materials forecast zero demand plus any planned requirement, carry their reason and are still listed.
        Lead-time mean and spread set the safety stock and the PR date.
      </Note>
    </div>
  )
}
