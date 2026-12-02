export type Speaker = 'agent' | 'customer' | 'unknown'
export type CallStatus = 'queued' | 'processing' | 'analyzed' | 'failed'

export interface CallSummary {
  id: string
  created_at: string
  title: string
  source: 'audio' | 'transcript'
  original_filename: string | null
  is_sample: boolean
  status: CallStatus
  error: string | null
  duration_sec: number | null
  qa_score: number | null
  qa_grade: string | null
  avg_sentiment: number | null
  start_sentiment: number | null
  end_sentiment: number | null
  outcome: 'resolved' | 'escalated' | 'unresolved' | null
  flags: string[]
}

export interface Segment {
  idx: number
  speaker: Speaker
  start: number
  end: number
  text: string
  sentiment: number
  label: 'positive' | 'neutral' | 'negative'
  trend: number | null
}

export interface Moment {
  type: string
  severity: 'critical' | 'warning' | 'positive' | 'info'
  segment: number
  time: number
  speaker: Speaker
  text: string
  detail: string
}

export interface QACriterion {
  key: string
  label: string
  max_points: number
  points: number | null
  applicable: boolean
  evidence: string
}

export interface CallDetail extends CallSummary {
  timing_estimated: boolean
  language: string | null
  summary: string | null
  keywords: string[] | null
  qa_breakdown: QACriterion[] | null
  moments: Moment[] | null
  segments: Segment[]
  has_media: boolean
}

export interface Stats {
  total_calls: number
  analyzed: number
  pending: number
  failed: number
  avg_qa_score: number | null
  avg_sentiment: number | null
  resolution_rate: number | null
  flagged_calls: number
  grade_counts: Record<string, number>
  outcome_counts: Record<string, number>
  moment_counts: Record<string, number>
}

export interface AppConfig {
  storage: 'local' | 's3'
  transcriber: 'faster-whisper' | 'openai' | 'none'
  transcriber_detail: string
  max_upload_mb: number
  audio_extensions: string[]
  transcript_extensions: string[]
}

const BASE = (import.meta.env.VITE_API_URL ?? '').replace(/\/$/, '') + '/api'

export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
  ) {
    super(message)
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response
  try {
    res = await fetch(BASE + path, init)
  } catch {
    throw new ApiError('Could not reach the API. Is the backend running on port 8000?', 0)
  }
  if (!res.ok) {
    let message = `${res.status} ${res.statusText}`
    try {
      const body = await res.json()
      if (typeof body.detail === 'string') message = body.detail
      else if (Array.isArray(body.detail)) message = body.detail.map((d: { msg: string }) => d.msg).join('; ')
    } catch {
      /* not JSON */
    }
    throw new ApiError(message, res.status)
  }
  return (res.status === 204 ? undefined : await res.json()) as T
}

const json = (body: unknown): RequestInit => ({
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(body),
})

export const api = {
  config: () => request<AppConfig>('/config'),
  stats: () => request<Stats>('/stats'),
  calls: (params: { q?: string; status?: string } = {}) => {
    const qs = new URLSearchParams(Object.entries(params).filter(([, v]) => v) as [string, string][])
    return request<{ items: CallSummary[]; total: number }>(`/calls${qs.size ? `?${qs}` : ''}`)
  },
  call: (id: string) => request<CallDetail>(`/calls/${id}`),
  upload: (file: File, title?: string) => {
    const form = new FormData()
    form.append('file', file)
    if (title) form.append('title', title)
    return request<CallSummary>('/calls', { method: 'POST', body: form })
  },
  paste: (transcript: string, title?: string) =>
    request<CallSummary>('/calls/text', json({ transcript, title: title || null })),
  reanalyze: (id: string) => request<CallSummary>(`/calls/${id}/reanalyze`, { method: 'POST' }),
  remove: (id: string) => request<void>(`/calls/${id}`, { method: 'DELETE' }),
  reloadSamples: () => request<{ items: CallSummary[]; total: number }>('/calls/samples', { method: 'POST' }),
  fileUrl: (id: string) => `${BASE}/calls/${id}/file`,
}
