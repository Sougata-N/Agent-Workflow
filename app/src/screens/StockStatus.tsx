import { useMemo } from 'react'
import { useApp } from '../app/state'
import { useTable } from '../data/useTable'
import { applyFilters, sum } from '../data/selectors'
import { Card, ErrorNote, Note, SectionTitle, Skeleton, Tile, Details } from '../components/ui'
import { DataTable, type Col } from '../components/DataTable'
import { inrFull, inrShort, num, qty } from '../data/format'
import type { Row } from '../data/types'
import { label } from '../data/labels'

const tones: Record<string, 'bad' | 'warn' | 'good' | undefined> = {
  CRITICAL_SHORTAGE: 'bad',
  UNDERSTOCK: 'warn',
  OVERSTOCK: 'warn',
  HEALTHY: 'good',
}

export function StockStatus() {
  const { filters } = useApp()
  const t = useTable('insight_stock_status.json')
  const rows = useMemo(() => (t.rows ? applyFilters(t.rows, filters) : []), [t.rows, filters])

  if (t.error) return <ErrorNote message={t.error} />
  if (t.loading || !t.rows) return <Skeleton rows={5} />

  const by = (s: string) => rows.filter((r) => String(r.status) === s)
  const doh180 = rows.filter((r) => r.doh_over_180 === true)

  const cols: Col[] = [
    { key: 'material_id', label: 'Material' },
    { key: 'material_description', label: 'Description' },
    { key: 'material_type', label: 'Type' },
    { key: 'material_group', label: 'Group', format: label },
    { key: 'criticality', label: 'Criticality', format: label },
    { key: 'uom', label: 'UoM' },
    { key: 'available_qty', label: 'Available', align: 'right', format: (v, r) => qty(Number(v ?? 0), String(r.uom ?? '')) },
    { key: 'safety_stock_qty', label: 'Safety stock', align: 'right', format: (v, r) => qty(Number(v ?? 0), String(r.uom ?? '')) },
    { key: 'reorder_point_qty', label: 'ROP', align: 'right', format: (v, r) => qty(Number(v ?? 0), String(r.uom ?? '')) },
    { key: 'max_stock_qty', label: 'Max', align: 'right', format: (v, r) => qty(Number(v ?? 0), String(r.uom ?? '')) },
    { key: 'days_on_hand', label: 'DOH (days)', align: 'right', format: (v) => num(Number(v ?? 0), 1), tone: (v) => (Number(v ?? 0) > 180 ? 'bad' : undefined) },
    { key: 'inventory_value_inr', label: 'Value', align: 'right', format: (v) => inrShort(Number(v ?? 0)), title: (v) => inrFull(Number(v ?? 0)) },
    { key: 'status', label: 'Status', format: label, tone: (v) => tones[String(v)] },
    { key: 'rule_class', label: 'Movement class', format: label },
    { key: 'reason', label: 'Why' },
  ]

  const value = (rs: Row[]) => sum(rs, 'inventory_value_inr')

  return (
    <div className="space-y-6">
      <SectionTitle
        title="Stock health"
        sub="Which spares are short, and which are overstocked?"
      />
      <Details>Overstock: available above 1.5× max. Excess: the amount above max, on overstock items only. Understock and critical shortage: below safety stock, split as flagged in the source system.</Details>

      <div className="grid gap-4 grid-cols-1 sm:grid-cols-2 lg:grid-cols-4">
        <Tile label="Critical shortage" value={String(by('CRITICAL_SHORTAGE').length)} unit="materials" sub={inrShort(value(by('CRITICAL_SHORTAGE')))} tone="bad" />
        <Tile label="Understock" value={String(by('UNDERSTOCK').length)} unit="materials" sub={inrShort(value(by('UNDERSTOCK')))} tone="warn" />
        <Tile label="Overstock" value={String(by('OVERSTOCK').length)} unit="materials" sub={inrShort(value(by('OVERSTOCK')))} tone="warn" />
        <Tile label="Days on hand over 180" value={String(doh180.length)} unit="materials" sub={inrShort(value(doh180))} tone="warn" />
      </div>

      <Card className="p-0">
        <div className="p-4 pb-0">
          <SectionTitle title="Materials by status" sub="Search, sort by filtering above, and export the exact rows you see." />
        </div>
        <DataTable cols={cols} rows={rows} csvName="stock_status" />
      </Card>

      <Note>Understock and critical shortage: below safety stock, split as flagged in the source system. Overstock: above 1.5× max.</Note>
    </div>
  )
}
