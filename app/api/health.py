from fastapi import APIRouter, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from datetime import datetime

from app.database.session import get_db
from app.database.models import Channel, Stream, Health
from app.core.config import settings

router = APIRouter()

@router.get("/health")
async def get_health():
    """Simple healthcheck used for container orchestrator liveness checks."""
    return {"status": "healthy"}

@router.get("/status")
async def get_status(db: AsyncSession = Depends(get_db)):
    """
    Exposes cache health, database record counts, active providers, 
    and synchronization timelines.
    """
    # Total channels
    ch_query = await db.execute(select(func.count(Channel.id)))
    total_channels = ch_query.scalar() or 0
    
    # Total stream URLs
    stream_query = await db.execute(select(func.count(Stream.id)))
    total_streams = stream_query.scalar() or 0
    
    # Verified online streams
    online_query = await db.execute(select(func.count(Health.channel_id)).where(Health.online == True))
    online_streams = online_query.scalar() or 0
    
    # Group channels by provider
    prov_query = await db.execute(select(Channel.provider, func.count(Channel.id)).group_by(Channel.provider))
    providers = {row[0]: row[1] for row in prov_query.all()}
    
    # Last database update timestamp
    time_query = await db.execute(select(func.max(Channel.updated_at)))
    last_update = time_query.scalar()
    
    return {
        "status": "ready" if total_channels > 0 else "syncing",
        "database": {
            "channels": total_channels,
            "streams": total_streams,
            "online_streams": online_streams,
            "providers": providers,
            "last_updated": last_update.isoformat() if last_update else None
        },
        "config": {
            "epg_enabled": settings.ENABLE_EPG,
            "update_interval_hours": settings.UPDATE_INTERVAL_HOURS,
            "health_interval_hours": settings.HEALTH_INTERVAL_HOURS
        }
    }

@router.get("/epg")
@router.get("/epg.xml")
async def get_epg():
    """
    Electronic Program Guide (EPG) endpoint.
    Serves a blank XMLTV structure as a placeholder until fully implemented in Phase 3.
    """
    if not settings.ENABLE_EPG:
        return Response(content="EPG is disabled in configuration.", media_type="text/plain", status_code=404)
        
    xml_data = '<?xml version="1.0" encoding="utf-8"?><tv generator-info-name="IPTV-Hub"></tv>'
    return Response(content=xml_data, media_type="application/xml")
