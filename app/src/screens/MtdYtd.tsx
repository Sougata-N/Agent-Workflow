import { useMemo } from 'react'
import { useApp } from '../app/state'
import { useTable } from '../data/useTable'
import { applyFilters } from '../data/selectors'
import { Card, ErrorNote, Note, SectionTitle, Skeleton, Tile, Badge } from '../components/ui'
import { Chart } from '../components/Chart'
import { DataTable, type Col } from '../components/DataTable'
import { fiscalHalf, fiscalYear, inrFull, inrShort, qty } from '../data/format'
import type { Row } from '../data/types'

/** Quantities are reported per unit of measure and never added across units. */
export function MtdYtd() {
  const { filters, manifest } = useApp()
  const cons = useTable('consumption_daily.json')
  const mats = useTable('materials.json')
  const grs = useTable('grs.json')

  const asOf = manifest?.asOfDate ?? '2025-12-31'
  const month = asOf.slice(0, 7)
  const fy = fiscalYear(asOf)
  const fyStart = `${fy.slice(2, 6)}-04-01`

  const matIndex = useMemo(() => {
    const m = new Map<string, Row>()
    for (const r of mats.rows ?? []) m.set(String(r.material_id), r)
    return m
  }, [mats.rows])

  const filteredMatIds = useMemo(() => {
    if (!mats.rows) return null
    return new Set(applyFilters(mats.rows, filters).map((r) => String(r.material_id)))
  }, [mats.rows, filters])

  const rows = useMemo(() => {
    if (!cons.rows || !filteredMatIds) return []
    return cons.rows.filter((r) => filteredMatIds.has(String(r.material_id)))
  }, [cons.rows, filteredMatIds])

  const mtd = useMemo(() => perUom(rows.filter((r) => String(r.posting_date).startsWith(month))), [rows, month])
  const ytd = useMemo(
    () => perUom(rows.filter((r) => String(r.posting_date) >= fyStart && String(r.posting_date) <= asOf)),
    [rows, fyStart, asOf],
  )

  const monthly = useMemo(() => monthlySeries(rows), [rows])

  const receiptsMtd = useMemo(() => {
    const g = (grs.rows ?? []).filter((r) => String(r.posting_date ?? '').startsWith(month) && (!filteredMatIds || filteredMatIds.has(String(r.material_id))))
    return perUomCol(g, 'received_qty')
  }, [grs.rows, month, filteredMatIds])


  const uomCols: Col[] = [
    { key: 'uom', label: 'Unit of measure' },
    { key: 'mtd', label: `MTD (${month})`, align: 'right', format: (v, r) => qty(Number(v ?? 0), String(r.uom ?? '')) },
    { key: 'ytd', label: `FYTD (${fy}, from 01 Apr)`, align: 'right', format: (v, r) => qty(Number(v ?? 0), String(r.uom ?? '')) },
    { key: 'receipts', label: 'Receipts MTD', align: 'right', format: (v, r) => qty(Number(v ?? 0), String(r.uom ?? '')) },
  ]

  const uoms = [...new Set([...Object.keys(mtd), ...Object.keys(ytd), ...Object.keys(receiptsMtd)])].sort()
  const table: Row[] = uoms.map((u) => ({ uom: u, mtd: mtd[u] ?? 0, ytd: ytd[u] ?? 0, receipts: receiptsMtd[u] ?? 0 }))

  const valueYtd = useMemo(() => {
    let v = 0
    for (const r of rows) {
      if (String(r.posting_date) < fyStart || String(r.posting_date) > asOf) continue
      const m = matIndex.get(String(r.material_id))
      v += Number(r.net_qty ?? 0) * Number(m?.unit_cost_inr ?? 0)
    }
    return v
  }, [rows, matIndex, fyStart, asOf])

  if (cons.error) return <ErrorNote message={cons.error} />
  if (cons.loading || mats.loading) return <Skeleton rows={5} />

  return (
    <div className="space-y-6">
      <SectionTitle
        title="Month to date and year to date"
        sub={`Net consumption (261 issues less 262 returns) for the current month ${month} and fiscal year ${fy} (Apr-Mar). Quantities are shown per unit of measure* and never added across units.`}
        right={<Badge tone="warn">UoM split assumed* - HZL to confirm reporting unit</Badge>}
      />

      <div className="grid gap-4 grid-cols-1 sm:grid-cols-2 lg:grid-cols-4">
        <Tile label="Fiscal year" value={fy} sub={`Half: ${fiscalHalf(asOf)}`} />
        <Tile label="Units of measure in play" value={String(uoms.length)} sub={uoms.join(', ') || '--'} />
        <Tile label="FYTD consumption value" value={inrShort(valueYtd)} title={inrFull(valueYtd)} sub="Net qty × unit cost" />
        <Tile label="Consumption lines" value={String(rows.length)} sub="Daily rows after filters" />
      </div>

      <Card>
        <SectionTitle title="Net consumption quantity by month, per unit of measure" />
        <Chart
          ariaLabel="Net consumption quantity by month per unit of measure"
          height={300}
          option={{
            tooltip: { trigger: 'axis' },
            legend: { top: 0 },
            xAxis: { type: 'category', data: monthly.months },
            yAxis: { type: 'value' },
            series: monthly.series.map((s) => ({ name: s.uom, type: 'bar', stack: undefined, data: s.data })),
          }}
        />
        <Note>Separate series per unit of measure - a stacked total would add incompatible units.</Note>
      </Card>

      <Card className="p-0">
        <div className="p-4 pb-0">
          <SectionTitle title="MTD / FYTD by unit of measure" />
        </div>
        <DataTable cols={uomCols} rows={table} csvName="mtd_ytd_by_uom" emptyText="No consumption rows for the current filters." />
      </Card>
    </div>
  )
}

function perUom(rows: Row[]): Record<string, number> {
  return perUomCol(rows, 'net_qty')
}

function perUomCol(rows: Row[], col: string): Record<string, number> {
  const o: Record<string, number> = {}
  for (const r of rows) {
    const u = String(r.uom ?? '')
    o[u] = (o[u] ?? 0) + Number(r[col] ?? 0)
  }
  for (const k of Object.keys(o)) o[k] = Number(o[k].toFixed(3))
  return o
}

function monthlySeries(rows: Row[]): { months: string[]; series: { uom: string; data: number[] }[] } {
  const months = new Set<string>()
  const acc = new Map<string, Map<string, number>>()
  for (const r of rows) {
    const m = String(r.posting_date ?? '').slice(0, 7)
    if (!m) continue
    months.add(m)
    const u = String(r.uom ?? '')
    if (!acc.has(u)) acc.set(u, new Map())
    const mm = acc.get(u)!
    mm.set(m, (mm.get(m) ?? 0) + Number(r.net_qty ?? 0))
  }
  const ms = [...months].sort()
  return { months: ms, series: [...acc.entries()].map(([uom, mm]) => ({ uom, data: ms.map((m) => Number((mm.get(m) ?? 0).toFixed(3))) })) }
}
