// Typed models for the published HZL_DEMO_01 data files (SCHEMA v5 / manifest v7).
export type Row = Record<string, unknown>

export interface Tabular {
  file: string
  asOf: string
  columns: string[]
  rows: unknown[][]
  [extra: string]: unknown
}

export interface Manifest {
  version: number
  generatedAt: string
  asOfDate: string
  plant: string
  materialTypes: string[]
  dataLabel: string
  disclaimer: string
  refresh: { schedule: string; lastRefresh: string; nextRefresh: string; mode: string }
  source: { database: string; via: string }
  ruleMismatches: Record<string, number>
  checks: { name: string; ok: boolean; detail: string }[]
  forecast: Record<string, unknown>
  files: { file: string; rows: number; bytes: number; source: string }[]
}

export const PLANT = 'HZL_DEMO_01'
