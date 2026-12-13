import { useMemo, useState } from 'react'
import { useApp } from '../app/state'
import { useTable } from '../data/useTable'
import { applyFilters, groupCount } from '../data/selectors'
import { Badge, Card, ErrorNote, SectionTitle, Skeleton, Tile } from '../components/ui'
import { Chart } from '../components/Chart'
import { DataTable, type Col } from '../components/DataTable'

export function Alerts() {
  const { filters } = useApp()
  const t = useTable('insight_alerts.json')
  const [sev, setSev] = useState('ALL')
  const [basis, setBasis] = useState('ALL')
  const [type, setType] = useState('ALL')

  const all = useMemo(() => (t.rows ? applyFilters(t.rows, filters) : []), [t.rows, filters])
  const rows = useMemo(
    () =>
      all.filter(
        (r) =>
          (sev === 'ALL' || String(r.severity) === sev) &&
          (basis === 'ALL' || String(r.basis) === basis) &&
          (type === 'ALL' || String(r.alert_type) === type),
      ),
    [all, sev, basis, type],
  )

  if (t.error) return <ErrorNote message={t.error} />
  if (t.loading || !t.rows) return <Skeleton rows={4} />

  const byType = groupCount(all, 'alert_type')
  const types = byType.map((b) => b.key)
  const high = all.filter((r) => String(r.severity) === 'High').length
  const predictions = all.filter((r) => String(r.basis) === 'Prediction').length

  const cols: Col[] = [
    { key: 'severity', label: 'Severity', tone: (v) => (String(v) === 'High' ? 'bad' : String(v) === 'Medium' ? 'warn' : undefined) },
    { key: 'alert_type', label: 'Alert' },
    { key: 'basis', label: 'Basis' },
    { key: 'material_id', label: 'Material' },
    { key: 'material_description', label: 'Description' },
    { key: 'material_type', label: 'Type' },
    { key: 'owner', label: 'Owner' },
    { key: 'action', label: 'Action' },
    { key: 'detail', label: 'Detail' },
  ]

  return (
    <div className="space-y-6">
      <SectionTitle
        title="Alerts"
        sub="Every alert carries a severity, an owner, the action to take, and whether it comes from a rule or a prediction."
        right={<Badge tone="info">Rule and Prediction separated</Badge>}
      />

      <div className="grid gap-4 grid-cols-1 sm:grid-cols-2 lg:grid-cols-4">
        <Tile label="Alerts" value={String(all.length)} sub="After the global filters" />
        <Tile label="High severity" value={String(high)} tone="bad" />
        <Tile label="From predictions" value={String(predictions)} sub={`${all.length - predictions} rule-based`} tone="warn" />
        <Tile label="Alert types" value={String(byType.length)} />
      </div>

      <Card>
        <SectionTitle title="Alerts by type" />
        <Chart
          ariaLabel="Alert count by type"
          height={320}
          option={{
            tooltip: { trigger: 'axis' },
            grid: { left: 8, right: 24, top: 8, bottom: 8, containLabel: true },
            xAxis: { type: 'value', name: 'alerts' },
            yAxis: { type: 'category', data: byType.map((b) => b.key).reverse() },
            series: [{ type: 'bar', barMaxWidth: 20, data: byType.map((b) => b.value).reverse() }],
          }}
        />
      </Card>

      <Card className="p-0">
        <div className="p-4 pb-0 flex flex-wrap items-end gap-3">
          <SectionTitle title="Alert list" />
          <div className="flex flex-wrap gap-3 ml-auto pb-3">
            <select className="ctl" aria-label="Severity" value={sev} onChange={(e) => setSev(e.target.value)}>
              <option value="ALL">All severities</option>
              <option value="High">High</option>
              <option value="Medium">Medium</option>
              <option value="Low">Low</option>
            </select>
            <select className="ctl" aria-label="Basis" value={basis} onChange={(e) => setBasis(e.target.value)}>
              <option value="ALL">Rule and prediction</option>
              <option value="Rule">Rule</option>
              <option value="Prediction">Prediction</option>
            </select>
            <select className="ctl" aria-label="Alert type" value={type} onChange={(e) => setType(e.target.value)}>
              <option value="ALL">All types</option>
              {types.map((x) => (
                <option key={x} value={x}>
                  {x}
                </option>
              ))}
            </select>
          </div>
        </div>
        <DataTable cols={cols} rows={rows} csvName="alerts" pageSize={25} emptyText="No alerts match these filters." />
      </Card>
    </div>
  )
}
