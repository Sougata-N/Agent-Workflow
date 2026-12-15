import { useMemo, useState } from 'react'
import { useApp } from '../app/state'
import { useTable } from '../data/useTable'
import { applyFilters, sum } from '../data/selectors'
import { Badge, Card, ErrorNote, Note, SectionTitle, Skeleton, Tile, Details } from '../components/ui'
import { DataTable, type Col } from '../components/DataTable'
import { downloadCsv, inrFull, inrShort, num, qty } from '../data/format'
import { loadWorkflow, NEXT_STATES, saveWorkflow, stateOf, transition, type PrRecord, type PrState } from '../data/workflow'
import type { Row } from '../data/types'
import { label } from '../data/labels'
import { useForecastReview } from '../data/useForecastReview'

const STATES: PrState[] = ['Suggested', 'Under review', 'Approved', 'Rejected']

export function PrAdvice() {
  const { filters } = useApp()
  const t = useTable('insight_pr_advice.json')
  const sav = useTable('insight_savings.json')
  const pipeline = useTable('pipeline_open_pos.json')
  const [wf, setWf] = useState<Record<string, PrRecord>>(() => loadWorkflow())
  const [comment, setComment] = useState('')
  const [open, setOpen] = useState<string | null>(null)
  const [stateFilter, setStateFilter] = useState<string>('ALL')
  const review = useForecastReview()

  const advice = useMemo(() => (t.rows ? applyFilters(t.rows, filters) : []), [t.rows, filters])

  const pipelineByMat = useMemo(() => {
    const m = new Map<string, number>()
    for (const r of pipeline.rows ?? []) m.set(String(r.material_id), (m.get(String(r.material_id)) ?? 0) + Number(r.open_qty ?? 0))
    return m
  }, [pipeline.rows])

  const rows: Row[] = useMemo(
    () =>
      advice
        .map((r) => {
          const id = String(r.material_id)
          const pipelineQty = pipelineByMat.get(id) ?? 0
          const belowRop = Number(r.available_qty ?? 0) <= Number(r.reorder_point_qty ?? 0)
          return {
            ...r,
            workflow_state: stateOf(wf, id),
            pipeline_open_qty: pipelineQty,
            pipeline_covered: belowRop && pipelineQty > 0,
            forecast_review: review.ids.has(String(r.material_id)) ? 'Review: 2026 maintenance plan incomplete' : '',
          }
        })
        .filter((r) => stateFilter === 'ALL' || r.workflow_state === stateFilter),
    [advice, wf, pipelineByMat, stateFilter, review.ids],
  )

  if (t.error) return <ErrorNote message={t.error} />
  if (t.loading || !t.rows) return <Skeleton rows={5} />

  const toMax = Number((sav.meta?.summary as { baseline_order_to_max_value_inr?: number } | undefined)?.baseline_order_to_max_value_inr ?? 0)

  const act = (id: string, to: PrState) => {
    const next = transition(wf, id, to, comment || '(no comment)')
    setWf(next)
    saveWorkflow(next)
    setComment('')
  }

  const approved = rows.filter((r) => r.workflow_state === 'Approved')

  const cols: Col[] = [
    { key: 'material_id', label: 'Material' },
    { key: 'material_description', label: 'Description' },
    { key: 'material_type', label: 'Type' },
    { key: 'criticality', label: 'Criticality', format: label },
    { key: 'uom', label: 'UoM' },
    { key: 'available_qty', label: 'Available', align: 'right', format: (v, r) => qty(Number(v ?? 0), String(r.uom ?? '')) },
    { key: 'reorder_point_qty', label: 'ROP', align: 'right', format: (v, r) => qty(Number(v ?? 0), String(r.uom ?? '')) },
    { key: 'max_stock_qty', label: 'Max', align: 'right', format: (v, r) => qty(Number(v ?? 0), String(r.uom ?? '')) },
    { key: 'min_order_qty', label: 'MOQ', align: 'right', format: (v, r) => qty(Number(v ?? 0), String(r.uom ?? '')) },
    { key: 'order_multiple', label: 'Multiple', align: 'right', format: (v) => num(Number(v ?? 0), 0) },
    { key: 'recommended_qty', label: 'Recommended qty', align: 'right', format: (v, r) => qty(Number(v ?? 0), String(r.uom ?? '')) },
    { key: 'recommended_value_inr', label: 'Value', align: 'right', format: (v) => inrShort(Number(v ?? 0)), title: (v) => inrFull(Number(v ?? 0)) },
    { key: 'rop_hit_date', label: 'Stock+pipeline hits ROP' },
    { key: 'pr_date', label: 'Raise PR on' },
    { key: 'action', label: 'Action', tone: (v) => (String(v) === 'Raise now' ? 'bad' : 'warn') },
    { key: 'days_overdue', label: 'Days overdue', align: 'right', format: (v) => num(Number(v ?? 0), 0), tone: (v) => (Number(v ?? 0) > 0 ? 'bad' : undefined) },
    { key: 'lead_time_mean_days', label: 'Lead time (d)', align: 'right', format: (v) => num(Number(v ?? 0), 1) },
    { key: 'shutdown_material', label: 'Shutdown material' },
    { key: 'pr_type', label: 'PR type' },
    { key: 'pipeline_covered', label: 'Open PO already in pipeline', format: (v) => (v ? 'Yes - counted in this advice' : 'No') },
    { key: 'forecast_review', label: 'Forecast review', tone: (v) => (v ? 'warn' : undefined) },
    { key: 'workflow_state', label: 'Workflow', tone: (v) => (v === 'Approved' ? 'good' : v === 'Rejected' ? 'bad' : v === 'Under review' ? 'warn' : undefined) },
  ]

  const selected = open ? rows.find((r) => String(r.material_id) === open) : null
  const history = open ? (wf[open]?.history ?? []) : []

  return (
    <div className="space-y-6">
      <SectionTitle
        title="Purchase advice"
        sub="What to order, how much, and by when."
        right={<Badge tone="neutral">Approval flow is a preview</Badge>}
      />
      <Details>Active, non-overstock spares. The PR date is when stock plus open orders is projected to reach the reorder point. Quantity tops up to max, respecting minimum order quantity and order multiple.</Details>

      {review.count > 0 && (
        <Note>
          Review: {review.count} materials have an incomplete 2026 planned-maintenance plan, so their 2026 demand is likely understated ({num(review.forecast2026, 0)} forecast against {num(review.actual2025, 0)} used in 2025). They are marked in the table; treat their requirement and PR quantities as a minimum.
        </Note>
      )}

      <div className="grid gap-4 grid-cols-1 sm:grid-cols-2 lg:grid-cols-4">
        <Tile label="Order now" value={String(rows.filter((r) => r.action === 'Raise now').length)} sub="At or below the reorder point" tone="bad" />
        <Tile label="Scheduled" value={String(rows.filter((r) => r.action === 'Schedule').length)} sub="PR date ahead" tone="warn" />
        <Tile
          label="Recommended value"
          value={inrShort(sum(rows, 'recommended_value_inr'))}
          title={inrFull(sum(rows, 'recommended_value_inr'))}
          sub={toMax ? `${inrShort(toMax)} if every item were ordered to maximum` : undefined}
          tone="accent"
        />
        <Tile label="Approved in workflow" value={String(approved.length)} sub="In the approval preview" tone="good" />
      </div>

      <Card>
        <SectionTitle
          title="Workflow"
          sub="Suggested → Under review → Approved or Rejected, with a comment and a full history. Stored in this browser's local storage."
          right={
            <div className="flex items-center gap-2">
              <select className="ctl" aria-label="Filter by workflow state" value={stateFilter} onChange={(e) => setStateFilter(e.target.value)}>
                <option value="ALL">All states</option>
                {STATES.map((s) => (
                  <option key={s} value={s}>
                    {s}
                  </option>
                ))}
              </select>
              <button
                className="btn btn-primary"
                disabled={approved.length === 0}
                onClick={() =>
                  downloadCsv(
                    'approved_requisitions',
                    ['Material', 'Description', 'UoM', 'Recommended qty', 'Value INR', 'PR date', 'PR type', 'Action'],
                    approved.map((r) => [r.material_id, r.material_description, r.uom, r.recommended_qty, r.recommended_value_inr, r.pr_date, r.pr_type, r.action]),
                  )
                }
              >
                Export approved as CSV
              </button>
            </div>
          }
        />
        <div className="flex flex-wrap items-end gap-3">
          <div className="flex flex-col gap-1 grow min-w-[12rem]">
            <label className="text-xs text-muted" htmlFor="wf-item">
              Requisition item
            </label>
            <select id="wf-item" className="ctl w-full" value={open ?? ''} onChange={(e) => setOpen(e.target.value || null)}>
              <option value="">Choose a material</option>
              {rows.map((r) => (
                <option key={String(r.material_id)} value={String(r.material_id)}>
                  {String(r.material_id)} - {String(r.material_description)}
                </option>
              ))}
            </select>
          </div>
          <div className="flex flex-col gap-1 grow min-w-[14rem]">
            <label className="text-xs text-muted" htmlFor="wf-comment">
              Comment
            </label>
            <input id="wf-comment" className="ctl w-full" value={comment} onChange={(e) => setComment(e.target.value)} placeholder="Why this decision" />
          </div>
          {selected &&
            NEXT_STATES[selected.workflow_state as PrState].map((s) => (
              <button key={s} className={`btn ${s === 'Approved' ? 'btn-primary' : ''}`} onClick={() => act(String(selected.material_id), s)}>
                Move to {s}
              </button>
            ))}
        </div>

        {selected && (
          <div className="mt-4 text-sm">
            <p className="text-muted">
              Current state: <Badge tone={selected.workflow_state === 'Approved' ? 'good' : 'warn'}>{String(selected.workflow_state)}</Badge>
            </p>
            {history.length === 0 ? (
              <Note>No history yet for this item.</Note>
            ) : (
              <ul className="mt-2 space-y-1">
                {history.map((h, i) => (
                  <li key={i} className="text-xs text-muted">
                    <span className="num">{new Date(h.at).toLocaleString('en-IN')}</span> · {h.from} → {h.to} · {h.comment}
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
        <Note>The approval flow is a preview and is kept in this browser.</Note>
      </Card>

      <Card className="p-0">
        <div className="p-4 pb-0">
          <SectionTitle title="Advice detail" />
        </div>
        <DataTable cols={cols} rows={rows} csvName="pr_advice" pageSize={20} onRowClick={(r) => setOpen(String(r.material_id))} />
      </Card>
    </div>
  )
}
