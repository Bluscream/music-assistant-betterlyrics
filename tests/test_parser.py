"""Tests for the TTML conversion."""

from __future__ import annotations

import pytest

from better_lyrics.parser import parse_time_ms, parse_ttml

NAMESPACES = 'xmlns="http://www.w3.org/ns/ttml" xmlns:ttm="http://www.w3.org/ns/ttml#metadata"'


def ttml(body: str, attributes: str = "") -> str:
    """Wrap paragraphs in a TTML document."""
    return f"<tt {NAMESPACES}><body {attributes}><div>{body}</div></body></tt>"


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("1:02.5", 62_500),
        ("0:01:02.5", 62_500),
        ("62.5", 62_500),
        ("62.5s", 62_500),
        ("1500ms", 1500),
        ("soon", None),
        (None, None),
    ],
)
def test_parse_time(value: str | None, expected: int | None) -> None:
    assert parse_time_ms(value) == expected


def test_lines_are_kept_in_order_and_decoded() -> None:
    body = '<p end="3s" begin="2s">Rock &amp; Roll</p><p begin="59.996" end="61">One<br/>two</p><p begin="1" end="2">First</p>'
    assert parse_ttml(ttml(body, 'dur="3:20.5"')) == (
        "[00:01.00]First\n[00:02.00]Rock & Roll\n[00:59.99]One two",
        200_500,
    )


def test_syllables_stay_one_word_and_translations_are_left_out() -> None:
    body = (
        '<p begin="1"><span begin="1">conver</span><span begin="1.2">sation</span> <span begin="2">here</span>'
        '<span ttm:role="x-bg"> (oh)</span><span ttm:role="x-translation">Gespräch</span></p>'
    )
    assert parse_ttml(ttml(body))[0] == "[00:01.00]conversation here (oh)"


def test_annotations() -> None:
    body = '<p begin="1">[Chorus]</p><p begin="2">Stay (stay) here</p>'
    assert parse_ttml(ttml(body), clean_subtitles=True)[0] == "[00:02.00]Stay here"


@pytest.mark.parametrize(
    "document",
    ["", "no xml", ttml(""), ttml("<p>untimed</p>"), '<!DOCTYPE t [<!ENTITY a "b">]><tt>&a;</tt>'],
)
def test_unusable_documents(document: str) -> None:
    assert parse_ttml(document)[0] is None
