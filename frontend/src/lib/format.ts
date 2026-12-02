export function formatTime(seconds: number | null | undefined): string {
  if (seconds == null || !Number.isFinite(seconds)) return '–'
  const s = Math.max(0, Math.round(seconds))
  const h = Math.floor(s / 3600)
  const m = Math.floor((s % 3600) / 60)
  const sec = String(s % 60).padStart(2, '0')
  return h ? `${h}:${String(m).padStart(2, '0')}:${sec}` : `${m}:${sec}`
}

export function formatSentiment(value: number | null | undefined): string {
  if (value == null) return '–'
  const fixed = value.toFixed(2)
  return value > 0 ? `+${fixed}` : fixed === '-0.00' ? '0.00' : fixed
}

export function sentimentTone(value: number | null | undefined): 'pos' | 'neg' | 'neu' {
  if (value == null) return 'neu'
  if (value >= 0.05) return 'pos'
  if (value <= -0.05) return 'neg'
  return 'neu'
}

export function scoreTone(score: number | null | undefined): 'good' | 'ok' | 'bad' | 'none' {
  if (score == null) return 'none'
  if (score >= 70) return 'good'
  if (score >= 50) return 'ok'
  return 'bad'
}

export function relativeDate(iso: string, now = new Date()): string {
  const then = new Date(iso)
  const diff = (now.getTime() - then.getTime()) / 1000
  if (diff < 60) return 'just now'
  if (diff < 3600) return `${Math.floor(diff / 60)} min ago`
  if (diff < 86400) return `${Math.floor(diff / 3600)} h ago`
  if (diff < 7 * 86400) return `${Math.floor(diff / 86400)} d ago`
  return then.toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' })
}

export const MOMENT_LABELS: Record<string, string> = {
  escalation_request: 'Escalation request',
  churn_risk: 'Churn risk',
  negative_spike: 'Sentiment drop',
  long_silence: 'Long silence',
  hold_or_transfer: 'Hold / transfer',
  empathy: 'Agent empathy',
  recovery: 'Sentiment recovery',
  resolution: 'Resolution confirmed',
}

export const momentLabel = (type: string) => MOMENT_LABELS[type] ?? type.replace(/_/g, ' ')
