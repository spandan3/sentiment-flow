import { AlertOctagon, AlertTriangle, Heart, Info, PhoneForwarded, Smile, Timer, TrendingDown } from 'lucide-react'
import type { Moment } from '../lib/api'
import { formatTime, momentLabel } from '../lib/format'

const ICONS: Record<string, typeof Info> = {
  escalation_request: AlertOctagon,
  churn_risk: AlertTriangle,
  negative_spike: TrendingDown,
  long_silence: Timer,
  hold_or_transfer: PhoneForwarded,
  empathy: Heart,
  recovery: Smile,
  resolution: Smile,
}

export default function MomentList({ moments, onSelect }: { moments: Moment[]; onSelect: (idx: number) => void }) {
  if (!moments.length) return <p className="muted">Nothing flagged on this call.</p>
  return (
    <ol className="moments">
      {moments.map((m) => {
        const Icon = ICONS[m.type] ?? Info
        return (
          <li key={`${m.type}-${m.segment}`}>
            <button className={`moment sev-${m.severity}`} onClick={() => onSelect(m.segment)}>
              <span className="moment-icon" aria-hidden>
                <Icon size={15} />
              </span>
              <span className="moment-body">
                <span className="moment-title">
                  {momentLabel(m.type)} <span className="moment-time">{formatTime(m.time)}</span>
                </span>
                <span className="moment-detail">{m.detail}</span>
              </span>
            </button>
          </li>
        )
      })}
    </ol>
  )
}
