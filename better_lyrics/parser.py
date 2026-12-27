"""Convert TTML lyrics to LRC."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING
from xml.etree.ElementTree import ParseError

from defusedxml import DefusedXmlException
from defusedxml.ElementTree import fromstring
from music_assistant.helpers.lyrics import convert_to_lrc_lyrics

if TYPE_CHECKING:
    from xml.etree.ElementTree import Element

_CLOCK_TIME = re.compile(r"^(?:(?:(\d+):)?(\d+):)?(\d+(?:\.\d+)?)$")
_OFFSET_TIME = re.compile(r"^(\d+(?:\.\d+)?)(h|m|s|ms)$")
_UNIT_MS = {"h": 3_600_000, "m": 60_000, "s": 1000, "ms": 1}
_ANNOTATION = re.compile(r"\[[^\]]*\]|\([^)]*\)")
# Spans with these roles repeat the line in another language or script.
_EXTRA_ROLES = {"x-translation", "x-roman"}


def parse_time_ms(value: str | None) -> int | None:
    """Parse a TTML time such as '1:02.5', '0:01:02.5', '62.5' or '62.5s' to milliseconds."""
    text = (value or "").strip()
    if match := _CLOCK_TIME.match(text):
        hours, minutes, seconds = int(match[1] or 0), int(match[2] or 0), float(match[3])
        return round((hours * 3600 + minutes * 60 + seconds) * 1000)
    if match := _OFFSET_TIME.match(text):
        return round(float(match[1]) * _UNIT_MS[match[2]])
    return None


def parse_ttml(ttml: str, *, clean_subtitles: bool = False) -> tuple[str | None, int | None]:
    """Return the lyrics as LRC, and the length in ms of the recording they were made for."""
    try:
        root = fromstring(ttml)
    except ParseError, DefusedXmlException, ValueError:
        return None, None
    lines: list[tuple[str, int]] = []
    duration = None
    for element in root.iter():
        tag = _local(element.tag)
        if tag == "body":
            duration = parse_time_ms(element.get("dur"))
        elif tag == "p":
            begin = parse_time_ms(element.get("begin"))
            text = _text(element)
            if clean_subtitles:
                text = _ANNOTATION.sub(" ", text)
            text = " ".join(text.split())
            if begin is not None and text:
                lines.append((text, begin))
    return convert_to_lrc_lyrics(sorted(lines, key=lambda line: line[1])) or None, duration


def _text(element: Element) -> str:
    """Return an element's text with its own spacing: a word can be split into several timed spans."""
    parts = [element.text or ""]
    for child in element:
        role = next((value for name, value in child.attrib.items() if _local(name) == "role"), "")
        if role not in _EXTRA_ROLES:
            parts.append(" " if _local(child.tag) == "br" else _text(child))
        parts.append(child.tail or "")
    return "".join(parts)


def _local(name: object) -> str:
    """Return a tag or attribute name without its XML namespace."""
    return str(name).rsplit("}", 1)[-1]
