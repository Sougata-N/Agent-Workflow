import { useApp } from '../app/state'
import { Badge, Card, SectionTitle, Tile } from '../components/ui'
import { SOW, SOW_STATUS, type SowStatus } from '../data/sow'
import { navLabel } from './registry'

export function SowCoverage() {
  const { go } = useApp()
  const all = SOW.flatMap((s) => s.items)
  const n = (st: SowStatus) => all.filter((i) => i.status === st).length

  return (
    <div className="space-y-6">
      <SectionTitle
        title="SOW coverage"
        sub="Each requirement in the Statement of Work and the screen that covers it."
      />

      <div className="grid gap-4 grid-cols-1 sm:grid-cols-2 lg:grid-cols-4">
        <Tile label={SOW_STATUS.demo.label} value={String(n('demo'))} sub={`of ${all.length} requirements`} tone="good" />
        <Tile label={SOW_STATUS['needs-hzl'].label} value={String(n('needs-hzl'))} sub="Accuracy measured once live records are available" tone="accent" />
        <Tile label={SOW_STATUS.simulated.label} value={String(n('simulated'))} sub="SAP approval, mail and push" tone="warn" />
        <Tile label={SOW_STATUS['not-in-poc'].label} value={String(n('not-in-poc'))} sub="Platform hosting and data resilience" />
      </div>

      {SOW.map((sec) => (
        <Card key={sec.title} className="p-0">
          <div className="p-4 pb-2">
            <h3 className="text-base font-semibold text-fg">{sec.title}</h3>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-sm border-collapse">
              <thead className="bg-surface2">
                <tr>
                  <th className="px-4 py-2 text-xs font-semibold text-muted text-left border-b border-line">SOW requirement</th>
                  <th className="px-4 py-2 text-xs font-semibold text-muted text-left border-b border-line w-56">Where to see it</th>
                  <th className="px-4 py-2 text-xs font-semibold text-muted text-left border-b border-line w-60">Status</th>
                </tr>
              </thead>
              <tbody>
                {sec.items.map((it) => (
                  <tr key={it.requirement} className="border-b border-line align-top">
                    <td className="px-4 py-3">
                      <div className="text-fg">{it.requirement}</div>
                      {it.note && <div className="text-xs text-muted mt-1">{it.note}</div>}
                    </td>
                    <td className="px-4 py-3">
                      {it.screens.length === 0 ? (
                        <span className="text-muted">--</span>
                      ) : (
                        <div className="flex flex-col items-start gap-1">
                          {it.screens.map((s) => (
                            <button key={s} className="underline text-accent text-left" onClick={() => go(s)}>
                              {navLabel(s)}
                            </button>
                          ))}
                        </div>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <Badge tone={SOW_STATUS[it.status].tone}>{SOW_STATUS[it.status].label}</Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      ))}

    </div>
  )
}
