import { useMemo, useState } from 'react'
import { useApp } from '../app/state'
import { useTable } from '../data/useTable'
import { applyFilters, groupCount } from '../data/selectors'
import { Badge, Card, ErrorNote, Note, SectionTitle, SimulatedTag, Skeleton, Tile } from '../components/ui'
import { DataTable, type Col } from '../components/DataTable'
import { dateStr } from '../data/format'

const RECIPIENTS: Record<string, string[]> = {
  Buyer: ['buyer.spares@hzl.example', 'Stores purchasing group'],
  'Stores officer': ['stores.officer@hzl.example', 'Warehouse supervisors'],
  Planner: ['planning.spares@hzl.example'],
  'Maintenance planner': ['maintenance.planning@hzl.example'],
  'Finance controller': ['finance.controller@hzl.example'],
}

export function Notifications() {
  const { filters, manifest } = useApp()
  const t = useTable('insight_alerts.json')
  const [sel, setSel] = useState<number>(0)

  const rows = useMemo(() => {
    const a = t.rows ? applyFilters(t.rows, filters) : []
    const order = { High: 0, Medium: 1, Low: 2 } as Record<string, number>
    return [...a].sort((x, y) => (order[String(x.severity)] ?? 3) - (order[String(y.severity)] ?? 3))
  }, [t.rows, filters])

  if (t.error) return <ErrorNote message={t.error} />
  if (t.loading || !t.rows) return <Skeleton rows={4} />

  const byOwner = groupCount(rows, 'owner')
  const n = rows[Math.min(sel, Math.max(0, rows.length - 1))]
  const owner = String(n?.owner ?? '')
  const recipients = RECIPIENTS[owner] ?? ['Role mailbox not mapped - HZL to confirm*']

  const cols: Col[] = [
    { key: 'severity', label: 'Severity', tone: (v) => (String(v) === 'High' ? 'bad' : String(v) === 'Medium' ? 'warn' : undefined) },
    { key: 'alert_type', label: 'Notification' },
    { key: 'material_id', label: 'Material' },
    { key: 'material_description', label: 'Description' },
    { key: 'owner', label: 'Owner role' },
    { key: 'action', label: 'Action' },
    { key: 'basis', label: 'Basis' },
    { key: 'detail', label: 'Detail' },
  ]

  const subject = n ? `[${String(n.severity)}] ${String(n.alert_type)} - ${String(n.material_id)}` : ''
  const body = n
    ? `${String(n.material_description)} (${String(n.material_id)}, ${String(n.material_type)})\n\n${String(n.detail)}\n\nAction: ${String(n.action)}\nOwner: ${owner}\nBasis: ${String(n.basis)}\nData as of: ${dateStr(manifest?.asOfDate)}\n\nHZL AI inventory control - plant HZL_DEMO_01. Simulated - not connected.`
    : ''

  return (
    <div className="space-y-6">
      <SectionTitle
        title="Notification centre"
        sub="Every notification carries a severity, an owner role, the action and the recipients. Push and email previews are shown; nothing is sent."
        right={<SimulatedTag />}
      />

      <div className="grid gap-4 grid-cols-1 sm:grid-cols-2 lg:grid-cols-4">
        <Tile label="Notifications" value={String(rows.length)} sub="After the global filters" />
        <Tile label="High severity" value={String(rows.filter((r) => String(r.severity) === 'High').length)} tone="bad" />
        <Tile label="Owner roles" value={String(byOwner.length)} sub={byOwner.map((b) => b.key).slice(0, 3).join(', ')} />
        <Tile label="Delivery" value="Simulated" sub="Not connected to mail or push" tone="warn" />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <SectionTitle title="Push preview" right={<Badge tone="warn">Simulated - not connected</Badge>} />
          <div className="rounded border border-line bg-surface2 p-4 max-w-sm">
            <p className="text-xs text-faint mb-1">HZL AI inventory control · now</p>
            <p className="text-sm font-semibold text-fg">{subject || 'No notification selected'}</p>
            <p className="text-sm text-muted mt-1 line-clamp-3">{n ? String(n.detail) : ''}</p>
            <p className="text-xs text-accent mt-2">{n ? String(n.action) : ''}</p>
          </div>
          <div className="mt-3">
            <label className="text-xs text-muted" htmlFor="notif-pick">
              Preview notification
            </label>
            <select id="notif-pick" className="ctl w-full mt-1" value={sel} onChange={(e) => setSel(Number(e.target.value))}>
              {rows.slice(0, 200).map((r, i) => (
                <option key={i} value={i}>
                  [{String(r.severity)}] {String(r.alert_type)} - {String(r.material_id)}
                </option>
              ))}
            </select>
          </div>
        </Card>

        <Card>
          <SectionTitle title="Email preview" right={<Badge tone="warn">Simulated - not connected</Badge>} />
          <div className="rounded border border-line bg-surface2 p-4 text-sm">
            <p className="text-xs text-faint">To</p>
            <p className="text-fg">{recipients.join(', ')}</p>
            <p className="text-xs text-faint mt-2">Subject</p>
            <p className="text-fg font-medium">{subject || '--'}</p>
            <p className="text-xs text-faint mt-2">Body</p>
            <pre className="whitespace-pre-wrap text-muted text-xs mt-1 font-sans">{body || '--'}</pre>
          </div>
          <Note>Recipients are mapped by owner role. No message is sent from this dashboard.</Note>
        </Card>
      </div>

      <Card className="p-0">
        <div className="p-4 pb-0">
          <SectionTitle title="Notification list" />
        </div>
        <DataTable cols={cols} rows={rows} csvName="notifications" pageSize={20} onRowClick={(r) => setSel(rows.indexOf(r))} />
      </Card>
    </div>
  )
}
