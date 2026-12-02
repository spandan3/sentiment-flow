import pytest

from app.analysis.transcript import parse_transcript


def test_plain_text_with_timestamps_and_roles():
    parsed = parse_transcript(
        "[00:00] Agent: Hello, thanks for calling.\n"
        "[00:04] Customer: My internet is down.\n"
        "[01:02:03] Rep: Let me check.\n"
    )
    assert not parsed.timing_estimated
    assert [u.speaker for u in parsed.utterances] == ["agent", "customer", "agent"]
    assert [u.start for u in parsed.utterances] == [0, 4, 3723]
    assert parsed.utterances[0].end == pytest.approx(4 / 2.5)


def test_untimed_transcript_gets_estimated_times():
    parsed = parse_transcript("Agent: Hi there.\nCustomer: Hello, I have a question about my bill.")
    assert parsed.timing_estimated
    a, c = parsed.utterances
    assert a.start == 0 and a.end > a.start
    assert c.start > a.end


def test_unlabelled_lines_continue_previous_turn():
    parsed = parse_transcript("Customer: The bill is wrong.\nIt has a fee I never agreed to.\n")
    assert len(parsed.utterances) == 1
    assert parsed.utterances[0].text == "The bill is wrong. It has a fee I never agreed to."


def test_two_named_speakers_first_is_agent():
    parsed = parse_transcript(
        "Maya: Hello, Ledgerly support.\nDaniel: Hi, I can't log in.\nMaya: Sorry!"
    )
    assert [u.speaker for u in parsed.utterances] == ["agent", "customer", "agent"]


def test_one_named_speaker_plus_generic_role():
    parsed = parse_transcript("Agent: Hello.\nPat Lee: Hi, my order is late.")
    assert [u.speaker for u in parsed.utterances] == ["agent", "customer"]


def test_no_speaker_labels_are_unknown():
    parsed = parse_transcript("hello there\n\n# comment\n")
    assert [u.speaker for u in parsed.utterances] == ["unknown"]


def test_webvtt_voice_tags():
    vtt = (
        "WEBVTT\n\nNOTE some note\n\n"
        "1\n00:00:01.000 --> 00:00:03.500\n<v Agent>Hello there</v>\n\n"
        "00:00:04.000 --> 00:00:06.000\n<v Customer>Hi, my <i>app</i> crashes.\n"
    )
    parsed = parse_transcript(vtt)
    assert [(u.speaker, u.text, u.start, u.end) for u in parsed.utterances] == [
        ("agent", "Hello there", 1.0, 3.5),
        ("customer", "Hi, my app crashes.", 4.0, 6.0),
    ]


def test_srt_with_speaker_prefix_and_cue_merging():
    srt = (
        "1\n00:00:00,000 --> 00:00:02,000\nCustomer: My order\n\n"
        "2\n00:00:02,200 --> 00:00:04,000\nCustomer: never arrived.\n\n"
        "3\n00:00:05,000 --> 00:00:07,000\nAgent: Sorry to hear that.\n"
    )
    parsed = parse_transcript(srt)
    assert [(u.speaker, u.text) for u in parsed.utterances] == [
        ("customer", "My order never arrived."),
        ("agent", "Sorry to hear that."),
    ]
    assert parsed.utterances[0].end == 4.0


def test_windows_newlines_and_bom():
    parsed = parse_transcript("﻿Agent: Hi\r\nCustomer: Hello\r\n")
    assert len(parsed.utterances) == 2


@pytest.mark.parametrize("text", ["", "   \n\n", "# only a comment"])
def test_empty_transcript_raises(text):
    with pytest.raises(ValueError):
        parse_transcript(text)
