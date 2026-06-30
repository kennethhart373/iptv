import unicodedata
from datetime import datetime
from sqlalchemy import delete, insert, select
from sqlalchemy.ext.asyncio import AsyncSession
from loguru import logger
from typing import List, Dict, Any

from app.core.config import settings
from app.database.models import Channel, Stream, Health
from app.providers.iptv_org import IptvOrgProvider
from app.providers.m3u import LocalM3uProvider, RemoteM3uProvider

def normalize_text(text: str) -> str:
    """Removes accents and converts to lowercase for fuzzy/accent-insensitive search."""
    if not text:
        return ""
    nfkd_form = unicodedata.normalize('NFKD', text)
    only_ascii = nfkd_form.encode('ASCII', 'ignore').decode('utf-8')
    return only_ascii.lower()

class PlaylistService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def sync_playlists(self) -> None:
        logger.info("Starting playlist synchronization...")
        
        # 1. Initialize providers
        providers = []
        
        # IPTV-org provider (enabled by default)
        providers.append((
            "iptv-org",
            IptvOrgProvider(
                country_codes=settings.iptv_org_country_list,
                international_languages=settings.iptv_org_language_list,
            ),
        ))
        
        # Local M3U provider
        if settings.LOCAL_M3U_PATH:
            providers.append(("local", LocalM3uProvider(settings.LOCAL_M3U_PATH)))
            
        # Remote M3U providers
        for url in settings.remote_m3u_list:
            providers.append(("remote", RemoteM3uProvider(url)))
            
        # 2. Execute sync for each provider
        for name, provider in providers:
            logger.info(f"Syncing provider '{name}'...")
            try:
                channels = await provider.fetch_channels()
                if not channels:
                    logger.warning(f"Provider '{name}' returned 0 channels. Skipping sync to protect existing cache.")
                    continue
                
                await self._save_provider_channels(name, channels)
                logger.info(f"Successfully synced {len(channels)} channels for provider '{name}'")
            except Exception as e:
                logger.error(f"Failed to sync provider '{name}': {e}")
                
        logger.info("Playlist synchronization complete.")

    async def _save_provider_channels(self, provider_name: str, channels: List[Dict[str, Any]]) -> None:
        """
        Clears old provider data and saves the new channels + streams in a single transaction.
        """
        # We identify the provider's entries.
        # IPTV-org ID: raw ID (no prefix)
        # Local/Remote: prefixed with 'local:' or 'remote_xxx:'
        # So we can match by the 'provider' field we added to the Channel table.
        
        # 1. Start subtransaction/commit boundary
        # Delete old channels (cascade delete deletes streams and health automatically)
        if provider_name == "iptv-org":
            delete_stmt = delete(Channel).where(Channel.provider == "iptv-org")
        elif provider_name == "local":
            delete_stmt = delete(Channel).where(Channel.provider == "local")
        else:
            # For remote providers, we delete by specific prefix or remote provider name
            # Let's delete where provider starts with 'remote_' or matches the provider name
            delete_stmt = delete(Channel).where(Channel.provider.startswith("remote_"))

        await self.db.execute(delete_stmt)
        
        # 2. Prepare bulk inserts
        channel_inserts = []
        stream_inserts = []
        
        now = datetime.utcnow()
        
        for ch in channels:
            ch_id = ch["id"]
            # Set provider field in Channel DB model
            p_name = provider_name
            if provider_name == "remote" and ch_id.startswith("remote_"):
                # Extract prefix from the generated ID, e.g. remote_abc123:ch_name
                p_name = ch_id.split(":")[0]
                
            ch_data = {
                "id": ch_id,
                "provider": p_name,
                "external_id": ch_id.split(":")[-1],
                "name": ch["name"],
                "normalized_name": normalize_text(ch["name"]),
                "country": ch.get("country"),
                "language": ch.get("language"),
                "category": ch.get("category"),
                "logo": ch.get("logo"),
                "website": ch.get("website"),
                "resolution": ch.get("resolution"),
                "updated_at": now
            }
            channel_inserts.append(ch_data)
            
            # Streams list
            for s in ch["streams"]:
                stream_data = {
                    "channel_id": ch_id,
                    "url": s["url"],
                    "quality": s.get("quality") or ch.get("resolution") or "SD",
                    "user_agent": s.get("user_agent"),
                    "referrer": s.get("referrer")
                }
                stream_inserts.append(stream_data)

        # 3. Perform bulk operations
        if channel_inserts:
            # Chunking inserts to avoid exceeding DB parameter limits
            chunk_size = 500
            for i in range(0, len(channel_inserts), chunk_size):
                await self.db.execute(insert(Channel), channel_inserts[i:i+chunk_size])
                
        if stream_inserts:
            chunk_size = 500
            for i in range(0, len(stream_inserts), chunk_size):
                await self.db.execute(insert(Stream), stream_inserts[i:i+chunk_size])
                
        await self.db.commit()
