from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database.session import get_db
from app.database.models import Channel

router = APIRouter()

@router.get("/meta/{meta_type}/{meta_id}.json")
async def get_meta(meta_type: str, meta_id: str, db: AsyncSession = Depends(get_db)):
    """
    Serves full metadata for a specific Live TV channel.
    Maps details like genres, description, logos, and the playback video trigger.
    """
    if meta_type != "tv":
        raise HTTPException(status_code=404, detail="Unsupported media type")
        
    stmt = select(Channel).where(Channel.id == meta_id)
    res = await db.execute(stmt)
    ch = res.scalar_one_or_none()
    
    if not ch:
        raise HTTPException(status_code=404, detail="Channel not found")
        
    # Build genres/tags
    genres = []
    if ch.category:
        genres.append(ch.category.title())
    if ch.country:
        genres.append(ch.country)
        
    # Build a clean description info block
    desc_items = []
    if ch.category:
        desc_items.append(f"Category: {ch.category.title()}")
    if ch.country:
        desc_items.append(f"Country: {ch.country}")
    if ch.language:
        desc_items.append(f"Language: {ch.language}")
    if ch.website:
        desc_items.append(f"Website: {ch.website}")
    description = " | ".join(desc_items) if desc_items else "No description available."
    
    # Return Stremio-compatible Meta Object
    return {
        "meta": {
            "id": ch.id,
            "type": "tv",
            "name": ch.name,
            "genres": genres,
            "poster": ch.logo or "https://i.imgur.com/LOY0rtp.png",
            "posterShape": "square",
            "background": ch.logo or "https://i.imgur.com/LOY0rtp.png",
            "logo": ch.logo or "https://i.imgur.com/LOY0rtp.png",
            "description": description,
            "website": ch.website,
            "videos": [
                {
                    "id": ch.id,
                    "title": f"Live Stream - {ch.name}"
                }
            ]
        }
    }
