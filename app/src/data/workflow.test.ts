import { describe, expect, it } from 'vitest'
import { NEXT_STATES, stateOf, transition } from './workflow'

describe('requisition workflow', () => {
  it('starts at Suggested', () => {
    expect(stateOf({}, 'A')).toBe('Suggested')
  })
  it('records the move and the comment in history', () => {
    const w = transition({}, 'A', 'Under review', 'checking cover', '2026-01-01T00:00:00Z')
    expect(w.A.state).toBe('Under review')
    expect(w.A.history).toEqual([{ at: '2026-01-01T00:00:00Z', from: 'Suggested', to: 'Under review', comment: 'checking cover' }])
  })
  it('keeps the whole history across moves', () => {
    let w = transition({}, 'A', 'Under review', 'one', '2026-01-01T00:00:00Z')
    w = transition(w, 'A', 'Approved', 'two', '2026-01-02T00:00:00Z')
    expect(w.A.state).toBe('Approved')
    expect(w.A.history).toHaveLength(2)
  })
  it('offers only the legal next states', () => {
    expect(NEXT_STATES.Suggested).toEqual(['Under review'])
    expect(NEXT_STATES['Under review']).toEqual(['Approved', 'Rejected'])
    expect(NEXT_STATES.Approved).toEqual([])
  })
})
