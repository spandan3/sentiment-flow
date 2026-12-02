import { Check, Minus, X } from 'lucide-react'
import type { QACriterion } from '../lib/api'

export default function QAScorecard({ criteria }: { criteria: QACriterion[] }) {
  return (
    <ul className="scorecard">
      {criteria.map((c) => {
        const ratio = c.points == null ? 0 : c.points / c.max_points
        const icon = !c.applicable ? (
          <Minus size={14} />
        ) : ratio >= 0.99 ? (
          <Check size={14} />
        ) : ratio <= 0.01 ? (
          <X size={14} />
        ) : null
        const tone = !c.applicable ? 'na' : ratio >= 0.7 ? 'good' : ratio >= 0.4 ? 'ok' : 'bad'
        return (
          <li key={c.key} className={`criterion ${tone}`}>
            <div className="criterion-head">
              <span className="criterion-icon" aria-hidden>
                {icon}
              </span>
              <span className="criterion-label">{c.label}</span>
              <span className="criterion-points">
                {c.applicable ? `${formatPoints(c.points)} / ${c.max_points}` : 'n/a'}
              </span>
            </div>
            <div className="bar" aria-hidden>
              <span style={{ width: `${ratio * 100}%` }} />
            </div>
            <p className="criterion-evidence">{c.evidence}</p>
          </li>
        )
      })}
    </ul>
  )
}

function formatPoints(p: number | null) {
  if (p == null) return '–'
  return Number.isInteger(p) ? String(p) : p.toFixed(1)
}
