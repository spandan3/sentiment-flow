import type { ReactNode } from 'react'
import { AlertTriangle, Loader2 } from 'lucide-react'
import type { CallStatus } from '../lib/api'
import { formatSentiment, momentLabel, scoreTone, sentimentTone } from '../lib/format'

export function ScoreBadge({ score, grade }: { score: number | null; grade?: string | null }) {
  if (score == null) return <span className="score-badge none">–</span>
  return (
    <span className={`score-badge ${scoreTone(score)}`} title={grade ?? undefined}>
      {Math.round(score)}
    </span>
  )
}

export function ScoreRing({ score, grade }: { score: number | null; grade: string | null }) {
  const r = 34
  const c = 2 * Math.PI * r
  const pct = Math.max(0, Math.min(100, score ?? 0)) / 100
  return (
    <div className={`score-ring ${scoreTone(score)}`} role="img" aria-label={`QA score ${score ?? 'n/a'}`}>
      <svg viewBox="0 0 80 80" width="96" height="96" aria-hidden>
        <circle cx="40" cy="40" r={r} className="track" />
        <circle
          cx="40"
          cy="40"
          r={r}
          className="value"
          strokeDasharray={`${c * pct} ${c}`}
          transform="rotate(-90 40 40)"
        />
      </svg>
      <div className="score-ring-label">
        <strong>{score == null ? '–' : Math.round(score)}</strong>
        <span>{grade ?? 'QA score'}</span>
      </div>
    </div>
  )
}

export function Sentiment({ value }: { value: number | null | undefined }) {
  return <span className={`sentiment ${sentimentTone(value)}`}>{formatSentiment(value)}</span>
}

export function SentimentArc({ start, end }: { start: number | null; end: number | null }) {
  if (start == null || end == null) return <span className="muted">–</span>
  return (
    <span className="arc">
      <Sentiment value={start} />
      <span className="arc-arrow" aria-hidden>
        →
      </span>
      <Sentiment value={end} />
    </span>
  )
}

const STATUS_TEXT: Record<CallStatus, string> = {
  queued: 'Queued',
  processing: 'Analysing',
  analyzed: 'Analysed',
  failed: 'Failed',
}

export function StatusBadge({ status }: { status: CallStatus }) {
  return (
    <span className={`status status-${status}`}>
      {(status === 'queued' || status === 'processing') && <Loader2 size={12} className="spin" aria-hidden />}
      {STATUS_TEXT[status]}
    </span>
  )
}

export function OutcomeBadge({ outcome }: { outcome: string | null }) {
  if (!outcome) return <span className="muted">–</span>
  return <span className={`outcome outcome-${outcome}`}>{outcome}</span>
}

export function FlagChips({ flags }: { flags: string[] }) {
  if (!flags.length) return null
  return (
    <span className="flags">
      {flags.map((f) => (
        <span key={f} className="flag">
          <AlertTriangle size={11} aria-hidden />
          {momentLabel(f)}
        </span>
      ))}
    </span>
  )
}

export function Card({ title, action, children, className = '' }: {
  title?: ReactNode
  action?: ReactNode
  children: ReactNode
  className?: string
}) {
  return (
    <section className={`card ${className}`}>
      {(title || action) && (
        <header className="card-header">
          {title && <h2>{title}</h2>}
          {action}
        </header>
      )}
      {children}
    </section>
  )
}

export function ErrorBox({ error, onRetry }: { error: Error; onRetry?: () => void }) {
  return (
    <div className="error-box" role="alert">
      <AlertTriangle size={18} aria-hidden />
      <span>{error.message}</span>
      {onRetry && (
        <button className="btn btn-small" onClick={onRetry}>
          Retry
        </button>
      )}
    </div>
  )
}

export function Spinner({ label = 'Loading…' }: { label?: string }) {
  return (
    <div className="spinner">
      <Loader2 className="spin" size={20} aria-hidden /> {label}
    </div>
  )
}
