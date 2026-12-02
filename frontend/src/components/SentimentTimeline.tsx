import {
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceArea,
  ReferenceLine,
  ResponsiveContainer,
  Scatter,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import type { Moment, Segment } from '../lib/api'
import { formatSentiment, formatTime, momentLabel } from '../lib/format'

interface Point {
  t: number
  sentiment: number
  trend: number | null
  idx: number
  speaker: string
  text: string
}

const SPEAKER_COLOR: Record<string, string> = {
  customer: 'var(--customer)',
  agent: 'var(--agent)',
  unknown: 'var(--customer)',
}

function TooltipBody({ active, payload }: { active?: boolean; payload?: { payload: Point }[] }) {
  if (!active || !payload?.length) return null
  const p = payload[0].payload
  return (
    <div className="chart-tooltip">
      <div className="chart-tooltip-head">
        <span className={`speaker-dot ${p.speaker}`} /> {p.speaker} · {formatTime(p.t)} ·{' '}
        <strong>{formatSentiment(p.sentiment)}</strong>
      </div>
      <p>{p.text.length > 140 ? p.text.slice(0, 137) + '…' : p.text}</p>
    </div>
  )
}

export default function SentimentTimeline({
  segments,
  moments,
  activeIdx,
  onSelect,
}: {
  segments: Segment[]
  moments: Moment[]
  activeIdx: number | null
  onSelect: (idx: number) => void
}) {
  const points: Point[] = segments.map((s) => ({
    t: s.start,
    sentiment: s.sentiment,
    trend: s.speaker === 'agent' ? null : s.trend,
    idx: s.idx,
    speaker: s.speaker,
    text: s.text,
  }))
  const trendLine = points.filter((p) => p.trend != null)
  const hasAgent = segments.some((s) => s.speaker === 'agent')
  const maxT = Math.max(1, ...segments.map((s) => s.end))
  const marked = moments.filter((m) => m.severity === 'critical' || m.severity === 'warning')

  const dot = (speaker: string) =>
    function DotShape(props: { cx?: number; cy?: number; payload?: Point }) {
      const { cx = 0, cy = 0, payload } = props
      const active = payload?.idx === activeIdx
      return (
        <circle
          cx={cx}
          cy={cy}
          r={active ? 7 : 4.5}
          fill={SPEAKER_COLOR[speaker]}
          stroke={active ? 'var(--text)' : 'var(--surface)'}
          strokeWidth={active ? 2 : 1.5}
          style={{ cursor: 'pointer' }}
        />
      )
    }

  return (
    <div className="timeline">
      <ResponsiveContainer width="100%" height={280}>
        <ComposedChart margin={{ top: 12, right: 16, bottom: 4, left: -12 }}>
          <ReferenceArea y1={0.05} y2={1} fill="var(--pos)" fillOpacity={0.05} />
          <ReferenceArea y1={-1} y2={-0.05} fill="var(--neg)" fillOpacity={0.05} />
          <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" vertical={false} />
          <XAxis
            type="number"
            dataKey="t"
            domain={[0, maxT]}
            tickFormatter={formatTime}
            stroke="var(--muted)"
            fontSize={12}
            tickLine={false}
          />
          <YAxis
            type="number"
            dataKey="sentiment"
            domain={[-1, 1]}
            ticks={[-1, -0.5, 0, 0.5, 1]}
            stroke="var(--muted)"
            fontSize={12}
            tickLine={false}
          />
          <ReferenceLine y={0} stroke="var(--muted)" strokeOpacity={0.5} />
          {marked.map((m) => (
            <ReferenceLine
              key={`${m.type}-${m.segment}`}
              x={m.time}
              stroke={m.severity === 'critical' ? 'var(--neg)' : 'var(--warn)'}
              strokeDasharray="4 3"
              label={{ value: '!', position: 'top', fill: 'var(--neg)', fontSize: 12, fontWeight: 700 }}
              ifOverflow="extendDomain"
            >
              <title>{momentLabel(m.type)}</title>
            </ReferenceLine>
          ))}
          <Tooltip content={<TooltipBody />} cursor={{ stroke: 'var(--border)' }} />
          <Line
            data={trendLine}
            dataKey="trend"
            type="monotone"
            stroke="var(--customer)"
            strokeWidth={2.5}
            dot={false}
            activeDot={false}
            isAnimationActive={false}
            name="Customer trend"
          />
          {hasAgent && (
            <Scatter
              data={points.filter((p) => p.speaker === 'agent')}
              shape={dot('agent')}
              onClick={(p: { payload?: Point }) => p.payload && onSelect(p.payload.idx)}
              isAnimationActive={false}
              name="Agent"
            />
          )}
          <Scatter
            data={points.filter((p) => p.speaker !== 'agent')}
            shape={dot(hasAgent ? 'customer' : 'unknown')}
            onClick={(p: { payload?: Point }) => p.payload && onSelect(p.payload.idx)}
            isAnimationActive={false}
            name="Customer"
          />
        </ComposedChart>
      </ResponsiveContainer>
      <div className="legend">
        <span>
          <span className="speaker-dot customer" /> {hasAgent ? 'Customer turn' : 'Turn'}
        </span>
        {hasAgent && (
          <span>
            <span className="speaker-dot agent" /> Agent turn
          </span>
        )}
        <span>
          <span className="legend-line" /> Customer trend (last 3 turns)
        </span>
        {marked.length > 0 && (
          <span>
            <span className="legend-flag" /> Flagged moment
          </span>
        )}
      </div>
    </div>
  )
}
