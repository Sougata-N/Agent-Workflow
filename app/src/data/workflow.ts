// Requisition workflow state kept in the browser. Simulated - not connected.
export type PrState = 'Suggested' | 'Under review' | 'Approved' | 'Rejected'

export interface HistoryEntry {
  at: string
  from: PrState
  to: PrState
  comment: string
}

export interface PrRecord {
  state: PrState
  history: HistoryEntry[]
}

const KEY = 'hzl-pr-workflow-v1'

export function loadWorkflow(): Record<string, PrRecord> {
  try {
    return JSON.parse(localStorage.getItem(KEY) ?? '{}') as Record<string, PrRecord>
  } catch {
    return {}
  }
}

export function saveWorkflow(w: Record<string, PrRecord>): void {
  localStorage.setItem(KEY, JSON.stringify(w))
}

export function stateOf(w: Record<string, PrRecord>, id: string): PrState {
  return w[id]?.state ?? 'Suggested'
}

export function transition(
  w: Record<string, PrRecord>,
  id: string,
  to: PrState,
  comment: string,
  now = new Date().toISOString(),
): Record<string, PrRecord> {
  const from = stateOf(w, id)
  const rec = w[id] ?? { state: 'Suggested', history: [] }
  return { ...w, [id]: { state: to, history: [...rec.history, { at: now, from, to, comment }] } }
}

export const NEXT_STATES: Record<PrState, PrState[]> = {
  Suggested: ['Under review'],
  'Under review': ['Approved', 'Rejected'],
  Approved: [],
  Rejected: ['Under review'],
}
