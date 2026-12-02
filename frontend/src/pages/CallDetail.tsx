import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ArrowLeft, Download, RefreshCw, Trash2 } from 'lucide-react'
import { api, type CallDetail as Detail } from '../lib/api'
import { formatTime, relativeDate } from '../lib/format'
import { useAsync } from '../lib/useAsync'
import { Card, ErrorBox, OutcomeBadge, ScoreRing, SentimentArc, Spinner, StatusBadge } from '../components/ui'
import SentimentTimeline from '../components/SentimentTimeline'
import QAScorecard from '../components/QAScorecard'
import MomentList from '../components/MomentList'
import Transcript from '../components/Transcript'

const pending = (c: Detail) => c.status === 'queued' || c.status === 'processing'

export default function CallDetail() {
  const { id = '' } = useParams()
  const navigate = useNavigate()
  const call = useAsync(() => api.call(id), [id], pending)
  const [active, setActive] = useState<number | null>(null)
  const [scroll, setScroll] = useState(false)
  const [busy, setBusy] = useState(false)
  const [actionError, setActionError] = useState<Error | null>(null)
  const audioRef = useRef<HTMLAudioElement>(null)
  const pollTimer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined)
  useEffect(() => () => clearTimeout(pollTimer.current), [])

  const select = (idx: number, fromTranscript = false) => {
    setActive(idx)
    setScroll(!fromTranscript)
    const seg = call.data?.segments[idx]
    if (seg && audioRef.current) {
      audioRef.current.currentTime = seg.start
    }
  }

  // Follow the audio: highlight the turn being played.
  useEffect(() => {
    const el = audioRef.current
    const segs = call.data?.segments
    if (!el || !segs) return
    const onTime = () => {
      const t = el.currentTime
      const seg = segs.find((s) => t >= s.start && t < s.end + 0.3)
      if (seg && !el.paused) {
        setActive(seg.idx)
        setScroll(true)
      }
    }
    el.addEventListener('timeupdate', onTime)
    return () => el.removeEventListener('timeupdate', onTime)
  }, [call.data?.segments])

  if (call.error) {
    return (
      <div className="stack">
        <BackLink />
        <ErrorBox error={call.error} onRetry={call.reload} />
      </div>
    )
  }
  if (!call.data) return <Spinner />
  const c = call.data

  const run = async (fn: () => Promise<unknown>) => {
    setBusy(true)
    setActionError(null)
    try {
      await fn()
    } catch (e) {
      setActionError(e as Error)
    } finally {
      setBusy(false)
    }
  }
  const reanalyze = () =>
    run(async () => {
      await api.reanalyze(c.id)
      call.setData({ ...c, status: 'queued' })
      // Poll until the background analysis finishes.
      const poll = async () => {
        const next = await call.reload()
        if (next && pending(next)) pollTimer.current = setTimeout(poll, 1200)
      }
      await poll()
    })
  const remove = () => {
    if (!window.confirm(`Delete “${c.title}”? This removes the uploaded file too.`)) return
    run(async () => {
      await api.remove(c.id)
      navigate('/calls')
    })
  }

  return (
    <div className="stack">
      <BackLink />
      <div className="call-head">
        <div className="call-head-main">
          <h1>{c.title}</h1>
          <div className="call-meta">
            <StatusBadge status={c.status} />
            {c.status === 'analyzed' && <OutcomeBadge outcome={c.outcome} />}
            <span>{c.source === 'audio' ? 'Audio recording' : 'Transcript'}</span>
            {c.duration_sec != null && (
              <span>
                {formatTime(c.duration_sec)}
                {c.timing_estimated && ' (estimated)'}
              </span>
            )}
            {c.language && <span>Language: {c.language}</span>}
            <span>Added {relativeDate(c.created_at)}</span>
            {c.is_sample && <span className="pill">sample</span>}
          </div>
        </div>
        <div className="row">
          <a className="btn" href={api.fileUrl(c.id)} download={c.original_filename ?? undefined}>
            <Download size={15} aria-hidden /> Original
          </a>
          <button className="btn" onClick={reanalyze} disabled={busy || pending(c)}>
            <RefreshCw size={15} aria-hidden /> Re-analyse
          </button>
          <button className="btn btn-danger" onClick={remove} disabled={busy}>
            <Trash2 size={15} aria-hidden /> Delete
          </button>
        </div>
      </div>
      {actionError && <ErrorBox error={actionError} />}

      {pending(c) && (
        <Card>
          <Spinner label={c.source === 'audio' ? 'Transcribing and analysing… this can take a minute for audio.' : 'Analysing…'} />
        </Card>
      )}
      {c.status === 'failed' && (
        <ErrorBox error={new Error(`Analysis failed: ${c.error ?? 'unknown error'}`)} onRetry={reanalyze} />
      )}

      {c.status === 'analyzed' && (
        <>
          <div className="overview">
            <Card className="overview-score">
              <ScoreRing score={c.qa_score} grade={c.qa_grade} />
              <div className="overview-arc">
                <span className="muted">Customer sentiment</span>
                <SentimentArc start={c.start_sentiment} end={c.end_sentiment} />
              </div>
            </Card>
            <Card title="Summary" className="overview-summary">
              <p>{c.summary}</p>
              {c.keywords && c.keywords.length > 0 && (
                <div className="keywords">
                  {c.keywords.map((k) => (
                    <span key={k} className="pill">
                      {k}
                    </span>
                  ))}
                </div>
              )}
            </Card>
          </div>

          <Card title="Sentiment over the call">
            {c.has_media && (
              <audio ref={audioRef} controls preload="metadata" src={api.fileUrl(c.id)} className="audio">
                Your browser can’t play this recording.
              </audio>
            )}
            <SentimentTimeline segments={c.segments} moments={c.moments ?? []} activeIdx={active} onSelect={(i) => select(i)} />
            {c.timing_estimated && (
              <p className="note">This transcript had no timestamps, so times are estimated from word counts.</p>
            )}
          </Card>

          <div className="detail-grid">
            <div className="stack">
              <Card title="Key moments">
                <MomentList moments={c.moments ?? []} onSelect={(i) => select(i)} />
              </Card>
              <Card title="QA scorecard">
                <QAScorecard criteria={c.qa_breakdown ?? []} />
              </Card>
            </div>
            <Card title="Transcript" className="transcript-card">
              <Transcript
                segments={c.segments}
                moments={c.moments ?? []}
                activeIdx={active}
                onSelect={(i) => select(i, true)}
                scrollToActive={scroll}
              />
            </Card>
          </div>
        </>
      )}
    </div>
  )
}

function BackLink() {
  return (
    <Link to="/calls" className="link back">
      <ArrowLeft size={14} aria-hidden /> All calls
    </Link>
  )
}
