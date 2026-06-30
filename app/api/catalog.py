from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from urllib.parse import parse_qsl
from typing import Optional

from app.database.session import get_db
from app.services.search import ChannelSearchService

router = APIRouter()

def parse_extra_args(extra_args: Optional[str]) -> dict:
    """Parses Stremio's stringified extra arguments (e.g. genre=News&skip=100)."""
    if not extra_args:
        return {}
    # Stremio appends .json to the path parameter, strip it if present
    clean_args = extra_args.replace(".json", "")
    return dict(parse_qsl(clean_args))

async def handle_catalog(catalog_type: str, catalog_id: str, extra_args_str: Optional[str], db: AsyncSession):
    # Stremio live TV type is 'tv'
    if catalog_type != "tv":
        return {"metas": []}
        
    extra = parse_extra_args(extra_args_str)
    genre = extra.get("genre")
    search_query = extra.get("search")
    
    try:
        skip = int(extra.get("skip", 0))
    except ValueError:
        skip = 0
        
    search_service = ChannelSearchService(db)
    
    # 1. Apply catalog logic
    country_filter = None
    category_filter = None
    language_filter = None
    excluded_countries = None
    
    if catalog_id == "iptvhub_philippines":
        country_filter = "Philippines"
        category_filter = genre
    elif catalog_id == "iptvhub_international_english":
        language_filter = "English"
        excluded_countries = ["Philippines"]
        category_filter = genre
    elif catalog_id == "iptvhub_categories":
        category_filter = genre
    elif catalog_id == "iptvhub_countries":
        country_filter = genre
    else:
        return {"metas": []}
        
    # 2. Query channels
    channels = await search_service.search_channels(
        query=search_query,
        country=country_filter,
        category=category_filter,
        language=language_filter,
        excluded_countries=excluded_countries,
        skip=skip,
        limit=100
    )
    
    # 3. Format into Stremio metas preview format
    metas = []
    for ch in channels:
        metas.append({
            "id": ch.id,
            "type": "tv",
            "name": ch.name,
            "poster": ch.logo or "https://i.imgur.com/LOY0rtp.png", # Fallback logo
            "posterShape": "square",
            "background": ch.logo or "https://i.imgur.com/LOY0rtp.png"
        })
        
    return {"metas": metas}

@router.get("/catalog/{catalog_type}/{catalog_id}.json")
async def get_catalog_base(
    catalog_type: str, 
    catalog_id: str, 
    db: AsyncSession = Depends(get_db)
):
    """Handles Stremio base catalog requests without extra arguments."""
    return await handle_catalog(catalog_type, catalog_id, None, db)

@router.get("/catalog/{catalog_type}/{catalog_id}/{extra_args}.json")
async def get_catalog_extra(
    catalog_type: str, 
    catalog_id: str, 
    extra_args: str, 
    db: AsyncSession = Depends(get_db)
):
    """Handles Stremio catalog requests with extra arguments (skip, genre, search)."""
    return await handle_catalog(catalog_type, catalog_id, extra_args, db)
