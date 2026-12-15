import { useApp } from '../app/state'
import { useTable } from '../data/useTable'
import { inTotals, sum, applyFilters } from '../data/selectors'
import { Badge, Card, Note, SectionTitle, Skeleton, Tile } from '../components/ui'
import { dateStr, dateTimeStr, inrFull, inrShort, num } from '../data/format'
import { downloadCsv } from '../data/format'
import { useMemo } from 'react'

const PROCESSES: { id: string; label: string; file: string }[] = [
  { id: 'stock-status', label: 'Stock status', file: 'insight_stock_status.json' },
  { id: 'idle', label: 'SM / NM / Obsolete', file: 'insight_sm_nm_obsolete.json' },
  { id: 'pr', label: 'PR advice', file: 'insight_pr_advice.json' },
  { id: 'alerts', label: 'Alerts', file: 'insight_alerts.json' },
  { id: 'planning', label: 'ROP review', file: 'insight_rop_review.json' },
  { id: 'budget', label: 'Budget vs actual', file: 'insight_budget_vs_actual.json' },
  { id: 'kpis', label: 'KPIs', file: 'insight_kpis.json' },
  { id: 'requirements', label: 'Requirement forecast', file: 'requirement_forecast.json' },
]

export function Reports() {
  const { manifest, filters, go } = useApp()
  const mats = useTable('materials.json')
  const status = useTable('insight_stock_status.json')
  const alerts = useTable('insight_alerts.json')
  const advice = useTable('insight_pr_advice.json')

  const rows = useMemo(() => (mats.rows ? applyFilters(inTotals(mats.rows), filters) : []), [mats.rows, filters])

  if (mats.loading) return <Skeleton rows={4} />

  const value = sum(rows, 'inventory_value_inr')
  const excess = sum(rows, 'excess_value_inr')

  return (
    <div className="space-y-6">
      <SectionTitle
        title="Reports"
        sub="A printable summary and a printable report per process. Every table in the dashboard also exports to CSV from its own toolbar."
        right={
          <button className="btn btn-primary no-print" onClick={() => window.print()}>
            Print this summary
          </button>
        }
      />

      <Card>
        <SectionTitle title="Overall summary" />
        <div className="grid gap-4 grid-cols-1 sm:grid-cols-2 lg:grid-cols-4">
          <Tile label="Data as of" value={dateStr(manifest?.asOfDate)} sub={`Plant ${manifest?.plant ?? '--'}`} />
          <Tile label="Gross inventory value" value={inrShort(value)} title={inrFull(value)} sub={`${rows.length} materials in totals`} />
          <Tile label="Excess value" value={inrShort(excess)} title={inrFull(excess)} sub="Overstock items only" tone="warn" />
          <Tile label="Open alerts" value={String((alerts.rows ?? []).length)} sub={`${(advice.rows ?? []).length} PR recommendations`} />
        </div>
        <dl className="mt-4 text-sm grid gap-2 sm:grid-cols-2">
          <div className="flex justify-between border-b border-line py-1">
            <dt className="text-muted">Last refresh</dt>
            <dd className="num text-fg">{dateTimeStr(manifest?.refresh.lastRefresh)}</dd>
          </div>
          <div className="flex justify-between border-b border-line py-1">
            <dt className="text-muted">Next refresh</dt>
            <dd className="num text-fg">{dateTimeStr(manifest?.refresh.nextRefresh)}</dd>
          </div>
          <div className="flex justify-between border-b border-line py-1">
            <dt className="text-muted">Materials with no stock (excluded from totals)</dt>
            <dd className="num text-fg">{(mats.rows ?? []).filter((r) => r.has_stock === false).length}</dd>
          </div>
          <div className="flex justify-between border-b border-line py-1">
            <dt className="text-muted">Stock status rows</dt>
            <dd className="num text-fg">{(status.rows ?? []).length}</dd>
          </div>
          <div className="flex justify-between border-b border-line py-1">
            <dt className="text-muted">Published files</dt>
            <dd className="num text-fg">{manifest?.files.length ?? 0}</dd>
          </div>
          <div className="flex justify-between border-b border-line py-1">
            <dt className="text-muted">Rule vs flag mismatches</dt>
            <dd className="num text-fg">{num(Object.values(manifest?.ruleMismatches ?? {}).reduce((a, b) => a + b, 0), 0)}</dd>
          </div>
        </dl>
        <Note>{manifest?.disclaimer}</Note>
      </Card>

      <Card>
        <SectionTitle title="Report per process" sub="Open the screen and print it, or export its underlying file as CSV." />
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {PROCESSES.map((p) => (
            <div key={p.id} className="rounded border border-line p-3 flex items-center justify-between gap-2">
              <div className="min-w-0">
                <p className="text-sm font-medium text-fg truncate">{p.label}</p>
                <p className="text-xs text-faint truncate">{p.file}</p>
              </div>
              <button className="btn no-print" onClick={() => go(p.id)}>
                Open
              </button>
            </div>
          ))}
        </div>
      </Card>

      <Card>
        <SectionTitle title="Data manifest" right={<Badge tone="neutral">{manifest?.source.database} via {manifest?.source.via}</Badge>} />
        <div className="flex flex-wrap gap-2">
          <button
            className="btn"
            onClick={() =>
              downloadCsv(
                'manifest_files',
                ['File', 'Rows', 'Bytes', 'Source'],
                (manifest?.files ?? []).map((f) => [f.file, f.rows, f.bytes, f.source]),
              )
            }
          >
            Export file manifest as CSV
          </button>
          <button
            className="btn"
            onClick={() =>
              downloadCsv('manifest_checks', ['Check', 'OK', 'Detail'], (manifest?.checks ?? []).map((c) => [c.name, c.ok, c.detail]))
            }
          >
            Export checks as CSV
          </button>
        </div>
        <ul className="mt-3 text-xs text-muted space-y-1 max-h-48 overflow-y-auto">
          {(manifest?.checks ?? []).map((c) => (
            <li key={c.name}>
              <span className={c.ok ? 'text-good' : 'text-bad'}>{c.ok ? 'PASS' : 'FAIL'}</span> {c.name} {c.detail && `· ${c.detail}`}
            </li>
          ))}
        </ul>
      </Card>
    </div>
  )
}
