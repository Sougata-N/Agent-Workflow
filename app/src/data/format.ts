// Number, INR (Indian lakh/crore) and date formatting. Every figure carries its unit.

export function inrFull(v: number): string {
  return '₹' + new Intl.NumberFormat('en-IN', { maximumFractionDigits: 0 }).format(Math.round(v))
}

/** Short Indian format: Cr / L / K. Full value belongs in the tooltip. */
export function inrShort(v: number | null | undefined): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '--'
  const a = Math.abs(v)
  const s = v < 0 ? '-' : ''
  if (a >= 1e7) return `${s}₹${(a / 1e7).toFixed(2)} Cr`
  if (a >= 1e5) return `${s}₹${(a / 1e5).toFixed(2)} L`
  if (a >= 1e3) return `${s}₹${(a / 1e3).toFixed(1)} K`
  return `${s}₹${a.toFixed(0)}`
}

export function qty(v: number | null | undefined, uom?: string): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '--'
  const n = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 3 }).format(v)
  return uom ? `${n} ${uom}` : n
}

export function num(v: number | null | undefined, dp = 2): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '--'
  return new Intl.NumberFormat('en-IN', { maximumFractionDigits: dp, minimumFractionDigits: dp }).format(v)
}

export function pct(v: number | null | undefined, dp = 1): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '--'
  return `${v.toFixed(dp)}%`
}

export function dateStr(v: string | null | undefined): string {
  if (!v) return '--'
  const d = new Date(v)
  if (Number.isNaN(d.getTime())) return String(v)
  return d.toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' })
}

export function dateTimeStr(v: string | null | undefined): string {
  if (!v) return '--'
  const d = new Date(v)
  if (Number.isNaN(d.getTime())) return String(v)
  return d.toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', dateStyle: 'medium', timeStyle: 'short' }) + ' IST'
}

/** Fiscal year Apr-Mar; halves Apr-Sep / Oct-Mar. */
export function fiscalYear(iso: string): string {
  const d = new Date(iso)
  const y = d.getUTCFullYear()
  const m = d.getUTCMonth() + 1
  const start = m >= 4 ? y : y - 1
  return `FY${start}-${String((start + 1) % 100).padStart(2, '0')}`
}

export function fiscalHalf(iso: string): 'H1 (Apr-Sep)' | 'H2 (Oct-Mar)' {
  const m = new Date(iso).getUTCMonth() + 1
  return m >= 4 && m <= 9 ? 'H1 (Apr-Sep)' : 'H2 (Oct-Mar)'
}

export function toCsv(columns: string[], rows: unknown[][]): string {
  const esc = (x: unknown) => {
    const s = x === null || x === undefined ? '' : String(x)
    return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s
  }
  return [columns.join(','), ...rows.map((r) => r.map(esc).join(','))].join('\n')
}

export function downloadCsv(name: string, columns: string[], rows: unknown[][]): void {
  const blob = new Blob([toCsv(columns, rows)], { type: 'text/csv;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = name.endsWith('.csv') ? name : `${name}.csv`
  a.click()
  URL.revokeObjectURL(url)
}

const FRIENDLY: Record<string, string> = {
  NM: 'Non-moving',
  SM: 'Slow-moving',
  NO_MOVEMENT: 'No movement',
  DOH_OVER_180: 'Days on hand over 180',
  GROSS_INVENTORY_VALUE_INR: 'Gross inventory value',
  NON_MOVING_VALUE_INR: 'Non-moving inventory value',
  SLOW_MOVING_VALUE_INR: 'Slow-moving inventory value',
  OBSOLETE_VALUE_INR: 'Obsolete inventory value',
  PR_COUNT: 'PRs raised per month',
  DAYS_ON_HAND: 'Days on hand',
}

/** Readable label for a system code such as CRITICAL_SHORTAGE; ids (HZL...) and unknown text pass through. */
export function friendly(code: string): string {
  if (FRIENDLY[code]) return FRIENDLY[code]
  if (!/^[A-Z0-9]+(_[A-Z0-9]+)*$/.test(code) || /^HZL/.test(code) || /^\d/.test(code) || !code.includes('_')) {
    return /^[A-Z]{4,}$/.test(code) && !/^Z[A-Z]{3}$/.test(code) ? code.charAt(0) + code.slice(1).toLowerCase() : code
  }
  const t = code.replace(/_/g, ' ').toLowerCase()
  return t.charAt(0).toUpperCase() + t.slice(1)
}
