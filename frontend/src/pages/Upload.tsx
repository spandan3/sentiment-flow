import { useRef, useState, type DragEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { ClipboardPaste, FileUp, Info, UploadCloud } from 'lucide-react'
import { api } from '../lib/api'
import { useAsync } from '../lib/useAsync'
import { Card, ErrorBox } from '../components/ui'

const EXAMPLE = `[00:00] Agent: Thanks for calling Acme, this is Lee. How can I help?
[00:04] Customer: Hi, I was charged twice for my order and I'm pretty annoyed.
[00:11] Agent: I'm sorry about that, let me take a look.
[00:20] Agent: I can see the duplicate charge. I've refunded it, you'll see it in 3 to 5 days.
[00:29] Customer: Great, thank you, that's sorted then.
[00:33] Agent: Anything else I can help with? Have a great day!`

export default function Upload() {
  const navigate = useNavigate()
  const config = useAsync(() => api.config(), [])
  const [mode, setMode] = useState<'file' | 'paste'>('file')
  const [file, setFile] = useState<File | null>(null)
  const [text, setText] = useState('')
  const [title, setTitle] = useState('')
  const [dragging, setDragging] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<Error | null>(null)
  const inputRef = useRef<HTMLInputElement>(null)

  const cfg = config.data
  const audioOk = cfg ? cfg.transcriber !== 'none' : true
  const accept = cfg ? [...cfg.transcript_extensions, ...(audioOk ? cfg.audio_extensions : [])].join(',') : undefined

  const onDrop = (e: DragEvent) => {
    e.preventDefault()
    setDragging(false)
    const f = e.dataTransfer.files[0]
    if (f) setFile(f)
  }

  const submit = async () => {
    setSubmitting(true)
    setError(null)
    try {
      const call =
        mode === 'file' && file ? await api.upload(file, title.trim()) : await api.paste(text, title.trim())
      navigate(`/calls/${call.id}`)
    } catch (e) {
      setError(e as Error)
      setSubmitting(false)
    }
  }

  const ready = mode === 'file' ? !!file : text.trim().length > 0

  return (
    <div className="stack narrow">
      <div className="page-head">
        <div>
          <h1>Analyse a call</h1>
          <p className="muted">Upload a transcript or a recording, or paste the conversation.</p>
        </div>
      </div>

      <Card>
        <div className="tabs" role="tablist">
          <button role="tab" id="tab-file" aria-controls="panel-upload" aria-selected={mode === 'file'} className={mode === 'file' ? 'active' : ''} onClick={() => setMode('file')}>
            <FileUp size={15} aria-hidden /> Upload a file
          </button>
          <button role="tab" id="tab-paste" aria-controls="panel-upload" aria-selected={mode === 'paste'} className={mode === 'paste' ? 'active' : ''} onClick={() => setMode('paste')}>
            <ClipboardPaste size={15} aria-hidden /> Paste a transcript
          </button>
        </div>

        <div role="tabpanel" id="panel-upload" aria-labelledby={mode === 'file' ? 'tab-file' : 'tab-paste'}>
        {mode === 'file' ? (
          <div
            className={`dropzone ${dragging ? 'dragging' : ''} ${file ? 'has-file' : ''}`}
            onDragOver={(e) => {
              e.preventDefault()
              setDragging(true)
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={onDrop}
            onClick={() => inputRef.current?.click()}
            role="button"
            tabIndex={0}
            onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && inputRef.current?.click()}
          >
            <UploadCloud size={32} aria-hidden />
            {file ? (
              <>
                <strong>{file.name}</strong>
                <span className="muted">{(file.size / 1024).toFixed(1)} KB · click to choose another</span>
              </>
            ) : (
              <>
                <strong>Drop a file here or click to browse</strong>
                <span className="muted">
                  Transcripts: .txt, .vtt, .srt{audioOk ? ' · Audio: .wav, .mp3, .m4a, .ogg, .webm, .flac' : ''}
                  {cfg && ` · up to ${cfg.max_upload_mb} MB`}
                </span>
              </>
            )}
            <input
              ref={inputRef}
              type="file"
              accept={accept}
              hidden
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
            />
          </div>
        ) : (
          <div className="stack-sm">
            <textarea
              value={text}
              onChange={(e) => setText(e.target.value)}
              rows={12}
              placeholder={EXAMPLE}
              aria-label="Transcript"
            />
            <button className="link" type="button" onClick={() => setText(EXAMPLE)}>
              Use the example
            </button>
          </div>
        )}
        </div>

        <label className="field">
          <span>Title (optional)</span>
          <input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="e.g. Refund request, order #5512" maxLength={200} />
        </label>

        {error && <ErrorBox error={error} />}
        <div className="row end">
          <button className="btn btn-primary" disabled={!ready || submitting} onClick={submit}>
            {submitting ? 'Uploading…' : 'Analyse call'}
          </button>
        </div>
      </Card>

      <Card title="Transcript format">
        <p>
          One turn per line. Timestamps and speaker names are optional but give better results. Speakers named{' '}
          <code>Agent</code>/<code>Customer</code> (or Rep, Caller, …) are recognised; with two other names, whoever speaks
          first is treated as the agent.
        </p>
        <pre className="code">{`[00:00] Agent: Thanks for calling, this is Priya.
[00:05] Customer: Hi, my internet has been down since Monday.`}</pre>
        <p className="muted">SubRip (.srt) and WebVTT (.vtt) captions work too, including VTT voice tags.</p>
      </Card>

      {cfg && !audioOk && (
        <div className="notice">
          <Info size={16} aria-hidden />
          <span>
            Audio transcription is off on this server. Install <code>faster-whisper</code> or set{' '}
            <code>OPENAI_API_KEY</code> on the backend to analyse recordings.
          </span>
        </div>
      )}
      {cfg && audioOk && (
        <div className="notice">
          <Info size={16} aria-hidden />
          <span>
            Recordings are transcribed with {cfg.transcriber_detail}. Speech-to-text doesn’t separate speakers, so
            speaker-based QA checks are skipped for audio.
          </span>
        </div>
      )}
    </div>
  )
}
