import { useEffect, useRef } from 'react'
import type { Moment, Segment } from '../lib/api'
import { formatSentiment, formatTime, momentLabel, sentimentTone } from '../lib/format'

export default function Transcript({
  segments,
  moments,
  activeIdx,
  onSelect,
  scrollToActive,
}: {
  segments: Segment[]
  moments: Moment[]
  activeIdx: number | null
  onSelect: (idx: number) => void
  scrollToActive: boolean
}) {
  const refs = useRef<Record<number, HTMLLIElement | null>>({})
  const bySegment = new Map<number, Moment[]>()
  for (const m of moments) bySegment.set(m.segment, [...(bySegment.get(m.segment) ?? []), m])

  useEffect(() => {
    if (scrollToActive && activeIdx != null) {
      refs.current[activeIdx]?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
    }
  }, [activeIdx, scrollToActive])

  return (
    <ol className="transcript">
      {segments.map((s) => {
        const tags = bySegment.get(s.idx) ?? []
        return (
          <li
            key={s.idx}
            ref={(el) => {
              refs.current[s.idx] = el
            }}
            className={`turn ${s.speaker} ${s.idx === activeIdx ? 'active' : ''}`}
            onClick={() => onSelect(s.idx)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault()
                onSelect(s.idx)
              }
            }}
            tabIndex={0}
            aria-current={s.idx === activeIdx ? 'true' : undefined}
            aria-label={`${s.speaker === 'unknown' ? 'Speaker' : s.speaker} at ${formatTime(s.start)}, sentiment ${formatSentiment(s.sentiment)}`}
          >
            <span className={`turn-strip ${sentimentTone(s.sentiment)}`} aria-hidden />
            <div className="turn-meta">
              <span className="turn-speaker">{s.speaker === 'unknown' ? 'Speaker' : s.speaker}</span>
              <span className="turn-time">{formatTime(s.start)}</span>
              <span className={`turn-score ${sentimentTone(s.sentiment)}`} title="Sentiment">
                {formatSentiment(s.sentiment)}
              </span>
            </div>
            <p className="turn-text">{s.text}</p>
            {tags.length > 0 && (
              <div className="turn-tags">
                {tags.map((m) => (
                  <span key={m.type} className={`tag sev-${m.severity}`}>
                    {momentLabel(m.type)}
                  </span>
                ))}
              </div>
            )}
          </li>
        )
      })}
    </ol>
  )
}
