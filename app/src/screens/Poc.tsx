import { useDoc, useTable } from '../data/useTable'
import { Badge, Card, ErrorNote, SectionTitle, Skeleton, Tile } from '../components/ui'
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

const ITEM: Record<string, string> = {
  '1 Inventory forecast': 'Inventory forecast, next 3 months',
  '2 Stock status (over/understock/DOH)': 'Overstock and high holdings',
  '4 Predicted SM/NM': 'Potential slow and non-moving spares',
  '5 PR advice': 'PR date and quantity',
  '8 MRP eligibility': 'MRP eligibility',
  '10 Duplicates': 'Duplicate material codes',
  Understock: 'Understock',
}

const AREA: Record<string, string> = {
  '3_SM': 'Slow-moving',
  '3_NM': 'Non-moving',
  '3_OBSOLETE': 'Obsolete',
  '4_predicted_sm_nm_vs_declining': 'Predicted slow or non-moving',
  '10_duplicates': 'Duplicate codes',
}

export function Poc() {
  const d = useDoc<Doc>('insight_poc.json')
  const opp = useTable('insight_opportunity.json')
  if (d.error) return <ErrorNote message={d.error} />
  if (d.loading || !d.data) return <Skeleton rows={4} />

  const items = d.data.poc_items
  const inv = items.find((i) => i.predicted_vs_actual_pct !== undefined)?.predicted_vs_actual_pct
  const idle = ['3_SM', '3_NM', '3_OBSOLETE'].map((k) => d.data!.label_scores[k]).filter(Boolean)
  const found = idle.reduce((a, l) => a + l.found, 0)
  const labelled = idle.reduce((a, l) => a + l.label_count, 0)
  const oppPct = (opp.meta?.summary as { opportunity_pct_of_inventory?: number } | undefined)?.opportunity_pct_of_inventory
  const needInputs = items.filter((i) => i.note)

  const scoreRows: Row[] = Object.entries(d.data.label_scores).map(([k, v]) => ({
    area: AREA[k] ?? k,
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
    { key: 'recall', label: 'Cases caught', align: 'right', format: (v) => (v === null ? '--' : pct(Number(v) * 100, 1)) },
    { key: 'note', label: 'Note' },
  ]

  const bt = items.find((i) => i.backtest)?.backtest ?? []
  const btRows: Row[] = bt as unknown as Row[]
  const btCols: Col[] = [
    { key: 'horizon', label: 'Horizon' },
    { key: 'horizon_end', label: 'Horizon end' },
    { key: 'tp', label: 'Correctly predicted', align: 'right' },
    { key: 'fp', label: 'Flagged, stayed active', align: 'right' },
    { key: 'fn', label: 'Missed', align: 'right' },
    { key: 'precision', label: 'Flags that were right', align: 'right', format: (v) => pct(Number(v ?? 0) * 100, 1) },
    { key: 'recall', label: 'Cases caught', align: 'right', format: (v) => pct(Number(v ?? 0) * 100, 1) },
  ]

  return (
    <div className="space-y-6">
      <SectionTitle
        title="Proof of concept results"
        sub="The seven POC insights, measured against the 90% accuracy target and the 10% reduction target."
      />

      <div className="grid gap-4 grid-cols-1 sm:grid-cols-2 lg:grid-cols-4">
        <Tile label="Inventory forecast accuracy" value={inv ? pct(inv, 1) : '--'} sub="Last three months · target 90%" tone="good" />
        <Tile label="Slow, non-moving and obsolete" value={`${found} of ${labelled}`} sub="Known cases identified" tone="good" />
        <Tile label="To be scored on live data" value={String(needInputs.length)} sub="Need actual records to compare against" />
        <Tile label="Reduction opportunity" value={oppPct === undefined ? '--' : pct(oppPct, 1)} sub={`Of inventory · target ${pct(d.data.reduction_vs_target.target_pct, 0)}`} tone="good" />
      </div>

      <Card>
        <SectionTitle title="The seven insights" />
        <ul className="divide-y divide-line">
          {items.map((i) => (
            <li key={i.item} className="py-3 flex flex-wrap items-baseline gap-x-3 gap-y-1">
              <span className="font-medium text-fg" title={i.metric}>
                {ITEM[i.item] ?? i.item}
              </span>
              {i.predicted_vs_actual_pct !== undefined && (
                <span className="num text-sm font-medium" title="Predicted versus actual">
                  {pct(i.predicted_vs_actual_pct, 1)} vs target {pct(i.target_pct ?? 90, 0)}
                </span>
              )}
              {i.meets_90 !== undefined && <Badge tone={i.meets_90 ? 'good' : 'bad'}>{i.meets_90 ? 'Meets 90%' : 'Below 90%'}</Badge>}
              {i.covered !== undefined && <span className="num text-sm text-muted">{num(i.covered, 0)} recommendations</span>}
              {i.pairs !== undefined && <span className="num text-sm text-muted">{num(i.pairs, 0)} candidate pairs</span>}
              {i.detail && <span className="text-xs text-muted w-full">{i.detail}</span>}
              {i.note && <Badge tone="neutral">To be scored on live data</Badge>}
              {i.backtest && <span className="text-sm text-muted">detail below</span>}
            </li>
          ))}
        </ul>
      </Card>

      {btRows.length > 0 && (
        <Card className="p-0">
          <div className="p-4 pb-0">
            <SectionTitle
              title="Predicting slow and non-moving spares"
              sub="How many spares that later went slow or non-moving were flagged in advance, at 3, 6 and 12 months."
            />
          </div>
          <DataTable cols={btCols} rows={btRows} csvName="poc_predicted_sm_nm_backtest" />
        </Card>
      )}

      <Card className="p-0">
        <div className="p-4 pb-0">
          <SectionTitle
            title="Scored against known cases"
            sub="Found, missed and false alarms against the supplied test cases."
          />
        </div>
        <DataTable cols={scoreCols} rows={scoreRows} csvName="poc_label_scores" />
      </Card>

    </div>
  )
}
