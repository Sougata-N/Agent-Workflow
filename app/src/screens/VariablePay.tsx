import { useDoc } from '../data/useTable'
import { Badge, Card, ErrorNote, Note, SectionTitle, Skeleton, Tile } from '../components/ui'
import { inrFull, inrShort, num, pct } from '../data/format'

interface Pay {
  quarter: string
  nom_baseline_days: number
  nom_now_days: number
  nom_days_cut: number
  nom_slab_rate: number
  nom_component_inr: number
  smi_change_pct_vs_prior_qtr: number
  smi_falls: boolean
  nom_falls: boolean
  smi_incentive_rate: number | null
  smi_penalty_rate: number | null
  smi_component_inr: number
  payable_both_fall: boolean
  gross_variable_pay_inr: number
  net_initiative_value_inr: number
  note: string
}

const NOM_SLABS = [
  ['Up to 1 day', '0%'],
  ['Over 1 to 2 days', '10%'],
  ['Over 2 to 3 days', '15%'],
  ['Over 3 to 4 days', '20%'],
  ['Over 4 to 7 days', '25%'],
  ['Over 7 days', '35%'],
]

const SMI_SLABS = [
  ['0 to 5%', '0%', '1%'],
  ['Over 5 to 10%', '0%', '2%'],
  ['Over 10 to 20%', '0%', '5%'],
  ['Over 20 to 25%', '5%', '5%'],
  ['Over 25 to 30%', '8%', '5%'],
  ['Over 30%', 'Undefined', 'Undefined'],
]

export function VariablePay() {
  const d = useDoc<Pay>('insight_variable_pay.json')
  if (d.error) return <ErrorNote message={d.error} />
  if (d.loading || !d.data) return <Skeleton rows={4} />
  const p = d.data

  return (
    <div className="space-y-6">
      <SectionTitle
        title="Variable pay (illustrative)"
        sub={`Quarterly statement for ${p.quarter}. Paid only when both net operating months and slow-moving inventory fall. HZL-led initiatives are excluded from the scheme.`}
        right={<Badge tone="warn">Illustrative only - not a payout instruction</Badge>}
      />

      <div className="grid gap-4 grid-cols-1 sm:grid-cols-2 lg:grid-cols-4">
        <Tile
          label="NOM days cut"
          value={num(p.nom_days_cut, 2)}
          unit="days"
          sub={`Baseline ${num(p.nom_baseline_days, 2)} → now ${num(p.nom_now_days, 2)}`}
          tone={p.nom_falls ? 'good' : 'bad'}
        />
        <Tile label="NOM slab rate" value={pct(p.nom_slab_rate, 0)} sub="From the days cut, per the slab table" />
        <Tile
          label="SMI change vs prior quarter end*"
          value={pct(p.smi_change_pct_vs_prior_qtr, 2)}
          sub={p.smi_falls ? 'Fall - incentive side' : 'Rise - penalty side'}
          tone={p.smi_falls ? 'good' : 'bad'}
        />
        <Tile
          label="Gross variable pay"
          value={inrShort(p.gross_variable_pay_inr)}
          title={inrFull(p.gross_variable_pay_inr)}
          sub={p.payable_both_fall ? 'Both measures fell - payable' : 'Not payable: both must fall'}
          tone={p.payable_both_fall ? 'good' : 'bad'}
        />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <SectionTitle title="Components" />
          <dl className="text-sm divide-y divide-line">
            {[
              ['NOM component', inrShort(p.nom_component_inr), inrFull(p.nom_component_inr)],
              ['SMI component', inrShort(p.smi_component_inr), inrFull(p.smi_component_inr)],
              ['Gross variable pay', inrShort(p.gross_variable_pay_inr), inrFull(p.gross_variable_pay_inr)],
              [p.net_initiative_value_inr <= 0 ? 'Added to inventory by HZL initiatives (excluded)' : 'Removed from inventory by HZL initiatives (excluded)', inrShort(Math.abs(p.net_initiative_value_inr)), inrFull(Math.abs(p.net_initiative_value_inr))],
            ].map(([k, v, t]) => (
              <div key={k} className="flex items-baseline justify-between py-2">
                <dt className="text-muted">{k}</dt>
                <dd className="num font-medium text-fg" title={t}>
                  {v}
                </dd>
              </div>
            ))}
            <div className="flex items-baseline justify-between py-2">
              <dt className="text-muted">SMI incentive rate / penalty rate</dt>
              <dd className="num font-medium text-fg">
                {p.smi_incentive_rate === null ? 'N/A' : pct(p.smi_incentive_rate, 0)} / {p.smi_penalty_rate === null ? 'N/A' : pct(p.smi_penalty_rate, 0)}
              </dd>
            </div>
          </dl>
          <Note>{p.note}</Note>
        </Card>

        <Card>
          <SectionTitle title="Slab tables" sub="NOM days cut equals the KPI 13 figure for the quarter*. A cut of 4.4 days falls in the 25% slab." />
          <div className="grid gap-4">
            <div>
              <h3 className="text-sm font-semibold text-fg mb-2">NOM days cut</h3>
              <table className="w-full text-sm">
                <thead className="bg-surface2">
                  <tr>
                    <th className="px-3 py-2 text-xs font-semibold text-muted">Days cut</th>
                    <th className="px-3 py-2 text-xs font-semibold text-muted text-right">Rate</th>
                  </tr>
                </thead>
                <tbody>
                  {NOM_SLABS.map(([a, b]) => (
                    <tr key={a} className="border-b border-line">
                      <td className="px-3 py-1.5">{a}</td>
                      <td className="px-3 py-1.5 num text-right">{b}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div>
              <h3 className="text-sm font-semibold text-fg mb-2">SMI change</h3>
              <table className="w-full text-sm">
                <thead className="bg-surface2">
                  <tr>
                    <th className="px-3 py-2 text-xs font-semibold text-muted">Change</th>
                    <th className="px-3 py-2 text-xs font-semibold text-muted text-right">Incentive on a fall</th>
                    <th className="px-3 py-2 text-xs font-semibold text-muted text-right">Penalty on a rise</th>
                  </tr>
                </thead>
                <tbody>
                  {SMI_SLABS.map(([a, b, c]) => (
                    <tr key={a} className="border-b border-line">
                      <td className="px-3 py-1.5">{a}</td>
                      <td className="px-3 py-1.5 num text-right">{b}</td>
                      <td className="px-3 py-1.5 num text-right">{c}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
          <Note>Value basis: days × (average inventory value ÷ average days on hand)* × 8% × slab rate. Crore × 8% × rate for the SMI component.</Note>
        </Card>
      </div>
    </div>
  )
}
