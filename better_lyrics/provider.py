"""BetterLyrics metadata provider."""

from __future__ import annotations

from typing import TYPE_CHECKING, override

from aiohttp import ClientError, ClientTimeout
from music_assistant.constants import MASS_USER_AGENT
from music_assistant.controllers.cache import use_cache
from music_assistant.helpers.throttle_retry import ThrottlerManager, parse_retry_after, throttle_with_retries
from music_assistant.models.metadata_provider import MetadataProvider
from music_assistant_models.errors import LoginFailed, RateLimited, ResourceTemporarilyUnavailable
from music_assistant_models.media_items import MediaItemMetadata

from .config import (
    CONF_API_KEY,
    CONF_API_URL,
    CONF_AUTH_TOKEN,
    CONF_CLEAN_SUBTITLES,
    CONF_DURATION_TOLERANCE,
    CONF_EXCLUDE_INSTRUMENTAL,
    CONFIG_ENTRIES,
    DEFAULT_API_URL,
    DEFAULT_DURATION_TOLERANCE,
)
from .parser import parse_ttml

if TYPE_CHECKING:
    from music_assistant_models.config_entries import ConfigEntry
    from music_assistant_models.media_items import Track

CACHE_SECONDS = 14 * 24 * 3600
REQUEST_TIMEOUT = 10
# Shortly before LRCLIB, which has 50.
PRIORITY = 45
# Raw tokens longer than this are JWTs, which need the Bearer prefix.
MIN_JWT_LENGTH = 50


class KeyRequiredError(Exception):
    """The API has nobody's earlier answer for this song and wants a key to look it up."""


class BetterLyricsProvider(MetadataProvider):
    """Synced lyrics from the BetterLyrics API."""

    throttler: ThrottlerManager
    _hinted_at_key: bool = False

    @property
    @override
    def priority(self) -> int:
        """Lower is asked first."""
        return PRIORITY

    @override
    async def get_config_entries(self) -> tuple[ConfigEntry, ...]:
        """Return the options of this provider."""
        return CONFIG_ENTRIES

    @override
    async def handle_async_init(self) -> None:
        """Handle async initialization of the provider."""
        # The API reports a limit of 15 requests, taken as per minute. A background scan tries
        # once: Music Assistant comes back to the track later.
        self.throttler = ThrottlerManager(rate_limit=15, period=60, retry_attempts=2, low_priority_retry_attempts=1)

    @override
    async def get_track_metadata(self, track: Track) -> MediaItemMetadata | None:
        """Retrieve synced lyrics for a track."""
        # Plain lyrics from another provider must not stop the search for synced ones.
        if track.metadata.lrc_lyrics or not track.name or not track.artists:
            return None
        if self.config.get_value(CONF_EXCLUDE_INSTRUMENTAL, default=True) and is_instrumental(track):
            self.logger.debug("Skipping instrumental track %s", track.name)
            return None

        album = track.album.name if track.album else ""
        duration = round(track.duration or 0)
        try:
            ttml = await self._get_ttml(track.name, track.artists[0].name, album, duration)
        except KeyRequiredError:
            if not self._hinted_at_key:
                self._hinted_at_key = True
                self.logger.warning("BetterLyrics needs an API key for songs that nobody has requested before.")
            return None
        lrc = self._to_lrc(ttml, duration) if ttml else None
        return MediaItemMetadata(lrc_lyrics=lrc) if lrc else None

    def _to_lrc(self, ttml: str, duration: int) -> str | None:
        """Convert the API's answer to LRC, unless it belongs to a recording of another length."""
        clean = bool(self.config.get_value(CONF_CLEAN_SUBTITLES, default=False))
        lrc, lyrics_duration = parse_ttml(ttml, clean_subtitles=clean)
        tolerance = int(str(self.config.get_value(CONF_DURATION_TOLERANCE, default=DEFAULT_DURATION_TOLERANCE) or 0))
        if tolerance and duration and lyrics_duration and abs(lyrics_duration / 1000 - duration) > tolerance:
            self.logger.debug("The lyrics are for a recording of %d instead of %d s", lyrics_duration / 1000, duration)
            return None
        return lrc

    @use_cache(CACHE_SECONDS)
    @throttle_with_retries
    async def _get_ttml(self, title: str, artist: str, album: str, duration: int) -> str | None:
        """Request a song's lyrics; None means the API has none."""
        params: dict[str, str | int] = {"s": title, "a": artist}
        if album:
            params["al"] = album
        if duration:
            params["d"] = duration
        headers = {"User-Agent": MASS_USER_AGENT, **self._credentials()}
        try:
            async with self.mass.http_session.get(
                str(self.config.get_value(CONF_API_URL, default="") or DEFAULT_API_URL),
                params=params,
                headers=headers,
                timeout=ClientTimeout(total=REQUEST_TIMEOUT),
            ) as response:
                if response.status in (204, 404):
                    return None
                if response.status in (401, 403):
                    self._refused()
                if response.status == 429:  # noqa: PLR2004  HTTP Too Many Requests
                    msg = "BetterLyrics rate limit"
                    raise RateLimited(msg, backoff_time=parse_retry_after(response.headers.get("Retry-After")))
                response.raise_for_status()
                return (await response.json()).get("ttml") or None
        except (ClientError, TimeoutError, ValueError) as err:
            msg = f"BetterLyrics request failed: {str(err) or type(err).__name__}"
            raise ResourceTemporarilyUnavailable(msg) from err

    def _refused(self) -> None:
        """Handle a 401 or 403, which is normal without credentials and permanent with them."""
        if not self._credentials():
            raise KeyRequiredError
        msg = "BetterLyrics refuses the configured API key or token."
        self.unload_with_error(LoginFailed(msg))
        raise ResourceTemporarilyUnavailable(msg)

    def _credentials(self) -> dict[str, str]:
        headers = {}
        if api_key := str(self.config.get_value(CONF_API_KEY, default="") or ""):
            headers["X-API-Key"] = api_key
        if token := str(self.config.get_value(CONF_AUTH_TOKEN, default="") or ""):
            is_raw_jwt = len(token) > MIN_JWT_LENGTH and not token.startswith("Bearer ")
            headers["Authorization"] = f"Bearer {token}" if is_raw_jwt else token
        return headers


def is_instrumental(track: Track) -> bool:
    """Return whether the track's name, version or genre calls it instrumental."""
    labels = (track.name, track.version, *(track.metadata.genres or ()))
    return any("instrumental" in label.lower() for label in labels if label)
