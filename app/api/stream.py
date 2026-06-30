from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List

from app.database.session import get_db
from app.database.models import Stream, Health

router = APIRouter()

def get_quality_score(quality: str) -> int:
    """Calculates a numerical score for video quality to enable sorting."""
    if not quality:
        return 0
    q = quality.lower()
    if "4k" in q or "2160" in q:
        return 40
    if "1080" in q:
        return 30
    if "720" in q:
        return 20
    if "576" in q or "480" in q or "sd" in q:
        return 10
    return 5

@router.get("/stream/{stream_type}/{stream_id}.json")
async def get_stream(stream_type: str, stream_id: str, db: AsyncSession = Depends(get_db)):
    """
    Serves stream URLs for a channel.
    Sorts stream resources by:
    1. Online health status (online streams first)
    2. HTTPS connection type (HTTPS first)
    3. Stream quality/resolution (highest quality first)
    4. Link response latency (lowest latency first)
    """
    if stream_type != "tv":
        return {"streams": []}

    # Fetch streams and outer join Health status
    stmt = (
        select(Stream, Health)
        .outerjoin(
            Health, 
            (Health.channel_id == Stream.channel_id) & (Health.stream_url == Stream.url)
        )
        .where(Stream.channel_id == stream_id)
    )
    res = await db.execute(stmt)
    rows = res.all()

    if not rows:
        return {"streams": []}

    scored_streams = []
    for stream, health in rows:
        is_online = health.online if health else True
        latency = health.latency if (health and health.latency is not None) else 9999
        is_https = stream.url.startswith("https://")
        quality_score = get_quality_score(stream.quality)
        
        scored_streams.append({
            "stream": stream,
            "is_online": is_online,
            "is_https": is_https,
            "quality_score": quality_score,
            "latency": latency
        })

    # Sort logic: Online first, HTTPS first, High quality first, Low latency first
    scored_streams.sort(key=lambda x: (
        0 if x["is_online"] else 1,
        0 if x["is_https"] else 1,
        -x["quality_score"],
        x["latency"]
    ))

    formatted_streams = []
    for item in scored_streams:
        s = item["stream"]
        is_online = item["is_online"]
        latency = item["latency"]
        
        status_str = "online" if is_online else "offline"
        latency_str = f"{latency}ms" if latency < 9999 else "untested"
        quality_str = s.quality or "SD"
        
        # Extract host name from url for display title
        try:
            domain = s.url.split("/")[2]
        except Exception:
            domain = "Direct Stream"
            
        title = f"[{quality_str.upper()}] {domain} ({status_str}, {latency_str})"
        
        stream_payload = {
            "title": title,
            "url": s.url
        }

        # Set proxy headers for stream validation (User-Agent/Referer)
        headers = {}
        if s.user_agent:
            headers["User-Agent"] = s.user_agent
        if s.referrer:
            headers["Referer"] = s.referrer
            
        if headers:
            stream_payload["behaviorHints"] = {
                "notWebReady": True,
                "proxyHeaders": {
                    "request": headers
                }
            }
            
        formatted_streams.append(stream_payload)

    return {"streams": formatted_streams}
