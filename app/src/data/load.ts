// One loader, relative to the app base URL. Large files are fetched only when a screen asks.
import type { Manifest, Row, Tabular } from './types'
import { PLANT } from './types'

const BASE = import.meta.env.BASE_URL || './'
const cache = new Map<string, Promise<unknown>>()

export function dataUrl(file: string): string {
  const b = BASE.endsWith('/') ? BASE : BASE + '/'
  return `${b}data/${file}`
}

export function loadJson<T>(file: string): Promise<T> {
  const key = file
  if (!cache.has(key)) {
    cache.set(
      key,
      fetch(dataUrl(file)).then((r) => {
        if (!r.ok) throw new Error(`${file}: HTTP ${r.status}`)
        return r.json()
      }),
    )
  }
  return cache.get(key) as Promise<T>
}

/** Expand a columns/rows table into objects, dropping any ALL_PLANTS row. */
export function objectify(t: Tabular): Row[] {
  const cols = t.columns
  const pi = cols.indexOf('plant_id')
  return t.rows
    .filter((r) => pi < 0 || r[pi] === PLANT)
    .map((r) => {
      const o: Row = {}
      cols.forEach((c, i) => (o[c] = r[i]))
      return o
    })
}

export async function loadTable(file: string): Promise<{ meta: Tabular; rows: Row[] }> {
  const t = await loadJson<Tabular>(file)
  return { meta: t, rows: objectify(t) }
}

export function loadManifest(): Promise<Manifest> {
  return loadJson<Manifest>('manifest.json')
}
