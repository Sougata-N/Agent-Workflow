import { useMemo, useState } from 'react'
import { useApp } from '../app/state'
import { useTable } from '../data/useTable'
import { applyFilters, groupSum, inTotals, sum } from '../data/selectors'
import { Card, ErrorNote, Note, SectionTitle, Skeleton, Tile, Details } from '../components/ui'
import { Chart } from '../components/Chart'
import { DataTable, type Col } from '../components/DataTable'
import { inrFull, inrShort, num, qty } from '../data/format'
import { label } from '../data/labels'

const money = (v: unknown) => inrShort(Number(v ?? 0))

export function Visibility() {
  const { filters } = useApp()
  const [view, setView] = useState<'value' | 'qty'>('value')
  const mats = useTable('materials.json')
  const wh = useTable('stock_wh.json')
  const pipeline = useTable('pipeline_open_pos.json')

  const rows = useMemo(() => (mats.rows ? applyFilters(mats.rows, filters) : []), [mats.rows, filters])
  const totalsRows = useMemo(() => inTotals(rows), [rows])
  const whRows = useMemo(() => (wh.rows ? applyFilters(wh.rows, filters) : []), [wh.rows, filters])
  const pipeRows = useMemo(() => (pipeline.rows ? applyFilters(pipeline.rows, filters) : []), [pipeline.rows, filters])

  const noStock = rows.filter((r) => r.has_stock === false)
  const byWh = useMemo(() => groupSum(whRows, 'warehouse', 'inventory_value_inr'), [whRows])
  // Quantity per warehouse and unit of measure. Units are never added together, so each unit is its own series.
  const qtyByUom = useMemo(() => {
    const acc = new Map<string, Map<string, number>>()
    for (const r of whRows) {
      const u = String(r.uom ?? '')
      const w = String(r.warehouse ?? '')
      const m = acc.get(u) ?? new Map<string, number>()
      m.set(w, (m.get(w) ?? 0) + Number(r.available_qty ?? 0))
      acc.set(u, m)
    }
    return [...acc.entries()].sort((a, b) => a[0].localeCompare(b[0]))
  }, [whRows])

  if (mats.error) return <ErrorNote message={mats.error} />
  if (mats.loading || !mats.rows) return <Skeleton rows={5} />

  const cols: Col[] = [
    { key: 'material_id', label: 'Material' },
    { key: 'material_description', label: 'Description' },
    { key: 'material_type', label: 'Type' },
    { key: 'material_group', label: 'Group', format: label },
    { key: 'warehouse', label: 'Warehouse' },
    { key: 'uom', label: 'UoM' },
    { key: 'available_qty', label: 'Available', align: 'right', format: (v, r) => qty(Number(v ?? 0), String(r.uom ?? '')) },
    { key: 'in_transit_qty', label: 'In transit', align: 'right', format: (v, r) => qty(Number(v ?? 0), String(r.uom ?? '')) },
    { key: 'on_order_qty', label: 'On order', align: 'right', format: (v, r) => qty(Number(v ?? 0), String(r.uom ?? '')) },
    { key: 'reserved_qty', label: 'Reserved', align: 'right', format: (v, r) => qty(Number(v ?? 0), String(r.uom ?? '')) },
    { key: 'blocked_qty', label: 'Blocked', align: 'right', format: (v, r) => qty(Number(v ?? 0), String(r.uom ?? '')) },
    {
      key: 'inventory_value_inr',
      label: 'Value',
      align: 'right',
      format: money,
      title: (v) => inrFull(Number(v ?? 0)),
    },
    {
      key: 'in_totals',
      label: 'In totals',
      format: (v) => (v === false ? 'No - excluded' : 'Yes'),
      tone: (v) => (v === false ? 'warn' : undefined),
    },
  ]

  const openByUomMap: Record<string, number> = {}
  for (const r of pipeRows) openByUomMap[String(r.uom)] = (openByUomMap[String(r.uom)] ?? 0) + Number(r.open_qty ?? 0)
  const openByUom = Object.entries(openByUomMap).map(([u, q]) => `${qty(q, u)}`).join(' | ')

  return (
    <div className="space-y-6">
      <SectionTitle
        title="Stock by warehouse"
        sub="What is held where, and what is on order."
      />
      <Details>Stock by warehouse with in-transit, on-order, reserved and blocked quantities, plus the open-order pipeline. Quantities stay in their own unit of measure.</Details>

      <div className="grid gap-4 grid-cols-1 sm:grid-cols-2 lg:grid-cols-4">
        <Tile label="Materials visible" value={String(rows.length)} sub={`${totalsRows.length} in totals, ${noStock.length} carry no stock`} />
        <Tile label="Warehouses" value={String(byWh.length)} sub="Storage locations holding stock" />
        <Tile
          label="Stock value"
          value={inrShort(sum(totalsRows, 'inventory_value_inr'))}
          title={inrFull(sum(totalsRows, 'inventory_value_inr'))}
          sub="Materials in totals only"
        />
        <Tile
          label="Open PO quantity"
          value={`${pipeRows.length} lines`}
          title="Open PO value in INR is not in the pipeline file; quantities stay per unit of measure"
          sub={openByUom || 'No open lines'}
          tone="accent"
        />
      </div>

      <Card>
        <SectionTitle
          title={view === 'value' ? 'Stock value by warehouse' : 'Stock quantity by warehouse'}
          sub={view === 'value' ? undefined : 'Available quantity per unit of measure. Units are never added together, so each unit has its own bar.'}
          right={
            <div className="flex gap-2" role="group" aria-label="Chart measure">
              <button className={`btn ${view === 'value' ? 'btn-primary' : ''}`} aria-pressed={view === 'value'} onClick={() => setView('value')}>
                Value
              </button>
              <button className={`btn ${view === 'qty' ? 'btn-primary' : ''}`} aria-pressed={view === 'qty'} onClick={() => setView('qty')}>
                Quantity
              </button>
            </div>
          }
        />
        {view === 'value' ? (
          <Chart
            ariaLabel="Stock value by warehouse"
            height={300}
            option={{
              tooltip: { trigger: 'axis', valueFormatter: (v: number) => inrFull(v) },
              grid: { left: 8, right: 56, top: 8, bottom: 8, containLabel: true },
              xAxis: { type: 'value', axisLabel: { formatter: (v: number) => inrShort(v) } },
              yAxis: { type: 'category', data: byWh.map((d) => d.key).reverse() },
              series: [{ type: 'bar', data: byWh.map((d) => d.value).reverse(), barMaxWidth: 22 }],
            }}
          />
        ) : (
          <Chart
            ariaLabel="Stock quantity by warehouse and unit of measure"
            height={Math.max(300, byWh.length * 56)}
            option={{
              tooltip: { trigger: 'axis', valueFormatter: (v: number) => num(v, 0) },
              legend: { top: 0 },
              grid: { left: 8, right: 56, top: 32, bottom: 8, containLabel: true },
              xAxis: { type: 'value', axisLabel: { formatter: (v: number) => num(v, 0) } },
              yAxis: { type: 'category', data: byWh.map((d) => d.key).reverse() },
              series: qtyByUom.map(([uom, m]) => ({
                name: uom,
                type: 'bar',
                barMaxWidth: 16,
                data: byWh.map((d) => m.get(d.key) ?? 0).reverse(),
              })),
            }}
          />
        )}
      </Card>

      <Card className="p-0">
        <div className="p-4 pb-0">
          <SectionTitle
            title="Material and stock register"
            sub="Materials with no stock are listed and marked; they are excluded from totals."
          />
        </div>
        <DataTable cols={cols} rows={rows} csvName="visibility_materials" />
      </Card>

      <Note>
        Pipeline lines carry a promised date; a below-ROP material already covered by the pipeline is flagged on the PR advice screen.
      </Note>
    </div>
  )
}
