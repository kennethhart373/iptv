from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
from app.database.models import Channel
from app.services.playlist import normalize_text

class ChannelSearchService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def search_channels(
        self,
        query: Optional[str] = None,
        country: Optional[str] = None,
        category: Optional[str] = None,
        language: Optional[str] = None,
        excluded_countries: Optional[List[str]] = None,
        skip: int = 0,
        limit: int = 100
    ) -> List[Channel]:
        """
        Queries and filters channels in the SQLite database.
        Supports case and accent-insensitive search, and genre filtering.
        """
        stmt = select(Channel)
        filters = []

        if query:
            norm_query = normalize_text(query)
            # Match any channel whose normalized name contains the search term
            filters.append(Channel.normalized_name.like(f"%{norm_query}%"))

        if country:
            if country == "Other":
                from app.api.manifest import COUNTRIES
                # Exclude all top countries from the search list
                exclude_list = [c for c in COUNTRIES if c not in ("Other", "International")]
                filters.append(Channel.country.notin_(exclude_list))
                filters.append(Channel.country != "International")
            else:
                filters.append(Channel.country == country)

        if category:
            # Category catalog filter matches exact category slug
            filters.append(Channel.category == category.lower())

        if language:
            # Language filter uses substring match (since language can be a list: e.g. "English, Spanish")
            filters.append(Channel.language.like(f"%{language}%"))

        if excluded_countries:
            filters.append(Channel.country.notin_(excluded_countries))

        if filters:
            stmt = stmt.where(and_(*filters))

        # Order alphabetically and apply pagination offsets
        stmt = stmt.order_by(Channel.name.asc()).offset(skip).limit(limit)

        res = await self.db.execute(stmt)
        return list(res.scalars().all())
