import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { FileAudio, FileText, RotateCcw, Search } from 'lucide-react'
import { api } from '../lib/api'
import { formatTime, relativeDate } from '../lib/format'
import { useAsync } from '../lib/useAsync'
import { ErrorBox, FlagChips, OutcomeBadge, ScoreBadge, SentimentArc, Spinner, StatusBadge } from '../components/ui'

export default function Calls() {
  const [q, setQ] = useState('')
  const [query, setQuery] = useState('')
  const [reloading, setReloading] = useState(false)
  const [actionError, setActionError] = useState<Error | null>(null)
  const navigate = useNavigate()
  const calls = useAsync(
    () => api.calls({ q: query }),
    [query],
    (c) => c.items.some((i) => i.status === 'queued' || i.status === 'processing'),
  )

  const reloadSamples = async () => {
    setReloading(true)
    setActionError(null)
    try {
      await api.reloadSamples()
      await calls.reload()
    } catch (e) {
      setActionError(e as Error)
    } finally {
      setReloading(false)
    }
  }

  return (
    <div className="stack">
      <div className="page-head">
        <div>
          <h1>Calls</h1>
          <p className="muted">{calls.data ? `${calls.data.total} call${calls.data.total === 1 ? '' : 's'}` : ' '}</p>
        </div>
        <div className="row">
          <form
            className="search"
            role="search"
            onSubmit={(e) => {
              e.preventDefault()
              setQuery(q.trim())
            }}
          >
            <Search size={16} aria-hidden />
            <input
              value={q}
              onChange={(e) => {
                setQ(e.target.value)
                if (!e.target.value) setQuery('')
              }}
              placeholder="Search titles and summaries"
              aria-label="Search calls"
            />
          </form>
          <button className="btn" onClick={reloadSamples} disabled={reloading} title="Delete and re-load the bundled sample calls">
            <RotateCcw size={15} aria-hidden /> {reloading ? 'Reloading…' : 'Reset samples'}
          </button>
        </div>
      </div>

      {actionError && <ErrorBox error={actionError} />}
      {calls.error && <ErrorBox error={calls.error} onRetry={calls.reload} />}
      {!calls.data && !calls.error && <Spinner />}
      {calls.data && calls.data.items.length === 0 && (
        <div className="empty">
          <p>{query ? `No calls match “${query}”.` : 'No calls yet.'}</p>
          <Link to="/upload" className="btn btn-primary">
            Analyse a call
          </Link>
        </div>
      )}
      {calls.data && calls.data.items.length > 0 && (
        <div className="table-wrap">
          <table className="calls-table">
            <thead>
              <tr>
                <th>Call</th>
                <th className="num">QA</th>
                <th>Customer sentiment</th>
                <th>Outcome</th>
                <th className="num">Length</th>
                <th>Added</th>
              </tr>
            </thead>
            <tbody>
              {calls.data.items.map((c) => (
                <tr key={c.id} onClick={() => navigate(`/calls/${c.id}`)}>
                  <td>
                    <Link to={`/calls/${c.id}`} className="call-title" onClick={(e) => e.stopPropagation()}>
                      {c.source === 'audio' ? <FileAudio size={15} aria-hidden /> : <FileText size={15} aria-hidden />}
                      {c.title}
                    </Link>
                    <div className="call-sub">
                      {c.status !== 'analyzed' && <StatusBadge status={c.status} />}
                      {c.is_sample && <span className="pill">sample</span>}
                      <FlagChips flags={c.flags} />
                    </div>
                  </td>
                  <td className="num">
                    <ScoreBadge score={c.qa_score} grade={c.qa_grade} />
                  </td>
                  <td>
                    <SentimentArc start={c.start_sentiment} end={c.end_sentiment} />
                  </td>
                  <td>
                    <OutcomeBadge outcome={c.outcome} />
                  </td>
                  <td className="num muted">{formatTime(c.duration_sec)}</td>
                  <td className="muted nowrap">{relativeDate(c.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
