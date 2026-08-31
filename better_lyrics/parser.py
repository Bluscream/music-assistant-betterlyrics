"""TTML to LRC parser helper for BetterLyrics."""

from __future__ import annotations

import re


def parse_ttml_time_ms(time_str: str) -> int:
    """Parse TTML timestamp to milliseconds."""
    parts = time_str.split(":")
    if len(parts) == 3:
        hours = float(parts[0])
        minutes = float(parts[1])
        seconds = float(parts[2])
        return int((hours * 3600 + minutes * 60 + seconds) * 1000)
    elif len(parts) == 2:
        minutes = float(parts[0])
        seconds = float(parts[1])
        return int((minutes * 60 + seconds) * 1000)
    else:
        return int(float(time_str) * 1000)


def format_ms_to_lrc(ms: int) -> str:
    """Format milliseconds to LRC timestamp [mm:ss.xx]."""
    minutes = ms // 60000
    seconds = (ms % 60000) / 1000.0
    return f"[{minutes:02d}:{seconds:05.2f}]"


def parse_ttml_to_lrc(ttml_data: str, word_level_sync: bool = False, clean_subtitles: bool = False) -> str | None:
    """Parse TTML string into standard LRC format."""
    lines = []
    p_regex = re.compile(r'<p\s[^>]*begin="([^"]+)"[^>]*end="([^"]+)"[^>]*>([\s\S]*?)</p>')
    span_regex = re.compile(r'<span\s[^>]*begin="([^"]+)"[^>]*end="([^"]+)"[^>]*>(.*?)</span>')

    matches = p_regex.findall(ttml_data)
    if not matches:
        return None

    for begin_str, _, inner_content in matches:
        line_begin_ms = parse_ttml_time_ms(begin_str)
        line_begin_lrc = format_ms_to_lrc(line_begin_ms)

        spans = span_regex.findall(inner_content)
        if word_level_sync and spans:
            word_parts = []
            for s_begin, _, word_text in spans:
                word_text = word_text.strip()
                if word_text:
                    span_begin_ms = parse_ttml_time_ms(s_begin)
                    formatted_span_time = format_ms_to_lrc(span_begin_ms).strip("[]")
                    word_parts.append(f"<{formatted_span_time}>{word_text}")
            line_text = " ".join(word_parts)
        else:
            line_text = re.sub(r'<[^>]*>', '', inner_content).strip()

        if clean_subtitles:
            line_text = re.sub(r'\[[^\]]*\]|\([^\)]*\)', '', line_text).strip()
            line_text = re.sub(r'\s+', ' ', line_text)

        if line_text:
            lines.append(f"{line_begin_lrc} {line_text}")

    return "\n".join(lines) if lines else None
