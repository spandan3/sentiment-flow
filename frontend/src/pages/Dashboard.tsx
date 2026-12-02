import { Link } from 'react-router-dom'
import { Bar, BarChart, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { ArrowRight } from 'lucide-react'
import { api } from '../lib/api'
import { formatSentiment, momentLabel, relativeDate, scoreTone } from '../lib/format'
import { useAsync } from '../lib/useAsync'
import { Card, ErrorBox, FlagChips, OutcomeBadge, ScoreBadge, SentimentArc, Spinner } from '../components/ui'

const MOMENT_ORDER = [
  'escalation_request',
  'churn_risk',
  'negative_spike',
  'long_silence',
  'hold_or_transfer',
  'empathy',
  'recovery',
  'resolution',
]
const NEGATIVE_MOMENTS = new Set(['escalation_request', 'churn_risk', 'negative_spike', 'long_silence'])

export default function Dashboard() {
  const stats = useAsync(() => api.stats(), [], (s) => s.pending > 0)
  const calls = useAsync(() => api.calls(), [], (c) => c.items.some((i) => i.status === 'queued' || i.status === 'processing'))

  const error = stats.error ?? calls.error
  if (error)
    return (
      <ErrorBox
        error={error}
        onRetry={() => {
          stats.reload()
          calls.reload()
        }}
      />
    )
  if (!stats.data || !calls.data) return <Spinner />
  const s = stats.data
  const analysed = calls.data.items.filter((c) => c.status === 'analyzed')
  const attention = [...analysed]
    .filter((c) => (c.qa_score ?? 100) < 70 || c.flags.length)
    .sort((a, b) => (a.qa_score ?? 0) - (b.qa_score ?? 0))
    .slice(0, 4)
  const scoreData = [...analysed]
    .sort((a, b) => (b.qa_score ?? 0) - (a.qa_score ?? 0))
    .map((c) => ({ id: c.id, name: c.title, score: c.qa_score ?? 0 }))
  const momentData = MOMENT_ORDER.filter((t) => s.moment_counts[t]).map((t) => ({
    type: t,
    name: momentLabel(t),
    count: s.moment_counts[t],
  }))

  return (
    <div className="stack">
      <div className="page-head">
        <div>
          <h1>Support QA overview</h1>
          <p className="muted">
            {s.analyzed} analysed call{s.analyzed === 1 ? '' : 's'}
            {s.pending > 0 && ` · ${s.pending} in progress`}
            {s.failed > 0 && ` · ${s.failed} failed`}
          </p>
        </div>
        <Link to="/upload" className="btn btn-primary">
          Analyse a call
        </Link>
      </div>

      <div className="kpis">
        <Kpi label="Average QA score" value={s.avg_qa_score == null ? '–' : Math.round(s.avg_qa_score).toString()} tone={scoreTone(s.avg_qa_score)} hint="0–100 rubric" />
        <Kpi label="Resolution rate" value={s.resolution_rate == null ? '–' : `${Math.round(s.resolution_rate * 100)}%`} hint="fix confirmed on the call" />
        <Kpi label="Avg customer sentiment" value={formatSentiment(s.avg_sentiment)} hint="−1 to +1" />
        <Kpi label="Flagged calls" value={String(s.flagged_calls)} tone={s.flagged_calls ? 'bad' : 'good'} hint="escalation or churn risk" />
      </div>

      <div className="grid-2">
        <Card title="QA score by call">
          {scoreData.length ? (
            <ResponsiveContainer width="100%" height={280}>
              <BarChart data={scoreData} layout="vertical" margin={{ left: 8, right: 24 }}>
                <XAxis type="number" domain={[0, 100]} stroke="var(--muted)" fontSize={12} tickLine={false} />
                <YAxis type="category" dataKey="name" width={200} stroke="var(--muted)" tickLine={false} tick={<AxisLabel max={28} />} />
                <Tooltip cursor={{ fill: 'var(--hover)' }} contentStyle={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 8 }} formatter={(v) => [Math.round(Number(v)), 'QA score']} />
                <Bar dataKey="score" radius={[0, 4, 4, 0]} maxBarSize={22}>
                  {scoreData.map((d) => (
                    <Cell key={d.id} fill={`var(--score-${scoreTone(d.score)})`} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <p className="muted">No analysed calls yet.</p>
          )}
        </Card>
        <Card title="Moments flagged across calls">
          {momentData.length ? (
            <ResponsiveContainer width="100%" height={280}>
              <BarChart data={momentData} layout="vertical" margin={{ left: 8, right: 24 }}>
                <XAxis type="number" allowDecimals={false} stroke="var(--muted)" fontSize={12} tickLine={false} />
                <YAxis type="category" dataKey="name" width={150} stroke="var(--muted)" tickLine={false} tick={<AxisLabel max={24} />} />
                <Tooltip cursor={{ fill: 'var(--hover)' }} contentStyle={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 8 }} />
                <Bar dataKey="count" radius={[0, 4, 4, 0]} maxBarSize={20}>
                  {momentData.map((d) => (
                    <Cell key={d.type} fill={NEGATIVE_MOMENTS.has(d.type) ? 'var(--neg)' : d.type === 'hold_or_transfer' ? 'var(--muted)' : 'var(--pos)'} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <p className="muted">Nothing flagged yet.</p>
          )}
        </Card>
      </div>

      <Card
        title="Needs attention"
        action={
          <Link to="/calls" className="link">
            All calls <ArrowRight size={14} />
          </Link>
        }
      >
        {attention.length ? (
          <ul className="attention">
            {attention.map((c) => (
              <li key={c.id}>
                <Link to={`/calls/${c.id}`} className="attention-row">
                  <ScoreBadge score={c.qa_score} grade={c.qa_grade} />
                  <span className="attention-main">
                    <span className="attention-title">{c.title}</span>
                    <span className="attention-meta">
                      <OutcomeBadge outcome={c.outcome} /> <SentimentArc start={c.start_sentiment} end={c.end_sentiment} />{' '}
                      <span className="muted">{relativeDate(c.created_at)}</span>
                    </span>
                  </span>
                  <FlagChips flags={c.flags} />
                </Link>
              </li>
            ))}
          </ul>
        ) : (
          <p className="muted">Every analysed call scored 70+ with no escalations. 🎉</p>
        )}
      </Card>
    </div>
  )
}

/** Single-line axis label (Recharts wraps long category names by default). */
function AxisLabel({ x = 0, y = 0, payload, max }: { x?: number; y?: number; payload?: { value: string }; max: number }) {
  const text = payload?.value ?? ''
  return (
    <text x={x} y={y} dy={4} textAnchor="end" fill="var(--muted)" fontSize={12}>
      <title>{text}</title>
      {text.length > max ? text.slice(0, max - 1) + '…' : text}
    </text>
  )
}

function Kpi({ label, value, hint, tone }: { label: string; value: string; hint?: string; tone?: string }) {
  return (
    <div className={`kpi ${tone ? `tone-${tone}` : ''}`}>
      <span className="kpi-label">{label}</span>
      <span className="kpi-value">{value}</span>
      {hint && <span className="kpi-hint">{hint}</span>}
    </div>
  )
}
