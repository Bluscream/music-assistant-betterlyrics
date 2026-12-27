"""Shared fixtures: the provider on a mocked Music Assistant with a working in-memory cache and HTTP session."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Self
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiohttp import ClientResponseError
from music_assistant.helpers.throttle_retry import ThrottlerManager
from music_assistant_models.media_items import Artist, MediaItemMetadata, ProviderMapping, Track
from music_assistant_models.unique_list import UniqueList

from better_lyrics import SUPPORTED_FEATURES
from better_lyrics.provider import BetterLyricsProvider

if TYPE_CHECKING:
    from collections.abc import Mapping

HTTP_ERROR = 400


def track(  # noqa: PLR0913  test builder: every field is an optional override
    video_id: str | None = "vid",
    domain: str = "ytmusic_free",
    *,
    name: str = "Song",
    version: str = "",
    duration: int = 200,
    lyrics: str | None = None,
    lrc: str | None = None,
) -> Track:
    """Build a track, by default one that comes from YouTube Music."""
    mapping = ProviderMapping(item_id=video_id or "file.mp3", provider_domain=domain, provider_instance=domain)
    return Track(
        item_id="1",
        provider="library",
        name=name,
        version=version,
        duration=duration,
        artists=UniqueList([Artist(item_id="a", provider="library", name="Artist", provider_mappings=set())]),
        provider_mappings={mapping},
        metadata=MediaItemMetadata(lyrics=lyrics, lrc_lyrics=lrc),
    )


@dataclass
class Reply:
    """One HTTP response, usable as an async context manager."""

    status: int = 200
    body: object = None
    headers: dict[str, str] = field(default_factory=dict)

    async def __aenter__(self) -> Self:
        """Return the response."""
        return self

    async def __aexit__(self, *_exc: object) -> None:
        """Close the response."""

    async def json(self) -> object:
        """Return the body."""
        return self.body

    def raise_for_status(self) -> None:
        """Raise like aiohttp for an error status."""
        if self.status >= HTTP_ERROR:
            raise ClientResponseError(MagicMock(), (), status=self.status, message="error")


class FakeConfig:
    """Provider config stand-in reading from a dict."""

    def __init__(self, values: Mapping[str, object]) -> None:
        """Store the values."""
        self.values = values
        self.instance_id = "better_lyrics"
        self.name = "BetterLyrics"

    def get_value(self, key: str, default: object = None) -> object:
        """Return a value or the default."""
        return self.values.get(key, default)


@pytest.fixture
def config_values() -> dict[str, object]:
    """Config values of the provider; tests mutate it."""
    return {}


@pytest.fixture
def http_get() -> MagicMock:
    """The session's ``get``; set its return value or side effect to a Reply."""
    return MagicMock(return_value=Reply(404))


@pytest.fixture
async def provider(config_values: dict[str, object], http_get: MagicMock) -> BetterLyricsProvider:
    """The provider under test."""
    mass = MagicMock()
    stored: dict[str, object] = {}

    async def read(key: str, **_kwargs: object) -> tuple[object, bool, bool]:
        return stored.get(key), key in stored, key in stored

    async def write(key: str, data: object, **_kwargs: object) -> None:
        stored[key] = data

    mass.cache.get_with_freshness = AsyncMock(side_effect=read)
    mass.cache.set = AsyncMock(side_effect=write)
    mass.create_task.side_effect = lambda coro, **_kwargs: asyncio.ensure_future(coro)
    mass.http_session.get = http_get
    manifest = MagicMock(domain="better_lyrics")
    instance = BetterLyricsProvider(mass, manifest, FakeConfig(config_values), SUPPORTED_FEATURES)  # type: ignore[arg-type]  # FakeConfig duck-types ProviderConfig
    await instance.handle_async_init()
    instance.throttler = ThrottlerManager(rate_limit=1000, retry_attempts=1)
    return instance
