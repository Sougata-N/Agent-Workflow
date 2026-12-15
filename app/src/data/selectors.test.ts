import { describe, expect, it } from 'vitest'
import {
  EMPTY_FILTERS,
  applyFilters,
  count,
  groupCount,
  groupSum,
  inTotals,
  options,
  shutdownWindows,
  sum,
  sumByPeriod,
  supportedDims,
  turnover,
  variancePlanMinusPo,
  weightedDoh,
} from './selectors'
import { objectify } from './load'
import type { Row, Tabular } from './types'

const rows: Row[] = [
  { material_id: 'A', warehouse: 'W1', material_group: 'G1', material_type: 'ZSPR', criticality: 'VITAL', rule_class: 'ACTIVE', inventory_value_inr: 100, doh_calc: 10, in_totals: true },
  { material_id: 'B', warehouse: 'W2', material_group: 'G1', material_type: 'ZSPN', criticality: 'DESIRABLE', rule_class: 'NM', inventory_value_inr: 300, doh_calc: 200, in_totals: true },
  { material_id: 'C', warehouse: 'W1', material_group: 'G2', material_type: 'ZSPR', criticality: 'VITAL', rule_class: 'OBSOLETE', inventory_value_inr: 0, doh_calc: 400, in_totals: false },
]

describe('applyFilters', () => {
  it('returns everything when no filter is set', () => {
    expect(applyFilters(rows, EMPTY_FILTERS)).toHaveLength(3)
  })
  it('filters by one dimension', () => {
    expect(applyFilters(rows, { ...EMPTY_FILTERS, warehouse: 'W1' }).map((r) => r.material_id)).toEqual(['A', 'C'])
  })
  it('combines dimensions with AND', () => {
    const out = applyFilters(rows, { ...EMPTY_FILTERS, warehouse: 'W1', materialType: 'ZSPR', criticality: 'VITAL' })
    expect(out).toHaveLength(2)
  })
  it('returns nothing when no row matches', () => {
    expect(applyFilters(rows, { ...EMPTY_FILTERS, warehouse: 'W9' })).toHaveLength(0)
  })
  it('ignores a dimension the rows do not carry', () => {
    expect(applyFilters(rows, { ...EMPTY_FILTERS, prType: 'NB' })).toHaveLength(3)
  })
  it('maps a boolean column onto Y and N', () => {
    const r: Row[] = [{ shutdown_material: true }, { shutdown_material: false }]
    expect(applyFilters(r, { ...EMPTY_FILTERS, shutdown: 'Y' })).toHaveLength(1)
    expect(applyFilters(r, { ...EMPTY_FILTERS, shutdown: 'N' })).toHaveLength(1)
  })
  it('is a no-op on an empty row set', () => {
    expect(applyFilters([], { ...EMPTY_FILTERS, warehouse: 'W1' })).toEqual([])
  })
})

describe('supportedDims', () => {
  it('reports only the dimensions the columns support', () => {
    expect(supportedDims(['warehouse', 'material_group'])).toEqual(['warehouse', 'group'])
  })
  it('reports none for a budget-shaped table without warehouse or material', () => {
    expect(supportedDims(['period', 'business_category', 'material_group', 'material_type'])).toEqual([
      'category',
      'group',
      'materialType',
    ])
  })
})

describe('aggregations', () => {
  it('sums a numeric column', () => {
    expect(sum(rows, 'inventory_value_inr')).toBe(400)
  })
  it('counts with and without a predicate', () => {
    expect(count(rows)).toBe(3)
    expect(count(rows, (r) => r.rule_class === 'NM')).toBe(1)
  })
  it('counts the published OBSOLETE class key', () => {
    expect(count(rows, (r) => r.rule_class === 'OBSOLETE')).toBe(1)
    expect(count(rows, (r) => r.rule_class === 'OBS')).toBe(0)
  })
  it('groups and sums, sorted descending', () => {
    expect(groupSum(rows, 'material_group', 'inventory_value_inr')).toEqual([
      { key: 'G1', value: 400 },
      { key: 'G2', value: 0 },
    ])
  })
  it('groups and counts', () => {
    expect(groupCount(rows, 'warehouse')).toEqual([
      { key: 'W1', value: 2 },
      { key: 'W2', value: 1 },
    ])
  })
  it('lists distinct sorted options', () => {
    expect(options(rows, 'material_type')).toEqual(['ZSPN', 'ZSPR'])
  })
  it('keeps only rows flagged in_totals', () => {
    expect(inTotals(rows).map((r) => r.material_id)).toEqual(['A', 'B'])
  })
})

describe('weightedDoh', () => {
  it('weights days by value rather than averaging them', () => {
    // (10*100 + 200*300) / 400 = 152.5, not the plain mean of 105.
    expect(weightedDoh(rows)).toBeCloseTo(152.5, 6)
  })
  it('returns null when there is no value to weight by', () => {
    expect(weightedDoh([{ doh_calc: 10, inventory_value_inr: 0 }])).toBeNull()
  })
})

describe('turnover', () => {
  it('divides consumption value by inventory value', () => {
    expect(turnover(800, 400)).toBe(2)
  })
  it('returns null rather than dividing by zero', () => {
    expect(turnover(800, 0)).toBeNull()
  })
})

describe('variancePlanMinusPo', () => {
  it('is positive when under plan', () => {
    expect(variancePlanMinusPo(100, 60)).toBe(40)
  })
  it('is negative when over plan', () => {
    expect(variancePlanMinusPo(100, 160)).toBe(-60)
  })
})

describe('sumByPeriod', () => {
  const daily: Row[] = [
    { posting_date: '2025-01-05', net_qty: 2 },
    { posting_date: '2025-01-20', net_qty: 3 },
    { posting_date: '2025-02-01', net_qty: 4 },
  ]
  it('sums by month in date order', () => {
    expect(sumByPeriod(daily, 'posting_date', 'net_qty', 'month')).toEqual([
      { key: '2025-01', value: 5 },
      { key: '2025-02', value: 4 },
    ])
  })
  it('sums by year', () => {
    expect(sumByPeriod(daily, 'posting_date', 'net_qty', 'year')).toEqual([{ key: '2025', value: 9 }])
  })
})

describe('shutdownWindows', () => {
  it('returns sorted start and end pairs', () => {
    const sd: Row[] = [
      { planned_start_date: '2026-05-01', planned_end_date: '2026-05-10' },
      { planned_start_date: '2026-01-02', planned_end_date: '2026-01-06' },
      { planned_start_date: '', planned_end_date: '2026-03-01' },
    ]
    expect(shutdownWindows(sd)).toEqual([
      ['2026-01-02', '2026-01-06'],
      ['2026-05-01', '2026-05-10'],
    ])
  })
})

describe('objectify', () => {
  it('expands columns and rows and drops any row that is not HZL_DEMO_01', () => {
    const t: Tabular = {
      file: 'x.json',
      asOf: '2025-12-31',
      columns: ['plant_id', 'material_id', 'qty'],
      rows: [
        ['HZL_DEMO_01', 'A', 1],
        ['ALL_PLANTS', 'A', 99],
      ],
    }
    const out = objectify(t)
    expect(out).toEqual([{ plant_id: 'HZL_DEMO_01', material_id: 'A', qty: 1 }])
  })
  it('keeps every row when the table has no plant column', () => {
    const t: Tabular = { file: 'x.json', asOf: '2025-12-31', columns: ['a'], rows: [[1], [2]] }
    expect(objectify(t)).toHaveLength(2)
  })
})
