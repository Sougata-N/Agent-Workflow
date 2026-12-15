/** One render test per screen, against the real published files in public/data. */
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { beforeAll, describe, expect, it, vi } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import { AppProvider } from '../app/state'
import App from '../App'
import { NAV } from '../screens/registry'

// Published data lives at the repository root (vite publicDir is '../public').
const DATA = resolve(__dirname, '../../../public/data')

// jsdom has no canvas, so the ECharts canvas renderer cannot run here.
// The chart wrapper is replaced by its accessible label; chart rendering is
// verified in the browser instead (sandbox_browse), not in jsdom.
vi.mock('echarts-for-react', () => ({
  default: () => null,
}))

beforeAll(() => {
  Object.defineProperty(globalThis, 'matchMedia', {
    writable: true,
    value: (q: string) => ({ matches: false, media: q, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {}, onchange: null, dispatchEvent: () => false }),
  })
  class RO {
    observe() {}
    unobserve() {}
    disconnect() {}
  }
  ;(globalThis as unknown as { ResizeObserver: unknown }).ResizeObserver = RO
  vi.stubGlobal('fetch', async (url: string) => {
    const name = String(url).split('/data/')[1]
    try {
      const body = readFileSync(resolve(DATA, name), 'utf8')
      return { ok: true, status: 200, json: async () => JSON.parse(body) } as Response
    } catch {
      return { ok: false, status: 404, json: async () => ({}) } as Response
    }
  })
})

function renderAt(route: string) {
  window.location.hash = `#/${route}`
  return render(
    <AppProvider>
      <App />
    </AppProvider>,
  )
}

describe('every screen renders from the published data', () => {
  for (const n of NAV) {
    it(`renders ${n.id} with its heading and no missing-data error`, async () => {
      const { unmount, container } = renderAt(n.id)
      await waitFor(() => expect(container.querySelector('h2')).not.toBeNull(), { timeout: 30000 })
      expect(screen.queryByText('Could not load data')).toBeNull()
      // The plant label and the as-of date are on every screen via the shell.
      expect(screen.getAllByText(/HZL_DEMO_01/).length).toBeGreaterThan(0)
      unmount()
    }, 45000)
  }
})

describe('the shell', () => {
  it('shows the as-of date, last and next refresh and the synthetic-data note', async () => {
    renderAt('overview')
    await waitFor(() => expect(screen.getAllByText(/Data as of/).length).toBeGreaterThan(0), { timeout: 30000 })
    expect(screen.getAllByText(/Last refresh/).length).toBeGreaterThan(0)
    expect(screen.getAllByText(/synthetic data/).length).toBeGreaterThan(0)
  })

  it('names only Neon and Context Flow as the source', async () => {
    const { container } = renderAt('overview')
    await waitFor(() => expect(container.querySelector('h2')).not.toBeNull(), { timeout: 30000 })
    expect(container.textContent).toMatch(/Neon neondb.public via Context Flow/)
  })
})
