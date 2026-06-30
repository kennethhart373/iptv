import asyncio
import httpx
from loguru import logger
from typing import List, Dict, Any
from app.providers.base import PlaylistProvider
from app.utils.m3u_parser import parse_m3u

class IptvOrgProvider(PlaylistProvider):
    def __init__(self):
        self.m3u_url = "https://iptv-org.github.io/iptv/index.m3u"
        self.channels_url = "https://iptv-org.github.io/api/channels.json"
        self.feeds_url = "https://iptv-org.github.io/api/feeds.json"
        self.countries_url = "https://iptv-org.github.io/api/countries.json"
        self.languages_url = "https://iptv-org.github.io/api/languages.json"

    async def fetch_channels(self) -> List[Dict[str, Any]]:
        logger.info("IPTV-org: Downloading playlist and metadata...")
        async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
            try:
                # Concurrent download of index.m3u and database JSON files
                m3u_task = client.get(self.m3u_url)
                ch_task = client.get(self.channels_url)
                feeds_task = client.get(self.feeds_url)
                countries_task = client.get(self.countries_url)
                languages_task = client.get(self.languages_url)
                
                m3u_res, ch_res, feeds_res, countries_res, languages_res = await asyncio.gather(
                    m3u_task, ch_task, feeds_task, countries_task, languages_task,
                    return_exceptions=True
                )
                
                # index.m3u and channels.json are critical files
                if isinstance(m3u_res, Exception) or m3u_res.status_code != 200:
                    raise Exception(f"Failed to fetch index.m3u: {m3u_res}")
                if isinstance(ch_res, Exception) or ch_res.status_code != 200:
                    raise Exception(f"Failed to fetch channels.json: {ch_res}")
                
                m3u_content = m3u_res.text
                channels_data = ch_res.json()
                
                # Feeds, countries, and languages are optional metadata (fallbacks provided)
                feeds_data = feeds_res.json() if not isinstance(feeds_res, Exception) and feeds_res.status_code == 200 else []
                countries_list = countries_res.json() if not isinstance(countries_res, Exception) and countries_res.status_code == 200 else []
                languages_list = languages_res.json() if not isinstance(languages_res, Exception) and languages_res.status_code == 200 else []
                
            except Exception as e:
                logger.error(f"IPTV-org: Data download failed: {e}")
                return []
        
        # Build mapping directories
        countries_map = {c["code"].upper(): c["name"] for c in countries_list if "code" in c and "name" in c}
        languages_map = {l["code"].lower(): l["name"] for l in languages_list if "code" in l and "name" in l}
        
        channels_map = {c["id"]: c for c in channels_data if "id" in c}
        
        feeds_map = {}
        for f in feeds_data:
            ch_id = f.get("channel")
            if not ch_id:
                continue
            existing = feeds_map.get(ch_id)
            if not existing:
                feeds_map[ch_id] = {
                    "languages": f.get("languages") or [],
                    "format": f.get("format")
                }
            else:
                for lang in (f.get("languages") or []):
                    if lang not in existing["languages"]:
                        existing["languages"].append(lang)
                if f.get("is_main") or (not existing["format"] and f.get("format")):
                    existing["format"] = f.get("format")
        
        logger.info("IPTV-org: Parsing index.m3u...")
        m3u_streams = parse_m3u(m3u_content)
        logger.info(f"IPTV-org: Parsed {len(m3u_streams)} streams from index.m3u")
        
        # Group streams by channel ID (stripping the stream-specific @ suffix)
        channels_to_streams = {}
        # Keep track of parsed channel info (names/logos) from M3U
        m3u_channel_info = {}
        
        for s in m3u_streams:
            tvg_id = s.get("tvg_id")
            if not tvg_id:
                continue
            base_id = tvg_id.split("@")[0]
            
            stream_item = {
                "url": s["url"],
                "quality": s.get("quality") or (feeds_map.get(base_id, {}).get("format") if base_id in feeds_map else None),
                "user_agent": s.get("user_agent"),
                "referrer": s.get("referrer")
            }
            if base_id not in channels_to_streams:
                channels_to_streams[base_id] = []
                m3u_channel_info[base_id] = {
                    "name": s.get("name"),
                    "logo": s.get("logo"),
                    "category": s.get("category")
                }
            channels_to_streams[base_id].append(stream_item)
            
        logger.info(f"IPTV-org: Grouped streams into {len(channels_to_streams)} channels")
        
        # Create normalized output list
        normalized_channels = []
        for base_id, streams in channels_to_streams.items():
            ch_info = channels_map.get(base_id, {})
            m3u_info = m3u_channel_info.get(base_id, {})
            
            # Determine name: channels.json first, fallback to M3U name, fallback to base_id
            name = ch_info.get("name") or m3u_info.get("name") or base_id
            
            # Determine category: channels.json first, fallback to M3U group-title, fallback to general
            categories = ch_info.get("categories") or []
            category = categories[0] if categories else (m3u_info.get("category") or "general")
            
            # Determine logo: M3U logo first (often contains fresh cdn logo URLs), fallback to None
            logo_url = m3u_info.get("logo")
            
            # Map country code to full name
            country_code = ch_info.get("country")
            country_name = countries_map.get(country_code.upper()) if country_code else None
            country = country_name or country_code or "International"
            
            # Map language codes to comma-separated full names
            feed_info = feeds_map.get(base_id, {})
            lang_codes = feed_info.get("languages") or []
            lang_names = [languages_map.get(l.lower(), l) for l in lang_codes]
            language = ", ".join(lang_names) if lang_names else "Unknown"
            
            # Resolution
            resolution = feed_info.get("format") or streams[0].get("quality") or "SD"
            
            channel_item = {
                "id": base_id,
                "name": name,
                "country": country,
                "language": language,
                "category": category.lower(),
                "logo": logo_url,
                "website": ch_info.get("website"),
                "resolution": resolution,
                "streams": streams
            }
            normalized_channels.append(channel_item)
            
        logger.info(f"IPTV-org: Successfully normalized {len(normalized_channels)} channels")
        return normalized_channels
