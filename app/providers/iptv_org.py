import asyncio
from collections import defaultdict
from typing import Any, Dict, Iterable, List, Optional

import httpx
from loguru import logger

from app.providers.base import PlaylistProvider


class IptvOrgProvider(PlaylistProvider):
    """Loads IPTV-org's structured API and applies the configured audience filter."""

    API_ROOT = "https://iptv-org.github.io/api"

    def __init__(
        self,
        country_codes: Iterable[str] = ("PH",),
        international_languages: Iterable[str] = ("eng",),
    ):
        self.country_codes = {code.upper() for code in country_codes}
        self.international_languages = {
            language.lower() for language in international_languages
        }

    async def fetch_channels(self) -> List[Dict[str, Any]]:
        logger.info(
            "IPTV-org: downloading structured channel, feed, stream, and logo data..."
        )
        urls = {
            "channels": f"{self.API_ROOT}/channels.json",
            "feeds": f"{self.API_ROOT}/feeds.json",
            "streams": f"{self.API_ROOT}/streams.json",
            "logos": f"{self.API_ROOT}/logos.json",
            "countries": f"{self.API_ROOT}/countries.json",
            "languages": f"{self.API_ROOT}/languages.json",
        }

        async with httpx.AsyncClient(timeout=60.0, follow_redirects=True) as client:
            responses = await asyncio.gather(
                *(client.get(url) for url in urls.values()), return_exceptions=True
            )

        payloads: Dict[str, List[Dict[str, Any]]] = {}
        for name, response in zip(urls, responses):
            if isinstance(response, Exception):
                if name in {"channels", "feeds", "streams"}:
                    logger.error(f"IPTV-org: failed to download {name}.json: {response}")
                    return []
                logger.warning(f"IPTV-org: optional {name}.json unavailable: {response}")
                payloads[name] = []
                continue
            if response.status_code != 200:
                if name in {"channels", "feeds", "streams"}:
                    logger.error(
                        f"IPTV-org: {name}.json returned HTTP {response.status_code}"
                    )
                    return []
                logger.warning(
                    f"IPTV-org: optional {name}.json returned HTTP {response.status_code}"
                )
                payloads[name] = []
                continue
            try:
                payloads[name] = response.json()
            except ValueError as exc:
                if name in {"channels", "feeds", "streams"}:
                    logger.error(f"IPTV-org: invalid {name}.json: {exc}")
                    return []
                payloads[name] = []

        channels = self._normalize_payloads(**payloads)
        stream_count = sum(len(channel["streams"]) for channel in channels)
        logger.info(
            f"IPTV-org: selected {len(channels)} channels and {stream_count} streams "
            f"for countries={sorted(self.country_codes)} plus "
            f"international languages={sorted(self.international_languages)}"
        )
        return channels

    def _normalize_payloads(
        self,
        channels: List[Dict[str, Any]],
        feeds: List[Dict[str, Any]],
        streams: List[Dict[str, Any]],
        logos: Optional[List[Dict[str, Any]]] = None,
        countries: Optional[List[Dict[str, Any]]] = None,
        languages: Optional[List[Dict[str, Any]]] = None,
    ) -> List[Dict[str, Any]]:
        """Hash-joins IPTV-org payloads and retains every qualifying stream."""
        channel_by_id = {item["id"]: item for item in channels if item.get("id")}
        country_names = {
            item["code"].upper(): item["name"]
            for item in countries or []
            if item.get("code") and item.get("name")
        }
        language_names = {
            item["code"].lower(): item["name"]
            for item in languages or []
            if item.get("code") and item.get("name")
        }

        feeds_by_key: Dict[tuple[str, str], Dict[str, Any]] = {}
        feeds_by_channel: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for feed in feeds:
            channel_id = feed.get("channel")
            feed_id = feed.get("id")
            if not channel_id or feed_id is None:
                continue
            feeds_by_key[(channel_id, feed_id)] = feed
            feeds_by_channel[channel_id].append(feed)

        logo_by_channel: Dict[str, str] = {}
        for logo in logos or []:
            channel_id = logo.get("channel")
            url = logo.get("url")
            if channel_id and url and channel_id not in logo_by_channel:
                logo_by_channel[channel_id] = url
            if channel_id and url and logo.get("in_use"):
                logo_by_channel[channel_id] = url

        selected: Dict[str, Dict[str, Any]] = {}
        selected_language_codes: Dict[str, set[str]] = defaultdict(set)

        for stream in streams:
            channel_id = stream.get("channel")
            url = stream.get("url")
            channel = channel_by_id.get(channel_id)
            if not channel or not url:
                continue

            feed = self._resolve_feed(
                channel_id, stream.get("feed"), feeds_by_key, feeds_by_channel
            )
            feed_languages = {
                code.lower() for code in (feed.get("languages") if feed else [])
            }
            is_target_country = (channel.get("country") or "").upper() in self.country_codes
            is_english_international = bool(
                feed_languages & self.international_languages
            )
            if not is_target_country and not is_english_international:
                continue

            if channel_id not in selected:
                country_code = (channel.get("country") or "").upper()
                categories = channel.get("categories") or []
                selected[channel_id] = {
                    "id": f"iptv-org:{channel_id}",
                    "name": channel.get("name") or stream.get("title") or channel_id,
                    "country": country_names.get(country_code, country_code or "International"),
                    "language": "Unknown",
                    "category": (categories[0] if categories else "general").lower(),
                    "logo": logo_by_channel.get(channel_id),
                    "website": channel.get("website"),
                    "resolution": None,
                    "streams": [],
                }

            selected_language_codes[channel_id].update(feed_languages)
            selected[channel_id]["streams"].append(
                {
                    "url": url,
                    "quality": stream.get("quality") or (feed.get("format") if feed else None),
                    "user_agent": stream.get("user_agent"),
                    "referrer": stream.get("referrer"),
                }
            )

        for channel_id, channel in selected.items():
            codes = sorted(selected_language_codes[channel_id])
            channel["language"] = ", ".join(
                language_names.get(code, code) for code in codes
            ) or "Unknown"
            channel["resolution"] = self._best_quality(channel["streams"])

        return sorted(selected.values(), key=lambda item: item["name"].casefold())

    @staticmethod
    def _resolve_feed(
        channel_id: str,
        feed_id: Optional[str],
        feeds_by_key: Dict[tuple[str, str], Dict[str, Any]],
        feeds_by_channel: Dict[str, List[Dict[str, Any]]],
    ) -> Optional[Dict[str, Any]]:
        if feed_id is not None:
            return feeds_by_key.get((channel_id, feed_id))
        channel_feeds = feeds_by_channel.get(channel_id, [])
        return next(
            (feed for feed in channel_feeds if feed.get("is_main")),
            channel_feeds[0] if len(channel_feeds) == 1 else None,
        )

    @staticmethod
    def _best_quality(streams: List[Dict[str, Any]]) -> str:
        def score(value: Optional[str]) -> int:
            text = (value or "").lower()
            for marker, points in (("2160", 40), ("4k", 40), ("1080", 30), ("720", 20), ("576", 10), ("480", 10)):
                if marker in text:
                    return points
            return 1 if text else 0

        return max(
            (stream.get("quality") for stream in streams),
            key=score,
            default="SD",
        ) or "SD"
