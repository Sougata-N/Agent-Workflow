import type { ReactNode } from 'react'
import { inrFull } from '../data/format'

export function Card({ children, className = '' }: { children: ReactNode; className?: string }) {
  return <div className={`card p-4 ${className}`}>{children}</div>
}

export function SectionTitle({ title, sub, right }: { title: string; sub?: string; right?: ReactNode }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-2 mb-3">
      <div>
        <h2 className="text-lg font-semibold text-fg">{title}</h2>
        {sub && <p className="text-xs text-muted mt-1 max-w-3xl">{sub}</p>}
      </div>
      {right}
    </div>
  )
}

export function Tile({
  label,
  value,
  unit,
  sub,
  tone = 'neutral',
  title,
}: {
  label: string
  value: string
  unit?: string
  sub?: string
  tone?: 'neutral' | 'good' | 'warn' | 'bad' | 'accent'
  title?: string
}) {
  const toneCls =
    tone === 'good' ? 'text-good' : tone === 'warn' ? 'text-warn' : tone === 'bad' ? 'text-bad' : tone === 'accent' ? 'text-accent' : 'text-fg'
  return (
    <div className="card p-4 flex flex-col gap-1" title={title}>
      <span className="text-xs font-medium text-muted uppercase tracking-wide">{label}</span>
      <span className={`num text-2xl font-semibold ${toneCls}`}>
        {value}
        {unit && <span className="text-sm font-medium text-muted ml-1">{unit}</span>}
      </span>
      {sub && <span className="text-xs text-faint">{sub}</span>}
    </div>
  )
}

export function Badge({ children, tone = 'neutral' }: { children: ReactNode; tone?: 'neutral' | 'good' | 'warn' | 'bad' | 'info' | 'accent' }) {
  const map: Record<string, string> = {
    neutral: 'bg-surface2 text-muted',
    good: 'bg-surface2 text-good',
    warn: 'bg-surface2 text-warn',
    bad: 'bg-surface2 text-bad',
    info: 'bg-surface2 text-info',
    accent: 'bg-surface2 text-accent',
  }
  return <span className={`inline-flex items-center rounded px-2 py-0.5 text-xs font-medium border border-line ${map[tone]}`}>{children}</span>
}

export function SimulatedTag({ what = 'Simulated - not connected' }: { what?: string }) {
  return <Badge tone="warn">{what}</Badge>
}

export function Empty({ title, hint }: { title: string; hint?: string }) {
  return (
    <div className="card p-8 text-center">
      <p className="text-base font-medium text-fg">{title}</p>
      {hint && <p className="text-sm text-muted mt-1">{hint}</p>}
    </div>
  )
}

export function Skeleton({ rows = 4 }: { rows?: number }) {
  return (
    <div className="grid gap-3" aria-busy="true" aria-label="Loading">
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="card h-16 opacity-60" />
      ))}
    </div>
  )
}

export function ErrorNote({ message }: { message: string }) {
  return (
    <div className="card p-4 border-l-4" style={{ borderLeftColor: 'var(--bad)' }}>
      <p className="text-sm font-medium text-bad">Could not load data</p>
      <p className="text-xs text-muted mt-1">{message}</p>
    </div>
  )
}

export function Money({ v }: { v: number }) {
  return <span className="num" title={inrFull(v)}>{inrShortSafe(v)}</span>
}

function inrShortSafe(v: number) {
  const a = Math.abs(v)
  const s = v < 0 ? '-' : ''
  if (a >= 1e7) return `${s}₹${(a / 1e7).toFixed(2)} Cr`
  if (a >= 1e5) return `${s}₹${(a / 1e5).toFixed(2)} L`
  if (a >= 1e3) return `${s}₹${(a / 1e3).toFixed(1)} K`
  return `${s}₹${a.toFixed(0)}`
}

export function Details({ children, summary = 'How this is calculated' }: { children: ReactNode; summary?: string }) {
  return (
    <details className="text-xs text-muted -mt-3 no-print">
      <summary className="cursor-pointer select-none text-faint hover:text-fg">{summary}</summary>
      <div className="mt-2 max-w-3xl space-y-1">{children}</div>
    </details>
  )
}

export function Note({ children }: { children: ReactNode }) {
  return <p className="text-xs text-faint mt-2">{children}</p>
}
