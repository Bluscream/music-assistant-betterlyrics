"""Configuration schema for BetterLyrics."""

from __future__ import annotations

from music_assistant_models.config_entries import ConfigEntry
from music_assistant_models.enums import ConfigEntryType

CONF_API_URL = "api_url"
CONF_API_KEY = "api_key"
CONF_AUTH_TOKEN = "auth_token"  # noqa: S105  the name of an option, not a secret
CONF_DURATION_TOLERANCE = "duration_tolerance"
CONF_EXCLUDE_INSTRUMENTAL = "exclude_instrumental"
CONF_CLEAN_SUBTITLES = "clean_subtitles"

DEFAULT_API_URL = "https://lyrics-api.boidu.dev/getLyrics"
DEFAULT_DURATION_TOLERANCE = 3

CONFIG_ENTRIES = (
    ConfigEntry(
        key=CONF_API_URL,
        type=ConfigEntryType.STRING,
        label="BetterLyrics API URL",
        description="Address of the getLyrics endpoint.",
        default_value=DEFAULT_API_URL,
        required=False,
    ),
    ConfigEntry(
        key=CONF_API_KEY,
        type=ConfigEntryType.SECURE_STRING,
        label="API key",
        description="Sent as X-API-Key. Without a key the API only returns lyrics that somebody has requested before.",
        default_value="",
        required=False,
    ),
    ConfigEntry(
        key=CONF_AUTH_TOKEN,
        type=ConfigEntryType.SECURE_STRING,
        label="Authorization token",
        description="Optional token, sent in the Authorization header.",
        default_value="",
        required=False,
    ),
    ConfigEntry(
        key=CONF_DURATION_TOLERANCE,
        type=ConfigEntryType.INTEGER,
        label="Duration tolerance (seconds)",
        description="Reject lyrics made for a recording whose length differs by more than this. 0 disables the check.",
        default_value=DEFAULT_DURATION_TOLERANCE,
        required=False,
    ),
    ConfigEntry(
        key=CONF_EXCLUDE_INSTRUMENTAL,
        type=ConfigEntryType.BOOLEAN,
        label="Exclude instrumental tracks",
        description="Do not look up lyrics for tracks labeled as instrumental.",
        default_value=True,
        required=False,
    ),
    ConfigEntry(
        key=CONF_CLEAN_SUBTITLES,
        type=ConfigEntryType.BOOLEAN,
        label="Remove annotations",
        description="Strip tags like [Chorus] and (Guitar Solo), and everything else in brackets.",
        default_value=False,
        required=False,
    ),
)
