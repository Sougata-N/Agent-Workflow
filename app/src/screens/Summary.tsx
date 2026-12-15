import type { ReactNode } from 'react'
import { useApp } from '../app/state'
import { useDoc, useTable } from '../data/useTable'
import { inTotals, sum } from '../data/selectors'
import { Badge, Card, ErrorNote, Note, SectionTitle, Skeleton, Tile } from '../components/ui'
import { inrFull, inrShort, pct } from '../data/format'
import { navLabel } from './registry'

interface OppSummary {
  opportunity_value_inr: number
  opportunity_pct_of_inventory: number
  target_pct: number
  working_capital_released_inr: Record<string, number>
}
interface SaveSummary {
  baseline_order_to_max_value_inr: number
  advised_value_inr: number
  order_value_saving_inr: number
}
interface Backtest {
  overall: Record<string, { wape: number }>
  final_overall: { wape: number }
}
interface PocDoc {
  poc_items: { item: string; predicted_vs_actual_pct?: number }[]
  label_scores: Record<string, { found: number; label_count: number }>
}

function Step({ step, question, children, links }: { step: string; question: string; children: ReactNode; links: string[] }) {
  const { go } = useApp()
  return (
    <Card className="flex flex-col gap-2">
      <span className="text-xs font-semibold text-accent uppercase tracking-wide">{step}</span>
      <h3 className="text-base font-semibold text-fg">{question}</h3>
      <div className="text-sm text-muted space-y-1 flex-1">{children}</div>
      <div className="flex flex-wrap gap-2 pt-1 no-print">
        {links.map((id) => (
          <button key={id} className="btn" onClick={() => go(id)}>
            {navLabel(id)}
          </button>
        ))}
      </div>
    </Card>
  )
}

const B = ({ children }: { children: ReactNode }) => <span className="num font-semibold text-fg">{children}</span>

export function Summary() {
  const { go } = useApp()
  const mats = useTable('materials.json')
  const opp = useTable('insight_opportunity.json')
  const sav = useTable('insight_savings.json')
  const status = useTable('insight_stock_status.json')
  const idle = useTable('insight_sm_nm_obsolete.json')
  const advice = useTable('insight_pr_advice.json')
  const alerts = useTable('insight_alerts.json')
  const bt = useDoc<Backtest>('forecast_backtest.json')
  const poc = useDoc<PocDoc>('insight_poc.json')

  const err = mats.error ?? opp.error ?? sav.error ?? status.error ?? idle.error ?? advice.error ?? alerts.error ?? bt.error ?? poc.error
  if (err) return <ErrorNote message={err} />
  if (!mats.rows || !opp.meta || !sav.meta || !status.rows || !idle.rows || !advice.rows || !alerts.rows || !bt.data || !poc.data) {
    return (
      <div className="space-y-6">
        <SectionTitle title="Executive summary" />
        <Skeleton rows={4} />
      </div>
    )
  }

  const stocked = inTotals(mats.rows)
  const value = sum(stocked, 'inventory_value_inr')
  const o = opp.meta.summary as OppSummary
  const s = sav.meta.summary as SaveSummary
  const counts = (status.meta?.counts ?? {}) as Record<string, number>
  const idleCount = sum(idle.rows, 'materials')
  const idleValue = sum(idle.rows, 'value_inr')
  const dueNow = advice.rows.filter((r) => r.action === 'Raise now').length
  const modelErr = bt.data.final_overall.wape * 100
  const simpleErr = (bt.data.overall.naive?.wape ?? 0) * 100
  const invAcc = poc.data.poc_items.find((i) => i.predicted_vs_actual_pct !== undefined)?.predicted_vs_actual_pct
  const idleLabels = ['3_SM', '3_NM', '3_OBSOLETE'].map((k) => poc.data!.label_scores[k]).filter(Boolean)
  const found = idleLabels.reduce((a, l) => a + l.found, 0)
  const labelled = idleLabels.reduce((a, l) => a + l.label_count, 0)
  const wc = o.working_capital_released_inr

  return (
    <div className="space-y-6">
      <SectionTitle
        title="Executive summary"
        sub="What this proof of concept does for stores and spares inventory: see the stock, predict the need, advise the order, and size the saving."
        right={<Badge tone="warn">Synthetic demo data</Badge>}
      />

      <div className="grid gap-4 grid-cols-1 sm:grid-cols-2 lg:grid-cols-4">
        <Tile label="Inventory analysed" value={inrShort(value)} title={inrFull(value)} sub={`${stocked.length} spares in the demo plant`} />
        <Tile
          label="Reduction opportunity found"
          value={inrShort(o.opportunity_value_inr)}
          title={inrFull(o.opportunity_value_inr)}
          sub={`${pct(o.opportunity_pct_of_inventory)} of inventory, against the SOW target of ${pct(o.target_pct, 0)}`}
          tone="good"
        />
        <Tile
          label="Demand forecast error"
          value={pct(modelErr)}
          sub={`Against ${pct(simpleErr)} for a simple carry-forward estimate, tested on a full year`}
          tone="good"
        />
        <Tile
          label="Purchase value advised"
          value={inrShort(s.advised_value_inr)}
          title={inrFull(s.advised_value_inr)}
          sub={`Against ${inrShort(s.baseline_order_to_max_value_inr)} if every item were topped up to its maximum`}
          tone="accent"
        />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Step step="Step 1 · See" question="Where does the inventory stand today?" links={['overview', 'stock-status', 'idle']}>
          <p>Every spare, in every warehouse, with its stock health and how long it has sat unused.</p>
          <p>
            <B>{status.rows.length}</B> of {stocked.length} spares need attention: {counts.UNDERSTOCK ?? 0} understocked, {counts.CRITICAL_SHORTAGE ?? 0}{' '}
            critical shortage, {counts.OVERSTOCK ?? 0} overstocked, {counts.DOH_OVER_180 ?? 0} holding more than 180 days of stock.
          </p>
          <p>
            <B>{idleCount}</B> spares worth <B>{inrShort(idleValue)}</B> are slow-moving, non-moving or obsolete.
          </p>
        </Step>

        <Step step="Step 2 · Predict" question="What will the plant need?" links={['forecast', 'requirements', 'inventory-forecast']}>
          <p>A daily demand forecast for the next 12 months that accounts for shutdowns, planned maintenance and seasonality.</p>
          <p>
            Tested on a full year it had not seen, the forecast error is <B>{pct(modelErr)}</B>, {modelErr < simpleErr / 2 ? 'less than half' : 'below'} the{' '}
            <B>{pct(simpleErr)}</B> of a simple carry-forward estimate.
          </p>
          <p>The forecast is turned into the quantity required over 3, 6 and 12 months, and into projected inventory value.</p>
        </Step>

        <Step step="Step 3 · Act" question="What should be ordered, and when?" links={['pr', 'criticality', 'alerts']}>
          <p>A purchase recommendation per spare: the date to raise the PR and the quantity, counting stock already on order.</p>
          <p>
            <B>{advice.rows.length}</B> recommendations, <B>{dueNow}</B> of them due now, ranked by how critical the spare is.
          </p>
          <p>
            <B>{alerts.rows.length}</B> alerts, each with an owner and a next action.
          </p>
        </Step>

        <Step step="Step 4 · Save" question="What is it worth?" links={['value', 'budget', 'kpis']}>
          <p>
            <B>{inrShort(o.opportunity_value_inr)}</B> of excess and idle stock identified, <B>{pct(o.opportunity_pct_of_inventory)}</B> of inventory.
          </p>
          <p>
            Working capital that could be released: <B>{inrShort(wc['3m'])}</B> in 3 months, <B>{inrShort(wc['6m'])}</B> in 6 and{' '}
            <B>{inrShort(wc['12m'])}</B> in 12.
          </p>
          <p>
            Ordering to the advice, not to the maximum, avoids <B>{inrShort(s.order_value_saving_inr)}</B> of purchases.
          </p>
        </Step>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <SectionTitle title="How well does it work?" sub="Measured on the demo data by hiding the latest period and predicting it." />
          <ul className="text-sm text-muted space-y-2 list-disc pl-5">
            {invAcc !== undefined && (
              <li>
                Inventory value forecast: <B>{pct(invAcc)}</B> accurate over the last three months, against the SOW target of 90%.
              </li>
            )}
            <li>
              Slow-moving, non-moving and obsolete spares: <B>{found}</B> of <B>{labelled}</B> known cases found.
            </li>
            <li>
              Demand forecast: <B>{pct(100 - modelErr)}</B> accurate at daily level. This is below the 90% mark; spares with declining demand are the
              hardest to predict.
            </li>
            <li>Stock status, purchase advice and MRP eligibility are calculated, and need HZL’s own records to be scored.</li>
          </ul>
          <Note>
            <button className="underline text-accent" onClick={() => go('poc')}>
              Open POC results
            </button>
          </Note>
        </Card>

        <Card>
          <SectionTitle title="What we need from HZL to go live" sub="The proof of concept runs on a synthetic data set, not on SAP." />
          <ul className="text-sm text-muted space-y-2 list-disc pl-5">
            <li>A regular SAP data feed: stock, consumption, PRs, POs and goods receipts.</li>
            <li>HZL’s own status labels and the PRs buyers actually raised, to score accuracy on real cases.</li>
            <li>Confirmation of the business rules marked *, such as the obsolete threshold and the critical-shortage rule.</li>
            <li>Mailbox and approval roles, so alerts and PR approvals reach the right people.</li>
          </ul>
          <Note>
            <button className="underline text-accent" onClick={() => go('sow')}>
              Open SOW coverage
            </button>
          </Note>
        </Card>
      </div>
    </div>
  )
}
