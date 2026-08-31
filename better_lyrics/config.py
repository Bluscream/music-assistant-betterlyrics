"""Configuration keys and schema for BetterLyrics."""

from __future__ import annotations

from typing import TYPE_CHECKING

from music_assistant_models.config_entries import ConfigEntry
from music_assistant_models.enums import ConfigEntryType

if TYPE_CHECKING:
    from music_assistant.mass import MusicAssistant
    from music_assistant_models.config_entries import ConfigValueType

CONF_API_URL = "api_url"
CONF_API_KEY = "api_key"
CONF_AUTH_TOKEN = "auth_token"
CONF_DURATION_TOLERANCE = "duration_tolerance"
CONF_EXCLUDE_INSTRUMENTAL = "exclude_instrumental"
CONF_WORD_LEVEL_SYNC = "word_level_sync"
CONF_CLEAN_SUBTITLES = "clean_subtitles"


async def get_config_entries(
    mass: MusicAssistant,
    instance_id: str | None = None,
    action: str | None = None,
    values: dict[str, ConfigValueType] | None = None,
) -> tuple[ConfigEntry, ...]:
    """Return Config entries to setup this provider."""
    return (
        ConfigEntry(
            key=CONF_API_URL,
            type=ConfigEntryType.STRING,
            label="BetterLyrics API URL",
            description="Base URL for the BetterLyrics API endpoint.",
            default_value="https://lyrics-api.boidu.dev/getLyrics",
            required=True,
        ),
        ConfigEntry(
            key=CONF_API_KEY,
            type=ConfigEntryType.SECURE_STRING,
            label="API Key (X-API-Key)",
            description="Optional API Key for the BetterLyrics API, passed via X-API-Key header.",
            default_value="",
            required=False,
        ),
        ConfigEntry(
            key=CONF_AUTH_TOKEN,
            type=ConfigEntryType.SECURE_STRING,
            label="Authorization Token (Authorization)",
            description="Optional token (JWT/Bearer) for the BetterLyrics API, passed via Authorization header.",
            default_value="",
            required=False,
        ),
        ConfigEntry(
            key=CONF_DURATION_TOLERANCE,
            type=ConfigEntryType.INTEGER,
            label="Duration Tolerance (seconds)",
            description="Maximum difference in seconds allowed between track duration and lyrics duration. Set to 0 to disable check.",
            default_value=10,
            required=True,
        ),
        ConfigEntry(
            key=CONF_EXCLUDE_INSTRUMENTAL,
            type=ConfigEntryType.BOOLEAN,
            label="Exclude Instrumental Tracks",
            description="If true, do not look up lyrics for tracks labeled as instrumental.",
            default_value=True,
            required=True,
        ),
        ConfigEntry(
            key=CONF_WORD_LEVEL_SYNC,
            type=ConfigEntryType.BOOLEAN,
            label="Enable Word-Level Sync",
            description="If true, attempt to parse word-level timestamps (e.g. <00:10.15>) from TTML spans. Otherwise, line-synced only.",
            default_value=False,
            required=True,
        ),
        ConfigEntry(
            key=CONF_CLEAN_SUBTITLES,
            type=ConfigEntryType.BOOLEAN,
            label="Clean Subtitle Annotations",
            description="Strip tags like [Chorus], (Guitar Solo), etc. from the lyrics.",
            default_value=False,
            required=True,
        ),
    )
