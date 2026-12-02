"""Turn an uploaded transcript into a list of timed, speaker-labelled utterances.

Accepted formats
----------------
* Plain text, one turn per line, optionally with a timestamp and a speaker::

      [00:04] Agent: Thanks for calling Northwind, this is Priya.
      00:09 Customer: Hi, my internet has been down since Monday.
      Customer: (lines without a timestamp are fine too)

  A line with no ``Speaker:`` prefix continues the previous turn.
* SubRip (``.srt``) and WebVTT (``.vtt``) captions, with the speaker either as a
  ``Name:`` prefix or a VTT voice tag (``<v Agent>``).

When the file has no timestamps, times are estimated from word counts (about
150 words per minute) and the call is flagged ``timing_estimated``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace

WORDS_PER_SECOND = 2.5
TURN_GAP_SEC = 0.6

AGENT_NAMES = {
    "agent",
    "rep",
    "representative",
    "support",
    "csr",
    "advisor",
    "adviser",
    "operator",
    "associate",
    "specialist",
    "a",
}
CUSTOMER_NAMES = {"customer", "caller", "client", "user", "member", "guest", "c"}


@dataclass
class Utterance:
    speaker: str  # agent | customer | unknown
    text: str
    start: float | None = None
    end: float | None = None


@dataclass
class ParsedTranscript:
    utterances: list[Utterance]
    timing_estimated: bool


_TS = r"(?:(\d{1,2}):)?(\d{1,2}):(\d{2})(?:[.,](\d{1,3}))?"
# A line timestamp is either bracketed ("[01:23]", "(01:23)") or bare and directly
# followed by a speaker label ("01:23 Agent: ..."), so "2:30 works for me" stays text.
_LINE_TS_BRACKETED = re.compile(rf"^\s*[\[(]\s*{_TS}\s*[\])]\s*[-–—]?\s*")
_LINE_TS_BARE = re.compile(rf"^\s*{_TS}\s*[-–—]?\s*")
_CUE_TS = re.compile(rf"^\s*{_TS}\s*-->\s*{_TS}")
_SPEAKER = re.compile(r"^\s*([A-Za-z][\w .'()-]{0,40}?)\s*:\s+(.*)$")
# "Agent - text" style, only for well-known role names (a dash is common in prose).
_ROLE_DASH = re.compile(
    r"^\s*(agent|rep|representative|customer|caller|client|support)\s+[-–—]\s+(.*)$", re.IGNORECASE
)
_COMMENT = re.compile(r"^\s*#(?:\s|$)")
_VTT_VOICE = re.compile(r"<v(?:\.[\w.]+)?\s+([^>]+)>(.*?)(?=<v[\s.]|$)")


def _valid(h: str | None, m: str, s: str, frac: str | None) -> bool:
    return int(s) < 60 and (h is None or int(m) < 60)


def _seconds(h: str | None, m: str, s: str, frac: str | None) -> float:
    value = int(h or 0) * 3600 + int(m) * 60 + int(s)
    if frac:
        value += int(frac) / (10 ** len(frac))
    return float(value)


def _clean(text: str) -> str:
    text = re.sub(r"<[^>]+>", "", text)  # stray caption markup
    return re.sub(r"\s+", " ", text).strip()


def parse_transcript(text: str) -> ParsedTranscript:
    text = text.replace("\r\n", "\n").replace("\r", "\n").lstrip("﻿")
    if any(_CUE_TS.match(line) for line in text.split("\n")):
        raw = _parse_captions(text)
    else:
        raw = _parse_lines(text)
    raw = [u for u in raw if u.text]
    if not raw:
        raise ValueError("The transcript is empty or could not be parsed.")
    utterances = _merge_consecutive(_assign_roles(raw))
    estimated = all(u.start is None for u in utterances)
    _fill_timing(utterances)
    return ParsedTranscript(utterances=utterances, timing_estimated=estimated)


def _parse_lines(text: str) -> list[tuple[str | None, str, float | None]]:
    out: list[list] = []  # [speaker_name, text, start]
    for line in text.split("\n"):
        if not line.strip() or _COMMENT.match(line):
            continue
        start = None
        m = _LINE_TS_BRACKETED.match(line)
        if m and not _valid(*m.groups()):
            line, m = line[m.end() :], None  # impossible time like [99:99]: drop it, keep the turn
        if m is None:
            m = _LINE_TS_BARE.match(line)
            if m and not (_SPEAKER.match(line[m.end() :]) or _ROLE_DASH.match(line[m.end() :])):
                m = None
        if m and _valid(*m.groups()):
            start = _seconds(*m.groups())
            line = line[m.end() :]
        speaker = None
        sm = _SPEAKER.match(line) or _ROLE_DASH.match(line)
        if sm:
            speaker, line = sm.group(1), sm.group(2)
        line = _clean(line)
        if speaker is None and start is None and out:
            out[-1][1] = f"{out[-1][1]} {line}".strip()
            continue
        out.append([speaker, line, start])
    return [Utterance(speaker=s or "", text=t, start=st) for s, t, st in out]


def _parse_captions(text: str) -> list[Utterance]:
    out: list[Utterance] = []
    for block in re.split(r"\n\s*\n", text):
        lines = [ln for ln in block.split("\n") if ln.strip()]
        cue_idx = next((i for i, ln in enumerate(lines) if _CUE_TS.match(ln)), None)
        if cue_idx is None:
            continue  # WEBVTT header, NOTE blocks, styles...
        g = _CUE_TS.match(lines[cue_idx]).groups()
        start, end = _seconds(*g[:4]), _seconds(*g[4:])
        body = " ".join(lines[cue_idx + 1 :]).strip()
        voices = [(n.strip(), _clean(t)) for n, t in _VTT_VOICE.findall(body)]
        voices = [(n, t) for n, t in voices if t]
        if len(voices) > 1:
            # Several speakers in one cue: split its time span by word count.
            total = sum(len(t.split()) for _, t in voices) or 1
            clock = start
            for name, t in voices:
                span = (end - start) * len(t.split()) / total
                out.append(Utterance(speaker=name, text=t, start=clock, end=clock + span))
                clock += span
            continue
        speaker = ""
        if voices:
            speaker, body = voices[0]
        else:
            sm = _SPEAKER.match(body) or _ROLE_DASH.match(body)
            if sm:
                speaker, body = sm.group(1), sm.group(2)
        out.append(Utterance(speaker=speaker, text=_clean(body), start=start, end=end))
    return out


def _role_for(name: str) -> str | None:
    key = name.strip().lower()
    # "Priya (Agent)" / "Sam (customer)": the role in brackets wins.
    bracket = re.search(r"\(([^)]+)\)", key)
    if bracket:
        return _role_for(bracket.group(1))
    if key in AGENT_NAMES or key.startswith("agent"):
        return "agent"
    if key in CUSTOMER_NAMES or key.startswith("customer"):
        return "customer"
    return None


def _assign_roles(raw: list[Utterance]) -> list[Utterance]:
    """Map speaker names to agent/customer.

    Generic labels (Agent, Rep, Customer, Caller...) map directly. With exactly
    two named speakers, the one who speaks first is taken to be the agent, since
    support calls almost always open with the agent's greeting.
    """
    names = list(dict.fromkeys(u.speaker for u in raw if u.speaker))
    roles = {n: _role_for(n) for n in names}
    unknown = [n for n in names if roles[n] is None]
    known = {r for r in roles.values() if r}
    if len(names) == 2 and len(unknown) == 2:
        roles[unknown[0]], roles[unknown[1]] = "agent", "customer"
    elif len(unknown) == 1 and len(known) == 1:
        roles[unknown[0]] = "customer" if "agent" in known else "agent"
    out, last = [], "unknown"
    for u in raw:
        role = roles.get(u.speaker) if u.speaker else last
        role = role or "unknown"
        out.append(replace(u, speaker=role))
        last = role
    return out


def _merge_consecutive(utts: list[Utterance]) -> list[Utterance]:
    """Join caption cues from the same speaker that run straight into each other."""
    out: list[Utterance] = []
    for u in utts:
        prev = out[-1] if out else None
        if (
            prev
            and prev.speaker == u.speaker
            and prev.end is not None
            and u.start is not None
            and u.start - prev.end < 1.0
            and len(prev.text.split()) < 60
            and not prev.text.endswith(("?", "."))
        ):
            out[-1] = replace(prev, text=f"{prev.text} {u.text}", end=u.end)
        else:
            out.append(u)
    return out


def _speech_seconds(text: str) -> float:
    return max(1.0, len(text.split()) / WORDS_PER_SECOND)


def _fill_timing(utts: list[Utterance]) -> None:
    clock = 0.0
    for i, u in enumerate(utts):
        if u.start is None:
            u.start = clock
        if u.end is None:
            nxt = next((v.start for v in utts[i + 1 :] if v.start is not None), None)
            natural = u.start + _speech_seconds(u.text)
            u.end = min(natural, nxt) if nxt is not None and nxt > u.start else natural
        clock = u.end + TURN_GAP_SEC
