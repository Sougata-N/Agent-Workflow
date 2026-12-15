import type { ReactNode } from 'react'
import { useApp } from '../app/state'
import { dateStr, dateTimeStr } from '../data/format'
import { NAV } from '../screens/registry'
import { FilterBar } from './FilterBar'

export function Shell({ children }: { children: ReactNode }) {
  const { route, go, manifest, theme, toggleTheme } = useApp()

  return (
    <div className="min-h-full bg-bg">
      <header className="border-b border-line bg-surface sticky top-0 z-30 md:h-[var(--hdr-h)]">
        <div className="mx-auto max-w-[1600px] px-4 py-3 md:h-full flex flex-wrap items-center gap-3 justify-between">
          <div className="min-w-0">
            <h1 className="text-base font-semibold text-fg truncate">HZL AI inventory control</h1>
            <p className="text-xs text-muted truncate">
              Plant HZL_DEMO_01 · ZSPR / ZSPN · Neon neondb.public via Context Flow
            </p>
          </div>
          <div className="flex items-center gap-4 text-xs">
            <div className="hidden sm:block text-right">
              <div className="text-muted">
                Data as of <span className="num font-medium text-fg">{dateStr(manifest?.asOfDate)}</span>
              </div>
              <div className="text-faint num">
                Last refresh {dateTimeStr(manifest?.refresh.lastRefresh)} · Next {dateTimeStr(manifest?.refresh.nextRefresh)}
              </div>
            </div>
            <button className="btn no-print" onClick={toggleTheme} aria-label="Toggle colour theme">
              {theme === 'light' ? 'Dark' : 'Light'}
            </button>
          </div>
        </div>

      </header>

      <div className="md:flex">
        <nav
          aria-label="Screens"
          className="no-print border-b border-line bg-surface md:w-60 md:shrink-0 md:border-b-0 md:border-r md:sticky md:top-[var(--hdr-h)] md:h-[calc(100vh-var(--hdr-h))] md:overflow-y-auto [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
        >
          <div className="px-2 py-2 flex gap-1 overflow-x-auto md:flex-col md:overflow-x-visible md:gap-0.5 md:py-3">
            {NAV.map((n) => (
              <button
                key={n.id}
                onClick={() => go(n.id)}
                aria-current={route === n.id ? 'page' : undefined}
                className={`px-3 py-2 text-sm text-left whitespace-nowrap rounded-md border-b-2 md:border-b-0 md:border-l-2 md:rounded-l-none transition ${
                  route === n.id
                    ? 'border-accent text-accent font-medium md:bg-bg'
                    : 'border-transparent text-muted hover:text-fg'
                }`}
              >
                {n.label}
              </button>
            ))}
          </div>
        </nav>

        <div className="min-w-0 flex-1">
          <FilterBar />

          <main className="mx-auto max-w-[1280px] px-4 py-6">
        <div className="sm:hidden mb-4 text-xs text-muted card p-3">
          Data as of <span className="num font-medium text-fg">{dateStr(manifest?.asOfDate)}</span> · last refresh{' '}
          <span className="num">{dateTimeStr(manifest?.refresh.lastRefresh)}</span> · next{' '}
          <span className="num">{dateTimeStr(manifest?.refresh.nextRefresh)}</span>
        </div>
        {children}
          </main>

          <footer className="border-t border-line bg-surface">
        <div className="mx-auto max-w-[1280px] px-4 py-4 text-xs text-faint space-y-1">
          <p>{manifest?.dataLabel}</p>
          <p>{manifest?.disclaimer}</p>
          <p>Variance = Plan - PO (positive means under plan). Refresh schedule: {manifest?.refresh.schedule}.</p>
        </div>
          </footer>
        </div>
      </div>
    </div>
  )
}
