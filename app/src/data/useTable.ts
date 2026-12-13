import { useEffect, useState } from 'react'
import { loadJson, loadTable } from './load'
import type { Row, Tabular } from './types'

export interface TableState {
  rows: Row[] | null
  meta: Tabular | null
  error: string | null
  loading: boolean
}

/** Load a columns/rows file once and expand it (ALL_PLANTS rows dropped by the loader). */
export function useTable(file: string): TableState {
  const [s, setS] = useState<TableState>({ rows: null, meta: null, error: null, loading: true })
  useEffect(() => {
    let alive = true
    loadTable(file)
      .then(({ meta, rows }) => alive && setS({ rows, meta, error: null, loading: false }))
      .catch((e: Error) => alive && setS({ rows: null, meta: null, error: e.message, loading: false }))
    return () => {
      alive = false
    }
  }, [file])
  return s
}

/** Load a non-tabular JSON document. */
export function useDoc<T>(file: string): { data: T | null; error: string | null; loading: boolean } {
  const [s, setS] = useState<{ data: T | null; error: string | null; loading: boolean }>({
    data: null,
    error: null,
    loading: true,
  })
  useEffect(() => {
    let alive = true
    loadJson<T>(file)
      .then((d) => alive && setS({ data: d, error: null, loading: false }))
      .catch((e: Error) => alive && setS({ data: null, error: e.message, loading: false }))
    return () => {
      alive = false
    }
  }, [file])
  return s
}
