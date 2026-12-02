/** Display helpers for calibration metrics. */

const isNum = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v)

/** "1.8 % (19 px)" — % of screen height first so different screens can be compared. */
export function formatDistance(px?: number | null, pct?: number | null): string {
  if (!isNum(px)) return '—'
  const pxText = `${Math.round(px)} px`
  return isNum(pct) ? `${pct.toFixed(1)} % (${pxText})` : pxText
}

/** "1.4 s" or "650 ms" */
export function formatDuration(ms?: number | null): string {
  if (!isNum(ms)) return '—'
  return ms >= 1000 ? `${(ms / 1000).toFixed(1)} s` : `${Math.round(ms)} ms`
}

/** "+0.9 s" / "−0.3 s" (trend of time to fixation: second half vs first half) */
export function formatTrend(ms?: number | null): string {
  if (!isNum(ms)) return '—'
  const sign = ms > 0 ? '+' : ms < 0 ? '−' : '±'
  return `${sign}${formatDuration(Math.abs(ms))}`
}

export function formatDate(iso?: string | null, locale?: string): string {
  if (!iso) return '—'
  const d = new Date(iso)
  return Number.isNaN(d.getTime())
    ? iso
    : d.toLocaleString(locale, { dateStyle: 'medium', timeStyle: 'short' })
}
