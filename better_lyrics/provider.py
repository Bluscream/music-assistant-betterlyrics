"""BetterLyrics Metadata provider implementation."""

from __future__ import annotations

from typing import TYPE_CHECKING

from music_assistant_models.media_items import MediaItemMetadata, Track
from music_assistant.models.metadata_provider import MetadataProvider

from .config import (
    CONF_API_KEY,
    CONF_API_URL,
    CONF_AUTH_TOKEN,
    CONF_CLEAN_SUBTITLES,
    CONF_EXCLUDE_INSTRUMENTAL,
    CONF_WORD_LEVEL_SYNC,
)
from .parser import parse_ttml_to_lrc

if TYPE_CHECKING:
    pass


class BetterLyricsProvider(MetadataProvider):
    """BetterLyrics provider for Music Assistant."""

    async def handle_async_init(self) -> None:
        """Handle async initialization of the provider."""

    async def get_track_metadata(self, track: Track) -> MediaItemMetadata | None:
        """Retrieve lyrics for a track."""
        if track.metadata and (track.metadata.lyrics or track.metadata.lrc_lyrics):
            self.logger.debug(
                "Lyrics already exist for %s, skipping BetterLyrics lookup.",
                track.name,
            )
            return None

        artist_name = track.artists[0].name if track.artists else None
        if not track.name or not artist_name:
            self.logger.debug("Skipping lookup: missing artist or track name.")
            return None

        # Exclude instrumentals if configured
        exclude_instrumental = self.config.get_value(CONF_EXCLUDE_INSTRUMENTAL, True)
        if exclude_instrumental:
            is_instrumental = False
            if track.metadata and track.metadata.genres:
                is_instrumental = any("instrumental" in g.lower() for g in track.metadata.genres)
            if not is_instrumental and getattr(track, "version", None):
                is_instrumental = "instrumental" in track.version.lower()
            if not is_instrumental and track.name:
                is_instrumental = "instrumental" in track.name.lower()

            if is_instrumental:
                self.logger.debug("Skipping BetterLyrics lookup: track is marked or named as instrumental.")
                return None

        api_url = self.config.get_value(CONF_API_URL, "https://lyrics-api.boidu.dev/getLyrics")
        params = {
            "s": track.name,
            "a": artist_name,
        }
        if track.duration:
            params["d"] = int(track.duration)

        headers = {}
        api_key = self.config.get_value(CONF_API_KEY, "")
        if api_key:
            headers["X-API-Key"] = api_key

        auth_token = self.config.get_value(CONF_AUTH_TOKEN, "")
        if auth_token:
            if not auth_token.startswith("Bearer ") and len(auth_token) > 50:
                headers["Authorization"] = f"Bearer {auth_token}"
            else:
                headers["Authorization"] = auth_token

        self.logger.debug("Searching BetterLyrics for: %s - %s", artist_name, track.name)
        try:
            async with self.mass.http_session.get(api_url, params=params, headers=headers) as resp:
                if resp.status != 200:
                    self.logger.warning("BetterLyrics API returned HTTP %s", resp.status)
                    return None

                result = await resp.json()
                ttml_content = result.get("ttml")
                if not ttml_content:
                    self.logger.debug("No TTML lyrics found in BetterLyrics response.")
                    return None

                word_level_sync = self.config.get_value(CONF_WORD_LEVEL_SYNC, False)
                clean_subtitles = self.config.get_value(CONF_CLEAN_SUBTITLES, False)
                lrc_content = parse_ttml_to_lrc(ttml_content, word_level_sync, clean_subtitles)
                if lrc_content:
                    metadata = MediaItemMetadata()
                    metadata.lrc_lyrics = lrc_content
                    self.logger.info("Successfully fetched BetterLyrics for %s", track.name)
                    return metadata
        except Exception as e:
            self.logger.warning("Error fetching BetterLyrics: %s", e)

        return None
