import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import { EMPTY_FILTERS, type Filters } from '../data/selectors'
import { loadManifest } from '../data/load'
import type { Manifest } from '../data/types'

function parseHash(): { route: string; filters: Filters } {
  const raw = window.location.hash.replace(/^#\/?/, '')
  const [path, qs] = raw.split('?')
  const p = new URLSearchParams(qs ?? '')
  const filters = { ...EMPTY_FILTERS }
  for (const k of Object.keys(EMPTY_FILTERS) as (keyof Filters)[]) {
    const v = p.get(k)
    if (v) filters[k] = v
  }
  return { route: path || 'overview', filters }
}

function writeHash(route: string, filters: Filters) {
  const p = new URLSearchParams()
  for (const k of Object.keys(EMPTY_FILTERS) as (keyof Filters)[]) {
    if (filters[k] !== 'ALL') p.set(k, filters[k])
  }
  const qs = p.toString()
  const next = `#/${route}${qs ? `?${qs}` : ''}`
  if (window.location.hash !== next) window.history.replaceState(null, '', next)
}

interface Ctx {
  route: string
  go: (r: string) => void
  filters: Filters
  setFilter: (k: keyof Filters, v: string) => void
  resetFilters: () => void
  manifest: Manifest | null
  theme: 'light' | 'dark'
  toggleTheme: () => void
}

const AppCtx = createContext<Ctx | null>(null)

export function AppProvider({ children }: { children: ReactNode }) {
  const init = parseHash()
  const [route, setRoute] = useState(init.route)
  const [filters, setFilters] = useState<Filters>(init.filters)
  const [manifest, setManifest] = useState<Manifest | null>(null)
  const [theme, setTheme] = useState<'light' | 'dark'>(
    () => (localStorage.getItem('hzl-theme') as 'light' | 'dark') ?? 'light',
  )

  useEffect(() => {
    loadManifest().then(setManifest).catch(() => setManifest(null))
  }, [])

  useEffect(() => {
    document.documentElement.classList.toggle('dark', theme === 'dark')
    localStorage.setItem('hzl-theme', theme)
  }, [theme])

  useEffect(() => {
    writeHash(route, filters)
  }, [route, filters])

  useEffect(() => {
    const onHash = () => {
      const h = parseHash()
      setRoute(h.route)
      setFilters(h.filters)
    }
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [])

  const setFilter = useCallback((k: keyof Filters, v: string) => {
    setFilters((f) => ({ ...f, [k]: v }))
  }, [])

  const value = useMemo<Ctx>(
    () => ({
      route,
      go: setRoute,
      filters,
      setFilter,
      resetFilters: () => setFilters({ ...EMPTY_FILTERS }),
      manifest,
      theme,
      toggleTheme: () => setTheme((t) => (t === 'light' ? 'dark' : 'light')),
    }),
    [route, filters, setFilter, manifest, theme],
  )

  return <AppCtx.Provider value={value}>{children}</AppCtx.Provider>
}

export function useApp(): Ctx {
  const c = useContext(AppCtx)
  if (!c) throw new Error('useApp outside AppProvider')
  return c
}
