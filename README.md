# SentimentFlow

**Support-call QA, automated.** Upload a customer-support call (a transcript or a
recording) and SentimentFlow maps how the customer's sentiment moves through the
call, flags the moments a QA reviewer should jump to (escalation requests, churn
threats, sentiment drops, empathy, resolution) and scores the call against a
transparent 0–100 QA rubric.

It runs locally with **zero external services**: SQLite, local file storage and
five sample calls out of the box. Postgres, S3 and audio transcription are
optional.

![Dashboard](docs/screenshots/dashboard.png)

<details open>
<summary><b>Call analysis</b>: sentiment timeline, key moments, QA scorecard, transcript</summary>

![Call detail](docs/screenshots/call-detail.png)
</details>

| Escalated call (dark mode) | Calls |
| --- | --- |
| ![Escalated call in dark mode](docs/screenshots/call-detail-dark.png) | ![Calls list](docs/screenshots/calls.png) |
| **Upload or paste** | |
| ![Upload](docs/screenshots/upload.png) | |

## Features

- **Sentiment timeline**: every turn is scored from −1 to +1. The chart plots agent
  and customer turns, a rolling customer trend line and markers on flagged moments.
  Click a point or a moment to jump to it in the transcript.
- **Key moments**: escalation requests, churn risk, sharp sentiment drops, long
  silences, holds and transfers, agent empathy, sentiment recovery and confirmed
  resolutions.
- **QA scorecard**: seven criteria, each showing the evidence behind its points
  ("Agent opened with …", "Customer went from −0.44 to +0.43").
- **Summary**: the customer's issue, the sentiment arc, the outcome
  (resolved / escalated / unresolved), flags and topic keywords.
- **Dashboard**: average QA score, resolution rate, flagged calls, a per-call
  score chart and a "needs attention" list.
- **Inputs**: plain-text transcripts, SubRip (`.srt`) and WebVTT (`.vtt`) captions,
  pasted text, or audio (`.wav`, `.mp3`, `.m4a`, …) via faster-whisper or an
  OpenAI-compatible transcription API. Audio calls get an in-page player synced to
  the transcript.

## How it works

```
upload ─► storage (local disk | S3)
        └► background task
             ├─ audio?  speech-to-text (faster-whisper | OpenAI API)
             ├─ parse   turns, speakers (agent / customer), timestamps
             ├─ score   VADER + support-domain lexicon, per turn
             ├─ detect  key moments (phrase patterns + sentiment changes)
             ├─ grade   QA rubric with evidence
             └─ summarise
        ─► SQLite / Postgres ─► FastAPI ─► React dashboard
```

**Sentiment model.** [VADER](https://github.com/cjhutto/vaderSentiment) is a
rule-based model: no download, no GPU, a few milliseconds per turn. Stock VADER
reads support vocabulary such as "overcharged", "cancel" or "outage" as neutral,
so `app/analysis/sentiment.py` adds a small customer-support lexicon on top.

On a hand-labelled set of 120 support-call utterances (40 negative, 40 neutral,
40 positive; [`backend/eval/support_utterances.csv`](backend/eval/support_utterances.csv)):

| Model | Accuracy | Macro-F1 |
| --- | --- | --- |
| VADER (stock) | 70.0% | 0.681 |
| VADER + support lexicon | **81.7%** | **0.817** |

Both the lexicon and this set were written for this project, so the 81.7% is
an in-sample sanity check, not a benchmark: expect lower accuracy on real calls.
Reproduce it with `python -m app.analysis.evaluate`. CI runs it, and the tests fail
if accuracy drops below 80%.

**QA rubric** (`app/analysis/qa.py`):

| Criterion | Points | Passes when |
| --- | --- | --- |
| Professional greeting | 10 | The agent greets in their first two turns |
| Empathy & acknowledgement | 20 | The agent apologises or acknowledges; 15 if the customer was never upset |
| Issue resolved | 25 | A fix or outcome is confirmed in the later part of the call |
| Customer sentiment trajectory | 25 | Scaled by end-of-call sentiment (60%) and improvement (40%) |
| No escalation | 10 | No supervisor request; 5 if a churn threat was later resolved |
| Balanced conversation | 5 | The agent speaks 35–70% of the words |
| Courteous close | 5 | The agent closes politely |

Grades: 85+ Excellent, 70+ Good, 50+ Needs work, otherwise Poor. Criteria that
need speaker labels are marked *n/a* when there are none (e.g. raw audio), and the
score is rescaled over the criteria that remain.

## Run it locally

You need **Python 3.11+** and **Node 22.12+**.

```bash
# 1. Backend: http://127.0.0.1:8000 (API docs at /docs)
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

```bash
# 2. Frontend: http://localhost:5173 (proxies /api to the backend)
cd frontend
npm install
npm run dev
```

On first start the backend creates `backend/data/sentimentflow.db`, runs the
migrations and loads the five sample calls in `backend/samples/`. Use **Reset
samples** on the Calls page to restore them at any time. (A database from the
early prototype of this project isn't compatible: point `DATABASE_URL` at a new
database.)

**One-process mode.** Run `npm run build` in `frontend/` and the backend serves
the built app itself, so only `uvicorn` is needed (open http://127.0.0.1:8000).

### Optional: audio, Postgres, S3

Copy `backend/.env.example` to `backend/.env` and uncomment what you need:

| Want | Do |
| --- | --- |
| Transcribe recordings locally | `pip install faster-whisper`. The Whisper model (`WHISPER_MODEL=base` by default) downloads from Hugging Face on first use and runs on CPU. |
| Transcribe recordings via API | Set `OPENAI_API_KEY` (and `OPENAI_BASE_URL` for any OpenAI-compatible server). |
| Postgres | `pip install psycopg2-binary` and set `DATABASE_URL=postgresql://…` |
| S3 / R2 / MinIO | `pip install boto3` and set `S3_BUCKET` (plus `S3_ENDPOINT_URL` for non-AWS stores) |

`requirements-optional.txt` lists all three extras. If you host the frontend
separately, set `VITE_API_URL` (see `frontend/.env.example`) and add its origin
to `CORS_ORIGINS`.

## Transcript format

One turn per line. Timestamps and speaker names are optional but give better results:

```text
[00:00] Agent: Thank you for calling Northwind Fiber, this is Priya.
[00:05] Customer: Hi. My internet has been down since Monday.
Customer: lines without a timestamp work too; a line with no speaker continues the previous turn.
```

- Speakers called Agent, Rep, Support, … or Customer, Caller, Client, … map
  directly. With two other names (e.g. *Maya* and *Daniel*), whoever speaks
  first is taken to be the agent.
- `.srt` and `.vtt` files work too, including WebVTT voice tags (`<v Maya>`).
- Without timestamps, times are estimated at about 150 words per minute, and
  the silence check is skipped.

## API

| Method | Path | |
| --- | --- | --- |
| `GET` | `/api/calls?q=&status=` | List calls |
| `POST` | `/api/calls` | Upload a file (multipart `file`, optional `title`) → 202, analysed in the background |
| `POST` | `/api/calls/text` | Analyse pasted text: `{"transcript": "...", "title": "..."}` |
| `GET` | `/api/calls/{id}` | Full analysis: segments, moments, QA breakdown, summary |
| `GET` | `/api/calls/{id}/file` | Original upload (audio for the player) |
| `POST` | `/api/calls/{id}/reanalyze` | Re-run the analysis |
| `DELETE` | `/api/calls/{id}` | Delete a call and its file |
| `POST` | `/api/calls/samples` | Restore the sample calls |
| `GET` | `/api/stats` | Dashboard aggregates |
| `GET` | `/api/config` | Storage and transcription status |

Interactive docs: http://127.0.0.1:8000/docs

## Project structure

```
backend/
  app/
    analysis/    transcript parsing, sentiment, moments, QA rubric, summary, evaluation
    api/         FastAPI routes
    services/    storage (local/S3), transcription, background pipeline, sample seeding
    models.py    SQLAlchemy models (calls, segments)
  alembic/       migrations (applied automatically on startup)
  samples/       demo calls (.txt and .vtt)
  eval/          hand-labelled sentiment evaluation set
  tests/
frontend/
  src/pages/       Dashboard, Calls, CallDetail, Upload
  src/components/  SentimentTimeline, QAScorecard, MomentList, Transcript
```

## Tests

```bash
cd backend && pip install -r requirements-dev.txt && ruff check . && pytest
cd frontend && npm run lint && npm test && npm run build
```

GitHub Actions runs both on pushes to `main` and on pull requests.

## Limitations

- Speech-to-text does not separate speakers, so audio calls are analysed without
  agent/customer labels and the speaker-based QA criteria are skipped. Uploading
  a diarized transcript (`.vtt` / `.srt` with speaker names) gives the full
  scorecard.
- Moment detection and the QA rubric are rule-based and English-only. They are
  transparent and fast, but they will miss paraphrases that a trained model or an
  LLM would catch.
- Background analysis runs in the API process, which suits a single instance.
  A larger deployment would move it to a job queue.
