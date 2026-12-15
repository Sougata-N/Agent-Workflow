import { useDoc } from '../data/useTable'
import { Badge, Card, ErrorNote, Note, SectionTitle, Skeleton, Tile } from '../components/ui'
import { DataTable, type Col } from '../components/DataTable'
import { num, pct } from '../data/format'
import type { Row } from '../data/types'

interface PocItem {
  item: string
  metric: string
  predicted_vs_actual_pct?: number
  target_pct?: number
  meets_90?: boolean
  note?: string
  detail?: string
  covered?: number
  pairs?: number
  backtest?: { horizon: string; horizon_end: string; tp: number; fp: number; fn: number; precision: number; recall: number }[]
}

interface Doc {
  poc_items: PocItem[]
  label_scores: Record<string, { found: number; missed: number; false_alarms: number; label_count: number; note?: string }>
  reduction_vs_target: { target_pct: number; note: string }
}

export function Poc() {
  const d = useDoc<Doc>('insight_poc.json')
  if (d.error) return <ErrorNote message={d.error} />
  if (d.loading || !d.data) return <Skeleton rows={4} />

  const items = d.data.poc_items
  const met = items.filter((i) => i.meets_90 === true).length
  const needInputs = items.filter((i) => i.note)

  const scoreRows: Row[] = Object.entries(d.data.label_scores).map(([k, v]) => ({
    area: k,
    found: v.found,
    missed: v.missed,
    false_alarms: v.false_alarms,
    label_count: v.label_count,
    recall: v.label_count ? v.found / v.label_count : null,
    note: v.note ?? '',
  }))

  const scoreCols: Col[] = [
    { key: 'area', label: 'Scored area' },
    { key: 'label_count', label: 'Labels', align: 'right' },
    { key: 'found', label: 'Found', align: 'right', tone: () => 'good' },
    { key: 'missed', label: 'Missed', align: 'right', tone: (v) => (Number(v ?? 0) > 0 ? 'bad' : undefined) },
    { key: 'false_alarms', label: 'False alarms', align: 'right', tone: (v) => (Number(v ?? 0) > 0 ? 'warn' : undefined) },
    { key: 'recall', label: 'Recall', align: 'right', format: (v) => (v === null ? '--' : pct(Number(v) * 100, 1)) },
    { key: 'note', label: 'Note' },
  ]

  const bt = items.find((i) => i.backtest)?.backtest ?? []
  const btRows: Row[] = bt as unknown as Row[]
  const btCols: Col[] = [
    { key: 'horizon', label: 'Horizon' },
    { key: 'horizon_end', label: 'Horizon end' },
    { key: 'tp', label: 'True positives', align: 'right' },
    { key: 'fp', label: 'False positives', align: 'right' },
    { key: 'fn', label: 'False negatives', align: 'right' },
    { key: 'precision', label: 'Precision', align: 'right', format: (v) => pct(Number(v ?? 0) * 100, 1) },
    { key: 'recall', label: 'Recall', align: 'right', format: (v) => pct(Number(v ?? 0) * 100, 1) },
  ]

  return (
    <div className="space-y-6">
      <SectionTitle
        title="Proof of concept results"
        sub="Oct-Dec 2025, predicted against actual, measured against the 90% target. Where HZL input is needed to score an item, it is listed instead of assumed."
        right={<Badge tone="info">Backtest, prior data only</Badge>}
      />

      <div className="grid gap-4 grid-cols-1 sm:grid-cols-2 lg:grid-cols-4">
        <Tile label="POC items" value={String(items.length)} sub="Items 1, 2, 4, 5, 8, 10 and understock" />
        <Tile label="Meeting the 90% target" value={String(met)} sub="Scored items only" tone={met > 0 ? 'good' : 'warn'} />
        <Tile label="Awaiting HZL inputs" value={String(needInputs.length)} sub="Cannot be scored without HZL labels" tone="warn" />
        <Tile label="Reduction target" value={pct(d.data.reduction_vs_target.target_pct, 0)} sub="Inventory reduction against target" />
      </div>

      <Card>
        <SectionTitle title="Item by item" />
        <ul className="divide-y divide-line">
          {items.map((i) => (
            <li key={i.item} className="py-3 flex flex-wrap items-baseline gap-x-3 gap-y-1">
              <span className="font-medium text-fg">{i.item}</span>
              <span className="text-sm text-muted">{i.metric}</span>
              {i.predicted_vs_actual_pct !== undefined && (
                <span className="num text-sm font-medium" title="Predicted versus actual">
                  {pct(i.predicted_vs_actual_pct, 1)} vs target {pct(i.target_pct ?? 90, 0)}
                </span>
              )}
              {i.meets_90 !== undefined && <Badge tone={i.meets_90 ? 'good' : 'bad'}>{i.meets_90 ? 'Meets 90%' : 'Below 90%'}</Badge>}
              {i.covered !== undefined && <span className="num text-sm text-muted">{num(i.covered, 0)} items covered</span>}
              {i.pairs !== undefined && <span className="num text-sm text-muted">{num(i.pairs, 0)} pairs</span>}
              {i.detail && <span className="text-xs text-muted w-full">{i.detail}</span>}
              {i.note && <span className="text-xs text-warn w-full">HZL input needed: {i.note}</span>}
            </li>
          ))}
        </ul>
      </Card>

      {btRows.length > 0 && (
        <Card className="p-0">
          <div className="p-4 pb-0">
            <SectionTitle title="Predicted SM / NM backtest" right={<Badge tone="info">Backtest</Badge>} />
          </div>
          <DataTable cols={btCols} rows={btRows} csvName="poc_predicted_sm_nm_backtest" />
        </Card>
      )}

      <Card className="p-0">
        <div className="p-4 pb-0">
          <SectionTitle
            title="Label scores for areas 3, 4 and 10"
            sub="Found, missed and false alarms against the supplied test-case labels. Labels are used for scoring only and never drive a classification."
          />
        </div>
        <DataTable cols={scoreCols} rows={scoreRows} csvName="poc_label_scores" />
      </Card>

      <Note>{d.data.reduction_vs_target.note}</Note>
    </div>
  )
}
