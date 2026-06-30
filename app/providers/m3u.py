import os
import httpx
import hashlib
import re
from loguru import logger
from typing import List, Dict, Any
from app.providers.base import PlaylistProvider
from app.utils.m3u_parser import parse_m3u

def slugify(text: str) -> str:
    """Helper to convert strings like channel names to database-friendly IDs."""
    text = text.lower().strip()
    text = re.sub(r'[^\w\s-]', '', text)
    return re.sub(r'[-\s]+', '_', text)

class LocalM3uProvider(PlaylistProvider):
    def __init__(self, file_path: str):
        self.file_path = file_path

    async def fetch_channels(self) -> List[Dict[str, Any]]:
        if not self.file_path:
            return []
            
        if not os.path.exists(self.file_path):
            logger.warning(f"Local M3U: File not found at {self.file_path}")
            return []
            
        logger.info(f"Local M3U: Reading file from {self.file_path}...")
        try:
            with open(self.file_path, "r", encoding="utf-8") as f:
                content = f.read()
        except Exception as e:
            logger.error(f"Local M3U: Failed to read file: {e}")
            return []
            
        streams = parse_m3u(content)
        logger.info(f"Local M3U: Parsed {len(streams)} streams")
        
        return self._normalize_streams(streams, "local")

    def _normalize_streams(self, streams: List[Dict[str, Any]], provider_name: str) -> List[Dict[str, Any]]:
        channels = []
        for s in streams:
            name = s.get("name") or "Unknown Channel"
            raw_id = s.get("tvg_id") or slugify(name)
            ch_id = f"{provider_name}:{raw_id}"
            
            # Map categories
            category = s.get("category") or "general"
            
            channel_item = {
                "id": ch_id,
                "name": name,
                "country": "Local",
                "language": "Local",
                "category": category.lower(),
                "logo": s.get("logo"),
                "website": None,
                "resolution": "SD",
                "streams": [
                    {
                        "url": s["url"],
                        "quality": "SD",
                        "user_agent": s.get("user_agent"),
                        "referrer": s.get("referrer")
                    }
                ]
            }
            channels.append(channel_item)
        return channels


class RemoteM3uProvider(PlaylistProvider):
    def __init__(self, url: str):
        self.url = url
        # Create a unique short hash from the URL to prefix channel IDs
        self.url_hash = hashlib.md5(url.encode("utf-8")).hexdigest()[:6]

    async def fetch_channels(self) -> List[Dict[str, Any]]:
        if not self.url:
            return []
            
        logger.info(f"Remote M3U: Downloading playlist from {self.url}...")
        async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
            try:
                res = await client.get(self.url)
                if res.status_code != 200:
                    logger.error(f"Remote M3U: HTTP {res.status_code} error fetching playlist")
                    return []
                content = res.text
            except Exception as e:
                logger.error(f"Remote M3U: Failed to download playlist: {e}")
                return []
                
        streams = parse_m3u(content)
        logger.info(f"Remote M3U: Parsed {len(streams)} streams from remote source")
        
        return self._normalize_streams(streams, f"remote_{self.url_hash}")

    def _normalize_streams(self, streams: List[Dict[str, Any]], provider_prefix: str) -> List[Dict[str, Any]]:
        channels = []
        for s in streams:
            name = s.get("name") or "Unknown Channel"
            raw_id = s.get("tvg_id") or slugify(name)
            ch_id = f"{provider_prefix}:{raw_id}"
            
            category = s.get("category") or "general"
            
            channel_item = {
                "id": ch_id,
                "name": name,
                "country": "Remote",
                "language": "Remote",
                "category": category.lower(),
                "logo": s.get("logo"),
                "website": None,
                "resolution": "SD",
                "streams": [
                    {
                        "url": s["url"],
                        "quality": "SD",
                        "user_agent": s.get("user_agent"),
                        "referrer": s.get("referrer")
                    }
                ]
            }
            channels.append(channel_item)
        return channels
