import { describe, expect, it } from 'vitest'
import { fiscalHalf, fiscalYear, friendly, inrShort, pct, qty, toCsv } from './format'

describe('inrShort', () => {
  it('uses crore above a crore', () => {
    expect(inrShort(176027189662)).toBe('₹17602.72 Cr')
  })
  it('uses lakh between a lakh and a crore', () => {
    expect(inrShort(250000)).toBe('₹2.50 L')
  })
  it('keeps the sign on a negative', () => {
    expect(inrShort(-12000000)).toBe('-₹1.20 Cr')
  })
  it('shows -- for a missing value rather than zero', () => {
    expect(inrShort(null)).toBe('--')
  })
})

describe('qty', () => {
  it('carries the unit of measure', () => {
    expect(qty(1234.5, 'EA')).toBe('1,234.5 EA')
  })
})

describe('pct', () => {
  it('formats to one decimal by default', () => {
    expect(pct(40.4712)).toBe('40.5%')
  })
})

describe('fiscal calendar', () => {
  it('puts January in the prior fiscal year', () => {
    expect(fiscalYear('2026-01-15')).toBe('FY2025-26')
  })
  it('starts a new fiscal year in April', () => {
    expect(fiscalYear('2026-04-01')).toBe('FY2026-27')
  })
  it('splits halves at April and October', () => {
    expect(fiscalHalf('2025-09-30')).toBe('H1 (Apr-Sep)')
    expect(fiscalHalf('2025-10-01')).toBe('H2 (Oct-Mar)')
  })
})

describe('toCsv', () => {
  it('quotes a field containing a comma', () => {
    expect(toCsv(['a', 'b'], [['x,y', 1]])).toBe('a,b\n"x,y",1')
  })
})

describe('friendly', () => {
  it('turns system codes into readable labels and leaves ids and PR types alone', () => {
    expect(friendly('CRITICAL_SHORTAGE')).toBe('Critical shortage')
    expect(friendly('DOH_OVER_180')).toBe('Days on hand over 180')
    expect(friendly('NO_MOVEMENT')).toBe('No movement')
    expect(friendly('GROSS_INVENTORY_VALUE_INR')).toBe('Gross inventory value')
    expect(friendly('OBSOLETE')).toBe('Obsolete')
    expect(friendly('BEARING_COMPONENTS')).toBe('Bearing components')
    expect(friendly('HZL_DEMO_01_CONS')).toBe('HZL_DEMO_01_CONS')
    expect(friendly('HZL1000155')).toBe('HZL1000155')
    expect(friendly('ZMNT')).toBe('ZMNT')
    expect(friendly('EA')).toBe('EA')
  })
})
