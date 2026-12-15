import { useMemo } from 'react'
import { useApp } from '../app/state'
import { useTable } from '../data/useTable'
import { applyFilters, groupCount } from '../data/selectors'
import { Card, ErrorNote, Note, SectionTitle, Skeleton, Tile, Details } from '../components/ui'
import { Chart } from '../components/Chart'
import { DataTable, type Col } from '../components/DataTable'
import { num } from '../data/format'

export function Criticality() {
  const { filters } = useApp()
  const t = useTable('insight_criticality_score.json')
  const rows = useMemo(() => (t.rows ? applyFilters(t.rows, filters) : []), [t.rows, filters])

  if (t.error) return <ErrorNote message={t.error} />
  if (t.loading || !t.rows) return <Skeleton rows={4} />

  const weights = (t.meta as unknown as { weights?: Record<string, number> } | null)?.weights ?? {}
  const byLevel = groupCount(rows, 'criticality_level')
  const lvl = (k: string) => byLevel.find((b) => b.key === k)?.value ?? 0

  const cols: Col[] = [
    { key: 'material_id', label: 'Material' },
    { key: 'material_description', label: 'Description' },
    { key: 'material_type', label: 'Type' },
    { key: 'material_criticality', label: 'Material criticality' },
    { key: 'material_crit_weight', label: 'Material weight', align: 'right', format: (v) => num(Number(v ?? 0), 2) },
    { key: 'stockout_risk', label: 'Stockout risk', align: 'right', format: (v) => num(Number(v ?? 0), 2) },
    { key: 'cover_vs_lead', label: 'Cover vs lead time', align: 'right', format: (v) => num(Number(v ?? 0), 2) },
    { key: 'shutdown_weight', label: 'Shutdown weight', align: 'right', format: (v) => num(Number(v ?? 0), 2) },
    { key: 'criticality_score', label: 'Score', align: 'right', format: (v) => num(Number(v ?? 0), 3) },
    { key: 'criticality_level', label: 'Level', tone: (v) => (String(v) === 'High' ? 'bad' : String(v) === 'Medium' ? 'warn' : 'good') },
    { key: 'lead_time_mean_days', label: 'Lead time (d)', align: 'right', format: (v) => num(Number(v ?? 0), 1) },
    { key: 'days_on_hand', label: 'DOH (d)', align: 'right', format: (v) => num(Number(v ?? 0), 1) },
    { key: 'shutdown_material', label: 'Shutdown material' },
  ]

  return (
    <div className="space-y-6">
      <SectionTitle
        title="Criticality"
        sub="Which spares matter most to operations?"
      />
      <Details>High, Medium or Low with a composite score from material and equipment criticality, stockout risk, cover against lead time, and shutdown relevance.</Details>

      <div className="grid gap-4 grid-cols-1 sm:grid-cols-2 lg:grid-cols-4">
        <Tile label="High" value={String(lvl('High'))} unit="materials" tone="bad" />
        <Tile label="Medium" value={String(lvl('Medium'))} unit="materials" tone="warn" />
        <Tile label="Low" value={String(lvl('Low'))} unit="materials" tone="good" />
        <Tile
          label="Score weights"
          value={Object.entries(weights).map(([k, v]) => `${k} ${v}`).join(' · ') || '--'}
          sub="Published weighting"
        />
      </div>

      <Card>
        <SectionTitle title="Materials by criticality level" />
        <Chart
          ariaLabel="Material count by criticality level"
          height={260}
          option={{
            tooltip: { trigger: 'axis' },
            xAxis: { type: 'category', data: byLevel.map((b) => b.key) },
            yAxis: { type: 'value', name: 'materials' },
            series: [{ type: 'bar', barMaxWidth: 48, data: byLevel.map((b) => b.value) }],
          }}
        />
      </Card>

      <Card className="p-0">
        <div className="p-4 pb-0">
          <SectionTitle title="Criticality detail" />
        </div>
        <DataTable cols={cols} rows={rows} csvName="criticality_score" pageSize={20} />
      </Card>

      <Note>Equipment criticality enters through the shutdown and stockout components of the published score.</Note>
    </div>
  )
}
