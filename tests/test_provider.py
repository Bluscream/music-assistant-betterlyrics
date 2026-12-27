"""Tests for the BetterLyrics provider."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import MagicMock

import pytest
from music_assistant.controllers.config.providers import ProviderConfigMixin
from music_assistant_models.errors import MusicAssistantError

from better_lyrics.config import CONFIG_ENTRIES
from tests.conftest import Reply, track
from tests.test_parser import ttml

if TYPE_CHECKING:
    from better_lyrics.provider import BetterLyricsProvider

FOUND = Reply(body={"ttml": ttml('<p begin="1">One</p>', 'dur="3:20"')})
LRC = "[00:01.00]One"


async def test_music_assistant_applies_saved_options(provider: BetterLyricsProvider) -> None:
    """2.11 asks the provider object for its options; those of a module function were dropped silently."""

    class ConfigController(ProviderConfigMixin):
        def get(self, _key: str, _default: object = None) -> object:
            return {
                "type": "metadata",
                "domain": "better_lyrics",
                "instance_id": "better_lyrics",
                "values": {"duration_tolerance": 7},
            }

    await ConfigController().rehydrate_provider_config(provider)
    assert provider.config.get_value("duration_tolerance") == 7
    assert {entry.key for entry in CONFIG_ENTRIES} <= provider.config.values.keys()


async def test_synced_lyrics_despite_plain_ones(provider: BetterLyricsProvider, http_get: MagicMock) -> None:
    http_get.return_value = FOUND
    result = await provider.get_track_metadata(track(lyrics="plain from elsewhere"))
    assert result is not None
    assert result.lrc_lyrics == LRC
    assert http_get.call_args.kwargs["params"] == {"s": "Song", "a": "Artist", "d": 200}
    assert await provider.get_track_metadata(track(lrc=LRC)) is None


async def test_lyrics_of_another_recording_are_rejected(
    provider: BetterLyricsProvider, http_get: MagicMock, config_values: dict[str, object]
) -> None:
    http_get.return_value = FOUND
    assert await provider.get_track_metadata(track(duration=203)) is not None
    assert await provider.get_track_metadata(track(duration=204)) is None
    config_values["duration_tolerance"] = 0
    assert await provider.get_track_metadata(track(duration=204)) is not None


async def test_instrumental(
    provider: BetterLyricsProvider, http_get: MagicMock, config_values: dict[str, object]
) -> None:
    assert await provider.get_track_metadata(track(version="Instrumental")) is None
    http_get.assert_not_called()
    config_values["exclude_instrumental"] = False
    await provider.get_track_metadata(track(version="Instrumental"))
    http_get.assert_called_once()


async def test_misses_are_remembered_but_failures_are_not(provider: BetterLyricsProvider, http_get: MagicMock) -> None:
    http_get.side_effect = [Reply(503), Reply(429, headers={"Retry-After": "0"}), TimeoutError(), Reply(404)]
    for _ in range(3):
        provider.throttler._cooldown_until = 0
        with pytest.raises(MusicAssistantError):
            await provider.get_track_metadata(track())
    for _ in range(2):
        assert await provider.get_track_metadata(track()) is None
    assert http_get.call_count == 4


async def test_without_a_key_unknown_songs_are_no_error(provider: BetterLyricsProvider, http_get: MagicMock) -> None:
    http_get.return_value = Reply(401)
    provider.unload_with_error = MagicMock()  # type: ignore[method-assign]  # would unload from the mocked server
    for _ in range(2):
        assert await provider.get_track_metadata(track()) is None
    assert http_get.call_count == 2, "not remembered, because somebody may request the song later"
    provider.unload_with_error.assert_not_called()


async def test_a_refused_key_stops_the_provider(
    provider: BetterLyricsProvider, http_get: MagicMock, config_values: dict[str, object]
) -> None:
    token = "x" * 60
    config_values.update(api_key="key", auth_token=token)
    http_get.return_value = Reply(401)
    provider.unload_with_error = MagicMock()  # type: ignore[method-assign]  # would unload from the mocked server
    with pytest.raises(MusicAssistantError):
        await provider.get_track_metadata(track())
    provider.unload_with_error.assert_called_once()
    headers = http_get.call_args.kwargs["headers"]
    assert headers["X-API-Key"] == "key"
    assert headers["Authorization"] == f"Bearer {token}"
