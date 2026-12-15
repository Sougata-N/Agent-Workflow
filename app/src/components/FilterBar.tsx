import { useState } from 'react'
import { label } from '../data/labels'
import { useApp } from '../app/state'
import { useTable } from '../data/useTable'
import { options, type Filters } from '../data/selectors'

const DIMS: { key: keyof Filters; label: string; col: string }[] = [
  { key: 'warehouse', label: 'Warehouse', col: 'warehouse' },
  { key: 'group', label: 'Material group', col: 'material_group' },
  { key: 'materialType', label: 'Material type', col: 'material_type' },
  { key: 'criticality', label: 'Criticality', col: 'criticality' },
  { key: 'ruleClass', label: 'Movement class', col: 'rule_class' },
  { key: 'material', label: 'Material', col: 'material_id' },
]

export function FilterBar() {
  const { filters, setFilter, resetFilters } = useApp()
  const mats = useTable('materials.json')
  const cats = useTable('categories.json')
  const prs = useTable('prs.json')

  const [open, setOpen] = useState(false)
  const rows = mats.rows ?? []
  const active = (Object.keys(filters) as (keyof Filters)[]).filter((k) => filters[k] !== 'ALL')

  if (!open) {
    return (
      <div className="border-b border-line bg-surface2 no-print">
        <div className="mx-auto max-w-[1280px] px-4 py-2 flex items-center gap-2">
          <button className="btn" onClick={() => setOpen(true)} aria-expanded={false}>
            Filters{active.length > 0 ? ` (${active.length})` : ''}
          </button>
          {active.length > 0 && (
            <button className="btn" onClick={resetFilters}>
              Clear
            </button>
          )}
        </div>
      </div>
    )
  }

  return (
    <div className="border-b border-line bg-surface2 no-print">
      <div className="mx-auto max-w-[1280px] px-4 py-3 flex flex-wrap items-end gap-3">
        <div className="flex flex-col gap-1">
          <label className="text-xs text-muted">Plant</label>
          <span className="h-8 inline-flex items-center px-2 rounded border border-line bg-surface text-sm text-fg">
            HZL_DEMO_01
          </span>
        </div>

        {DIMS.map((d) => (
          <div key={d.key} className="flex flex-col gap-1">
            <label className="text-xs text-muted" htmlFor={`f-${d.key}`}>
              {d.label}
            </label>
            <select
              id={`f-${d.key}`}
              className="ctl min-w-[9rem]"
              value={filters[d.key]}
              onChange={(e) => setFilter(d.key, e.target.value)}
            >
              <option value="ALL">All</option>
              {options(rows, d.col).map((o) => (
                <option key={o} value={o}>
                  {label(o)}
                </option>
              ))}
            </select>
          </div>
        ))}

        <div className="flex flex-col gap-1">
          <label className="text-xs text-muted" htmlFor="f-cat">
            Category
          </label>
          <select id="f-cat" className="ctl min-w-[9rem]" value={filters.category} onChange={(e) => setFilter('category', e.target.value)}>
            <option value="ALL">All</option>
            {options(cats.rows ?? [], 'business_category').map((o) => (
              <option key={o} value={o}>
                {o}
              </option>
            ))}
          </select>
        </div>

        <div className="flex flex-col gap-1">
          <label className="text-xs text-muted" htmlFor="f-shut">
            Shutdown material
          </label>
          <select id="f-shut" className="ctl" value={filters.shutdown} onChange={(e) => setFilter('shutdown', e.target.value)}>
            <option value="ALL">All</option>
            <option value="Y">Yes</option>
            <option value="N">No</option>
          </select>
        </div>

        <div className="flex flex-col gap-1">
          <label className="text-xs text-muted" htmlFor="f-prtype">
            PR type
          </label>
          <select id="f-prtype" className="ctl min-w-[7rem]" value={filters.prType} onChange={(e) => setFilter('prType', e.target.value)}>
            <option value="ALL">All</option>
            {options(prs.rows ?? [], 'pr_type').map((o) => (
              <option key={o} value={o}>
                {o}
              </option>
            ))}
          </select>
        </div>

        <button className="btn" onClick={resetFilters} disabled={active.length === 0}>
          Clear {active.length > 0 ? `(${active.length})` : ''}
        </button>
        <button className="btn" onClick={() => setOpen(false)} aria-expanded={true}>
          Hide filters
        </button>
      </div>
    </div>
  )
}
